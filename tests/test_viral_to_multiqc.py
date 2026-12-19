import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT / "bin/viral_to_multiqc.py"
FIXTURES = PROJECT / "tests/fixtures/viral_multiqc"
CONVERTER = runpy.run_path(str(SCRIPT))


class ViralMultiqcTest(unittest.TestCase):
    def test_checkv_missing_estimate_is_not_zero_and_contigs_keep_identity(self):
        sections = CONVERTER["checkv_content"]("sample-unicycler-medaka", [FIXTURES / "quality_summary.tsv"])
        data = sections[0]["data"]
        first = data["sample-unicycler-medaka :: 1"]
        self.assertEqual(first["Completeness (%)"], 100)
        self.assertEqual(first["Contamination (%)"], 0)
        self.assertNotIn("Proviral length (bp)", first)
        second = data["sample-unicycler-medaka :: 2"]
        self.assertNotIn("Completeness (%)", second)
        self.assertEqual(second["Proviral length (bp)"], 8000)
        self.assertEqual(second["Warnings"], "Synthetic warning")
        self.assertEqual(sections[1]["data"]["sample-unicycler-medaka"],
                         {"High-quality": 1, "Not-determined": 1})

    def test_pharokka_converts_gc_and_keeps_function_counts_separate(self):
        sections = CONVERTER["pharokka_content"]("sample-flye", [
            FIXTURES / "example_cds_functions.tsv", FIXTURES / "example_length_gc_cds_density.tsv",
        ])
        first = sections[0]["data"]["sample-flye :: 1"]
        self.assertEqual(first["GC (%)"], 63)
        self.assertEqual(first["Coding density (%)"], 94.68)
        self.assertEqual(first["CDS"], 82)
        self.assertEqual(first["Unknown function"], 53)
        self.assertEqual(sections[0]["data"]["sample-flye :: 2"]["VFDB hits"], 1)
        self.assertEqual(sections[1]["data"]["sample-flye"],
                         {"head and packaging": 12, "tail": 22, "unknown function": 58})

    def test_empty_stub_outputs_have_no_fabricated_metrics(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            paths = [Path(temp_dir) / name for name in (
                "quality_summary.tsv", "stub_cds_functions.tsv", "stub_length_gc_cds_density.tsv",
            )]
            for path in paths:
                path.touch()
            self.assertEqual(CONVERTER["checkv_content"]("stub", paths[:1]), [])
            self.assertEqual(CONVERTER["pharokka_content"]("stub", paths[1:]), [])

    def test_malformed_headers_fail_instead_of_silently_omitting_results(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            bad = Path(temp_dir) / "quality_summary.tsv"
            bad.write_text("wrong\theader\n1\t2\n")
            with self.assertRaisesRegex(ValueError, "missing columns"):
                CONVERTER["checkv_content"]("sample", [bad])

    def test_cli_writes_distinct_files_for_samples_sharing_contig_ids(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            for assembly in ("sample1-unicycler-medaka", "sample2-unicycler-medaka"):
                subprocess.run([sys.executable, str(SCRIPT), "--tool", "checkv", "--assembly", assembly,
                                "--inputs", str(FIXTURES / "quality_summary.tsv"), "--outdir", temp_dir],
                               check=True)
            tables = [json.loads(p.read_text()) for p in Path(temp_dir).glob("*_checkv_contigs_mqc.json")]
            self.assertEqual(len(tables), 2)
            self.assertEqual(len({key for table in tables for key in table["data"]}), 4)


if __name__ == "__main__":
    unittest.main()
