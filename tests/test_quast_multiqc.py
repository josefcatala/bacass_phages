"""Reference QUAST reports must survive duplicate reference-free assembly rows."""

import csv
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


PROJECT = Path(__file__).resolve().parents[1]
RUNNER = PROJECT / "bin/bacass_multiqc.py"


def write_report(path, data):
    path.parent.mkdir(parents=True)
    fields = list(dict.fromkeys(key for metrics in data.values() for key in metrics))
    with path.open("w", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(["Assembly", *data])
        for field in fields:
            writer.writerow([field, *(metrics.get(field, "-") for metrics in data.values())])


@unittest.skipUnless(importlib.util.find_spec("multiqc"), "MultiQC is required for this integration test")
class QuastMultiqcTest(unittest.TestCase):
    def test_reference_metrics_survive_report_order_and_missing_references_stay_missing(self):
        basic = {"# contigs (>= 0 bp)": 1, "# contigs (>= 1000 bp)": 1,
                 "# contigs": 1, "Largest contig": 1000, "Total length": 1000,
                 "N50": 1000, "L50": 1, "GC (%)": 50}
        references = {
            "14B-flye": {"Reference length": 1000, "Genome fraction (%)": 98,
                         "# misassemblies": 0, "# mismatches per 100 kbp": 1, "# indels per 100 kbp": 2},
            "4AA-flye": {"Reference length": 1000, "Genome fraction (%)": 0,
                         "# misassemblies": 0, "# mismatches per 100 kbp": "-", "# indels per 100 kbp": "-"},
            "8BA-flye": {"Reference length": 1000, "Genome fraction (%)": 99,
                         "# misassemblies": 2, "# mismatches per 100 kbp": 5, "# indels per 100 kbp": 6},
        }
        general = {sample: basic for sample in [*references, "unmatched-flye"]}
        for general_first in (True, False):
            with self.subTest(general_first=general_first), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                general_path = root / "quast" / ("a-general" if general_first else "z-general") / "report.tsv"
                reference_reports = [
                    (root / "quast" / f"m-reference-{index}" / "report.tsv",
                     {sample: basic | metrics})
                    for index, (sample, metrics) in enumerate(references.items())
                ]
                # Vary directory creation order as well as alphabetical order.
                reports = [(general_path, general), *reference_reports] if general_first else [*reference_reports, (general_path, general)]
                for path, data in reports:
                    write_report(path, data)
                result = subprocess.run(
                    [sys.executable, str(RUNNER), "--force", "--config", str(PROJECT / "assets/multiqc_config.yml"),
                     "--cl-config", "export_plots: false", "--module", "quast", "."],
                    cwd=root, capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                report = json.loads((root / "multiqc_data/multiqc_data.json").read_text())
                quast = report["report_saved_raw_data"]["multiqc_quast"]
                self.assertEqual(set(quast), set(general))
                for sample, metrics in references.items():
                    for field, value in (basic | metrics).items():
                        self.assertEqual(quast[sample][field], value)
                self.assertNotIn("Genome fraction (%)", quast["unmatched-flye"])
                self.assertEqual(quast["unmatched-flye"]["N50"], 1000)
                source = report["report_data_sources"]["ASSEMBLY QC: QUAST"]["all_sections"]
                for sample in references:
                    self.assertIn("m-reference-", source[sample])
                self.assertIn(general_path.parent.name, source["unmatched-flye"])


if __name__ == "__main__":
    unittest.main()
