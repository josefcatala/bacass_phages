import argparse
import csv
import json
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock


PROJECT = Path(__file__).resolve().parents[1]
FIXTURES = PROJECT / "tests/fixtures/inphared"
HELPER = runpy.run_path(str(PROJECT / "bin/kmerfinder_inphared.py"))


def build_db(root, fasta=None, metadata=None, **options):
    args = argparse.Namespace(fasta=fasta or FIXTURES / "genomes.fna", metadata=metadata or FIXTURES / "metadata.tsv",
                              release="synthetic-v1", outdir=root / "database", kma="kma")
    for key, value in options.items():
        setattr(args, key, value)

    def fake_kma(command, **kwargs):
        # Unit tests exercise file integrity and selection; native index/search
        # compatibility is covered separately by real Singularity/nf-test tests.
        if command[1] == "index":
            for name in HELPER["INDEX_FILES"]:
                (Path(kwargs["cwd"]) / name).write_bytes(b"synthetic index placeholder\n")
        return argparse.Namespace(stdout="KMA-1.4.3\n")

    with mock.patch.object(subprocess, "run", side_effect=fake_kma):
        HELPER["prepare"](args)
    return args.outdir


def select(root, database, rows, template=0, query=0):
    report = root / "results.txt"
    with report.open("w", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(["# Assembly", "Query_Coverage", "Template_Coverage"])
        writer.writerows(rows)
    args = argparse.Namespace(database=database, report=report, out_prefix=root / "sample",
                              min_template_coverage=template, min_query_coverage=query)
    HELPER["reference"](args)
    return json.loads((root / "sample.reference.json").read_text())


class InpharedDatabaseTest(unittest.TestCase):
    def test_inphared2_metadata_and_ncbi_sequences_have_explicit_provenance(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            provenance = root / "acquisition.json"
            provenance.write_text(json.dumps({"scope": "synthetic pilot", "official_release_sequence_identity": "unverified"}))
            db = build_db(root, source="inphared2", sequence_source="ncbi", source_manifest=provenance)
            manifest = HELPER["validate"](db, verify_hashes=True)
            self.assertEqual(manifest["source"], "https://github.com/amillard/INPHARED2")
            self.assertEqual(manifest["source_database"], "inphared2")
            self.assertEqual(manifest["sequence_source"], "ncbi")
            self.assertEqual(manifest["source_manifest"]["sha256"], HELPER["sha256"](provenance))
            self.assertEqual(manifest["source_manifest"]["data"]["official_release_sequence_identity"], "unverified")

    def test_ncbi_snapshot_taxids_are_used_without_relabeling_source_metadata(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            metadata = root / "ncbi_metadata.tsv"
            lines = (FIXTURES / "metadata.tsv").read_text().splitlines()
            metadata.write_text(lines[0] + "\tNCBI_TaxID\n" + "\n".join(line + "\t123" for line in lines[1:]) + "\n")
            db = build_db(root, metadata=metadata)
            with (db / "references.tsv").open() as handle:
                rows = list(csv.DictReader(handle, delimiter="\t"))
            with metadata.open() as handle:
                expected = {r["Accession"]: r["NCBI_TaxID"] for r in csv.DictReader(handle, delimiter="\t")}
            self.assertEqual({r["accession"]: r["taxid"] for r in rows}, expected)

    def test_accessions_and_local_sequences_are_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            db = build_db(root)
            status = select(root, db, [["NC_999999.1", 100, 100]])
            self.assertEqual(status["accession"], "NC_999999.1")
            self.assertTrue((root / "sample.reference.fna").read_text().startswith(">NC_999999.1 Synthetic phage B\n"))
            self.assertFalse(status["gff_available"])
            self.assertEqual(status["species"], "unknown")
            HELPER["validate"](db, verify_hashes=True)

    def test_selection_uses_the_first_hit_meeting_both_thresholds(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            db = build_db(root)
            status = select(root, db, [["SYNTHA.1", 10, 90], ["NC_999999.1", 80, 90]], template=50, query=50)
            self.assertEqual(status["rank"], 2)
            self.assertEqual(status["accession"], "NC_999999.1")

    def test_no_hits_removes_a_stale_generated_reference(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            db = build_db(root)
            select(root, db, [["SYNTHA.1", 100, 100]])
            status = select(root, db, [])
            self.assertFalse(status["selected"])
            self.assertEqual(status["reason"], "no_hits")
            self.assertFalse((root / "sample.reference.fna").exists())

    def test_corrupted_selected_sequence_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            db = build_db(root)
            fasta = db / "references.fna"
            content = fasta.read_bytes()
            fasta.write_bytes(content.replace(b"Synthetic phage A", b"Synthetic phage Z", 1))
            with self.assertRaisesRegex(ValueError, "record checksum mismatch"):
                select(root, db, [["SYNTHA.1", 100, 100]])

    def test_unknown_hit_accession_fails_instead_of_using_an_unrelated_reference(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            db = build_db(root)
            with self.assertRaisesRegex(ValueError, "absent from the prepared database"):
                select(root, db, [["OTHER.1", 100, 100]])

    def test_duplicate_fasta_and_missing_metadata_leave_no_partial_database(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fasta = root / "duplicates.fna"
            fasta.write_text(">SYNTHA.1\nACGT\n>SYNTHA.1\nACGT\n")
            with self.assertRaisesRegex(ValueError, "Duplicate FASTA"):
                build_db(root, fasta=fasta)
            self.assertFalse((root / "database").exists())
            fasta.write_text(">MISSING.1\nACGT\n")
            with self.assertRaisesRegex(ValueError, "No INPHARED metadata"):
                build_db(root, fasta=fasta)
            self.assertFalse((root / "database").exists())

    def test_existing_database_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            db = build_db(root)
            before = (db / "manifest.json").read_bytes()
            with self.assertRaisesRegex(ValueError, "Output already exists"):
                build_db(root)
            self.assertEqual((db / "manifest.json").read_bytes(), before)

    def test_invalid_coverage_thresholds_are_rejected(self):
        for value in ("nan", "inf", "-1", "101"):
            with self.assertRaises(ValueError):
                HELPER["coverage"](value)


if __name__ == "__main__":
    unittest.main()
