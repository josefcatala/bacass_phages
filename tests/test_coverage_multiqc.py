"""Coverage profile selection, including real browser interaction when available."""

import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


PROJECT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT / "bin/genome_coverage.py"
SPEC = importlib.util.spec_from_file_location("coverage_report", SCRIPT)
coverage = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(coverage)
BROWSER = shutil.which("chromium") or shutil.which("chromium-browser")


def profile(contig):
    return {"contig": contig, "length_bp": 10, "mean_depth": 1,
            "windows": [[0, 5, 2, 0], [5, 10, 0, 5]], "zero_intervals": [[5, 10]]}


def report(sample, assembly, technology, contigs):
    metadata = {"sample": sample, "assembly_id": assembly, "assembler": "test", "polish": "none",
                "technology": technology, "id": f"{sample}-{assembly}-{technology}"}
    return {"metadata": metadata, "summary": {"mean_depth": 1},
            "contigs": [{"contig": contig, "mean_depth": 1} for contig in contigs],
            "profiles": [profile(contig) for contig in contigs]}


class CoverageMultiqcTest(unittest.TestCase):
    def test_global_profile_limit_keeps_all_table_rows_and_omits_empty_selector(self):
        reports = [report("A", "candidate-A", "illumina", ["one", "two"]),
                   report("A", "candidate-A", "nanopore", ["one"]),
                   report("B", "candidate-B", "nanopore", ["one"])]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inputs = []
            for index, content in enumerate(reports):
                path = root / f"report-{index}.json"
                path.write_text(json.dumps(content))
                inputs.append(str(path))
            for limit in (2, 25, 0):
                output = root / f"limit-{limit}"
                output.mkdir()
                subprocess.run([sys.executable, str(SCRIPT), "multiqc", "--max-profiles", str(limit),
                                "--reports", *reversed(inputs)], cwd=output, check=True)
                for name, count in (("summary", 3), ("contigs", 4)):
                    table = json.loads((output / f"coverage_{name}_mqc.json").read_text())
                    self.assertEqual(len(table["data"]), count)
                profiles = output / "coverage_profiles_mqc.json"
                if limit:
                    content = json.loads(profiles.read_text())
                    self.assertIn(f"Showing {min(limit, 4)} of 4 profiles", content["description"])
                    self.assertIn(f"HTML profile limit: {limit}", content["description"])
                    self.assertIn("coverage_multiqc_max_profiles: 50", content["description"])
                    self.assertIn("--coverage_multiqc_max_profiles 50", content["description"])
                    self.assertEqual(content["data"].count('class="coverage-profile-panel"'), min(limit, 4))
                    if limit == 2:
                        self.assertNotIn('data-technology="nanopore"', content["data"])
                        self.assertNotIn('candidate-B', content["data"])
                    else:
                        self.assertIn('data-technology="nanopore"', content["data"])
                        self.assertIn('candidate-B', content["data"])
                else:
                    self.assertFalse(profiles.exists())

    @unittest.skipUnless(BROWSER, "Chromium is required to exercise the selector JavaScript")
    def test_browser_filters_technologies_and_contigs_and_scopes_sample_identity(self):
        reports = [report("A", "candidate-A", "illumina", ["shared", "x<&\""]),
                   report("A", "candidate-A", "nanopore", ["shared"]),
                   report("B", "candidate-B", "nanopore", ["shared", "other"]),
                   report("C", "candidate-A", "nanopore", ["sample-C-only"])]
        html = coverage.profile_selector([(r["metadata"], p) for r in reports for p in r["profiles"]])
        # A home-directory fixture also works with Chromium's Snap sandbox,
        # which has a private /tmp. The repository ignores testing* paths.
        with tempfile.TemporaryDirectory(prefix="testing-coverage-browser-", dir=PROJECT) as directory:
            root = Path(directory)
            fixture = root / "selectors.html"
            fixture.write_text("<!doctype html><html><body>" + html + """
                <script>
                try {
                    const root = document.querySelector('.coverage-profile-browser');
                    const assembly = root.querySelector('[data-role=assembly]');
                    const technology = root.querySelector('[data-role=technology]');
                    const contig = root.querySelector('[data-role=contig]');
                    const values = select => Array.from(select.options).map(option => option.value);
                    const labels = select => Array.from(select.options).map(option => option.textContent);
                    function equal(actual, expected) {
                        if (JSON.stringify(actual) !== JSON.stringify(expected))
                            throw new Error(JSON.stringify(actual) + ' != ' + JSON.stringify(expected));
                    }
                    function change(select, value) {
                        select.value = value;
                        select.dispatchEvent(new Event('change', {bubbles:true}));
                    }
                    function visible(index) {
                        equal(Array.from(root.querySelectorAll('.coverage-profile-panel'))
                            .filter(panel => panel.style.display !== 'none').map(panel => panel.dataset.profile), [index]);
                    }
                    equal(labels(assembly), ['A | candidate-A', 'candidate-B', 'C | candidate-A']);
                    equal(values(technology), ['illumina', 'nanopore']);
                    equal(labels(contig), ['shared', 'x<&"']);
                    visible('0');
                    change(contig, '1'); visible('1');
                    change(technology, 'nanopore');
                    equal(labels(contig), ['shared']); visible('2');
                    change(assembly, '1');
                    equal(values(technology), ['nanopore']);
                    equal(labels(contig), ['shared', 'other']); visible('3');
                    change(contig, '4'); visible('4');
                    change(assembly, '2');
                    equal(labels(contig), ['sample-C-only']); visible('5');
                    change(assembly, '0');
                    equal(values(technology), ['illumina', 'nanopore']);
                    equal(labels(contig), ['shared']); visible('2');
                    change(technology, 'illumina');
                    equal(labels(contig), ['shared', 'x<&"']); visible('0');
                    document.body.dataset.testResult = 'passed';
                } catch (error) { document.body.dataset.testResult = 'failed: ' + error.message; }
                </script></body></html>
            """)
            result = subprocess.run([BROWSER, "--headless", "--no-sandbox", "--disable-gpu",
                                     "--no-first-run", "--disable-background-networking",
                                     f"--user-data-dir={root / 'browser'}", "--dump-dom", fixture.as_uri()],
                                    capture_output=True, text=True, timeout=45)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('data-test-result="passed"', result.stdout, result.stdout)


if __name__ == "__main__":
    unittest.main()
