import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


PROJECT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("multiqc"), "MultiQC is required for this integration test")
class PorechopMultiqcTest(unittest.TestCase):
    def test_identical_fastq_basenames_keep_sample_ids_and_metrics(self):
        # Match the pipeline's staging layout and <meta.id>.porechop.log names.
        # Include a sample containing 'porechop' to check suffix-only cleaning.
        samples = {"8BA": 100, "4AA": 200, "14B": 300, "control.porechop": 400}
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            logs = root / "porechop"
            logs.mkdir()
            for sample, count in samples.items():
                (logs / f"{sample}.porechop.log").write_text(
                    "\n\x1b[1m\x1b[4mLoading reads\x1b[0m\nmerged.fastq.gz\n"
                    f"{count} reads loaded\n\n\n"
                    "\x1b[1m\x1b[4mLooking for known adapter sets\x1b[0m\n\n"
                    f"10 / {count} reads had adapters trimmed from their start (100 bp removed)\n"
                    f"5 / {count} reads had adapters trimmed from their end (50 bp removed)\n"
                    f"2 / {count} reads were split based on middle adapters\n"
                )
            result = subprocess.run(
                ["multiqc", "--force", "--config", str(PROJECT / "assets/multiqc_config.yml"),
                 "--cl-config", "export_plots: false", "--module", "porechop", "."],
                cwd=root, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            data = json.loads((root / "multiqc_data/multiqc_data.json").read_text())
            reports = data["report_saved_raw_data"]["porechop"]
            self.assertEqual(set(reports), set(samples))
            for sample, count in samples.items():
                with self.subTest(sample=sample):
                    self.assertEqual(reports[sample]["Input Reads"], count)
                    self.assertEqual(reports[sample]["Start Trimmed"], 10)
                    self.assertEqual(reports[sample]["Start Untrimmed"], count - 10)
                    self.assertEqual(reports[sample]["End Trimmed"], 5)
                    self.assertEqual(reports[sample]["End Untrimmed"], count - 5)
                    self.assertEqual(reports[sample]["Middle Split"], 2)
                    self.assertEqual(reports[sample]["Middle Not-Split"], count - 2)


if __name__ == "__main__":
    unittest.main()
