import gzip
import importlib.util
from pathlib import Path
import tempfile
import unittest


SPEC = importlib.util.spec_from_file_location("nanoplot_distributions", Path(__file__).parents[1] / "bin/nanoplot_distributions.py")
distributions = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(distributions)


class NanoplotDistributionTest(unittest.TestCase):
    def test_native_qualities_missing_values_and_long_reads_are_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "A-NanoPlot-data.tsv.gz"
            path.write_bytes(gzip.compress(b"lengths\tquals\n10\t0\n20\t12.34\n20\tNaN\n100000\t40\n"))
            data = distributions.load_read_data(path)
        self.assertEqual(data["length"]["reads"], 4)
        self.assertEqual(data["length"]["median"], 20)
        self.assertEqual(data["quality"]["reads"], 3)
        self.assertEqual(data["quality"]["median"], 12.34)
        self.assertEqual(data["length_counts"][100000], 1)
        self.assertEqual(data["quality_counts"], {0: 1, 12: 1, 40: 1})
        length = distributions.histogram_percentages(data["length_counts"], 1000, 100000)
        self.assertAlmostEqual(sum(length.values()), 100)
        self.assertEqual(length[100500], 25)

    def test_percentages_compare_samples_with_different_read_counts(self):
        first = distributions.histogram_percentages({100: 2, 200: 6}, 100, 300)
        second = distributions.histogram_percentages({100: 20, 200: 60}, 100, 300)
        self.assertEqual(first, second)
        self.assertEqual(first, {50: 0, 150: 25, 250: 75, 350: 0})
        # A Q0-only sample needs a zero-count neighbor to draw a visible native line.
        self.assertEqual(distributions.histogram_percentages({0: 1}, 1, 0), {0.5: 100, 1.5: 0})
        self.assertLessEqual(len(distributions.histogram_percentages({1234567: 1}, distributions.length_bin_width(1234567), 1234567)), 101)

    def test_empty_data_does_not_invent_observations(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "empty.tsv.gz"
            path.write_bytes(gzip.compress(b"lengths\tquals\n"))
            self.assertIsNone(distributions.load_read_data(path))
        self.assertEqual(distributions.histogram_percentages({}, 1, 1), {})

    def test_invalid_lengths_and_qualities_fail_explicitly(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.tsv.gz"
            for content in (b"wrong\tcolumns\n", b"lengths\tquals\n0\t12\n", b"lengths\tquals\n1.5\t12\n",
                            b"lengths\tquals\n10\t-1\n", b"lengths\tquals\n10\tinf\n"):
                path.write_bytes(gzip.compress(content))
                with self.subTest(content=content), self.assertRaises(ValueError):
                    distributions.load_read_data(path)


if __name__ == "__main__":
    unittest.main()
