import argparse
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))
import inphared_ncbi_snapshot as snapshot


SUMMARY = {"result": {"uids": ["1"], "1": {"accessionversion": "AB123456.2", "slen": 8,
                                         "taxid": 123, "title": "Test phage", "updatedate": "2026/12/19"}}}


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.metadata = self.root / "input.tsv"
        self.metadata.write_text("Accession\tDescription\tGenome Length (bp)\tRealm\tHost\nAB123456\tSource label\t7\tDuplodnaviria\tBacteria\n")

    def response(self, utility, accessions, target, json_response=False):
        if utility == "esummary":
            target.write_text(json.dumps(SUMMARY))
        else:
            self.assertEqual(accessions, ["AB123456.2"])
            target.write_text(">AB123456.2 Test phage\nACGTACGT\n")
        return {"filename": target.name, "sha256": snapshot.sha256(target), "retrieved_utc": "2026-12-19T00:00:00+00:00"}

    def args(self):
        return argparse.Namespace(metadata=self.metadata, outdir=self.root / "snapshot", label="ncbi-test",
                                  batch_size=100, attempts=1, timeout=1)

    def test_versions_lengths_taxonomy_and_source_keys_are_preserved(self):
        args = self.args()
        with mock.patch.object(snapshot.Client, "fetch", side_effect=self.response):
            snapshot.run(args)
        result = json.loads((args.outdir / "manifest.json").read_text())
        self.assertEqual(result["records"], 1)
        self.assertEqual(result["length_differences"][0]["metadata_length"], 7)
        with (args.outdir / "metadata.tsv").open() as handle:
            row = next(csv.DictReader(handle, delimiter="\t"))
        self.assertEqual(row["Accession"], "AB123456.2")
        self.assertEqual(row["INPHARED_Accession"], "AB123456")
        self.assertEqual(row["Classification"], "Duplodnaviria")
        self.assertEqual(row["Description"], "Source label")
        self.assertEqual(row["Genome Length (bp)"], "7")

    def test_complete_snapshot_reuses_downloads_and_detects_corruption(self):
        args = self.args()
        with mock.patch.object(snapshot.Client, "fetch", side_effect=self.response) as fetch:
            snapshot.run(args)
            snapshot.run(args)
            self.assertEqual(fetch.call_count, 2)
        with (args.outdir / "genomes.fna").open("a") as handle:
            handle.write("A\n")
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            snapshot.run(args)

    def test_resume_freezes_version_after_interrupted_fasta_download(self):
        client = mock.Mock()
        batch = self.root / "batch"

        def interrupted(utility, *args, **kwargs):
            if utility == "efetch":
                raise OSError("connection interrupted")
            return self.response(utility, *args, **kwargs)

        client.fetch.side_effect = interrupted
        with self.assertRaises(OSError):
            snapshot.batch_download(client, batch, ["AB123456"])
        client.fetch.reset_mock(side_effect=True)
        client.fetch.side_effect = self.response
        snapshot.batch_download(client, batch, ["AB123456"])
        self.assertEqual(client.fetch.call_count, 1)
        self.assertEqual(client.fetch.call_args.args[0], "efetch")
        snapshot.batch_download(client, batch, ["AB123456"])
        self.assertEqual(client.fetch.call_count, 1)
        (batch / "genomes.fna").write_text(">AB123456.2\nAAAA\n")
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            snapshot.batch_download(client, batch, ["AB123456"])

    def test_substitutions_and_different_explicit_versions_are_rejected(self):
        for requested in (["CD123456"], ["AB123456.1"]):
            with self.assertRaisesRegex(ValueError, "substituted"):
                snapshot.resolve_summary(SUMMARY, requested)

    def test_incomplete_cached_resolution_is_checked_against_original_response(self):
        client = mock.Mock()
        batch = self.root / "batch"

        def interrupted(utility, *args, **kwargs):
            if utility == "efetch":
                raise OSError("connection interrupted")
            return self.response(utility, *args, **kwargs)

        client.fetch.side_effect = interrupted
        with self.assertRaises(OSError):
            snapshot.batch_download(client, batch, ["AB123456"])
        path = batch / "resolution.json"
        data = json.loads(path.read_text())
        data["records"]["AB123456"]["accession_version"] = "AB123456.3"
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "preserved NCBI summaries"):
            snapshot.batch_download(client, batch, ["AB123456"])

    def test_missing_truncated_duplicate_and_invalid_fasta_are_rejected(self):
        resolved = snapshot.resolve_summary(SUMMARY, ["AB123456"])
        path = self.root / "genomes.fna"
        for content in ("", ">AB123456.2\nACGT\n", ">AB123456.2\nACGTACGT\n>AB123456.2\nACGTACGT\n",
                        ">AB123456.2\nACGTACGZ\n", ">CD123456.2\nACGTACGT\n"):
            path.write_text(content)
            with self.assertRaises(ValueError):
                snapshot.check_fasta(path, resolved)

    def test_selection_change_on_resume_is_rejected(self):
        args = self.args()
        with mock.patch.object(snapshot.Client, "fetch", side_effect=self.response):
            snapshot.run(args)
        self.metadata.write_text(self.metadata.read_text().replace("Source label", "Changed label"))
        with self.assertRaisesRegex(ValueError, "snapshot identity"):
            snapshot.run(args)

    def test_missing_accession_prevents_publication(self):
        args = self.args()

        def empty_summary(utility, accessions, target, json_response=False):
            target.write_text('{"result": {"uids": []}}')
            return {"filename": target.name, "sha256": snapshot.sha256(target)}

        with mock.patch.object(snapshot.Client, "fetch", side_effect=empty_summary):
            with self.assertRaisesRegex(ValueError, "Incomplete snapshot"):
                snapshot.run(args)
        self.assertFalse((args.outdir / "manifest.json").exists())
        self.assertFalse((args.outdir / "genomes.fna").exists())

    def test_concurrent_batches_publish_a_complete_deterministic_selection(self):
        args = self.args()
        args.workers, args.batch_size = 3, 1
        with self.metadata.open("a") as handle:
            handle.write("CD123456\tAnother phage\t8\tDuplodnaviria\tBacteria\n")

        def response(utility, accessions, target, json_response=False):
            if utility == "esummary":
                target.write_text(json.dumps({"result": {"uids": ["1"], "1": {
                    "accessionversion": accessions[0] + ".2", "slen": 8}}}))
            else:
                target.write_text(f">{accessions[0]} Test phage\nACGTACGT\n")
            return {"filename": target.name, "sha256": snapshot.sha256(target), "retrieved_utc": "2026-12-19"}

        with mock.patch.object(snapshot.Client, "fetch", side_effect=response):
            snapshot.run(args)
        self.assertEqual([a for a, _ in snapshot.fasta_records(args.outdir / "genomes.fna")],
                         ["AB123456.2", "CD123456.2"])
        self.assertEqual(json.loads((args.outdir / "manifest.json").read_text())["records"], 2)


if __name__ == "__main__":
    unittest.main()
