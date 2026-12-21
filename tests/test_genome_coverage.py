"""Independent numerical and coordinate checks for coverage reporting."""

import gzip
import importlib.util
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location("coverage_report", Path(__file__).parents[1] / "bin/genome_coverage.py")
coverage = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(coverage)


class CoverageStatisticsTests(unittest.TestCase):
    def test_exact_statistics_are_weighted_by_positions_not_intervals(self):
        summary = coverage.summarize({0: 2, 1: 1, 3: 1})
        self.assertEqual(summary["length_bp"], 4)
        self.assertEqual(summary["mean_depth"], 1)
        self.assertEqual(summary["median_depth"], 0.5)
        self.assertAlmostEqual(summary["std_depth"], (1.5) ** 0.5)
        self.assertEqual(summary["breadth_percent"], 50)

    def test_sparse_depth_fills_zero_spans_and_missing_contigs(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "depth.bed.gz"
            path.write_bytes(gzip.compress(b"one\t2\t4\t3\n"))
            result = coverage.read_intervals(path, {"one": 5, "missing": 3})
            self.assertEqual(result["one"], [(0, 2, 0), (2, 4, 3), (4, 5, 0)])
            self.assertEqual(result["missing"], [(0, 3, 0)])
            summary = coverage.summarize(coverage.depth_histogram(result["missing"]))
            self.assertEqual(summary["mean_depth"], 0)
            self.assertEqual(summary["median_depth"], 0)

    def test_windows_include_terminal_partial_window_and_exact_zeros(self):
        windows = coverage.window_intervals([(0, 2, 1), (2, 5, 0)], 5, 3)
        self.assertEqual(windows, [[0, 3, 2/3, 1], [3, 5, 0, 2]])

    def test_invalid_depth_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "depth.bed.gz"
            for text in [b"one\t0\t6\t1\n", b"one\t0\t3\t1\none\t2\t4\t1\n", b"unknown\t0\t1\t1\n"]:
                path.write_bytes(gzip.compress(text))
                with self.assertRaises(ValueError):
                    coverage.read_intervals(path, {"one": 5})

    def test_embedded_plot_escapes_labels_and_preserves_mean_and_zero_coordinates(self):
        metadata = {"sample":"A<script>", "assembler":"flye", "polish":"none", "technology":"nanopore", "assembly_id":"candidate"}
        svg = coverage.embedded_profile_svg(metadata, {"contig":"x&y", "length_bp":10, "mean_depth":1,
                                                      "windows":[[0,5,2,0],[5,10,0,5]], "zero_intervals":[[5,10]]})
        self.assertIn("A&lt;script&gt;", svg)
        self.assertIn("x&amp;y", svg)
        self.assertIn('stroke-dasharray="6 4"', svg)
        self.assertIn('x="530.000" y="270" width="450.000"', svg)
        self.assertNotIn("<script>", svg)


if __name__ == "__main__":
    unittest.main()
