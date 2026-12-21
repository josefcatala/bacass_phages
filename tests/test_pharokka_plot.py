"""Validate styling arguments before invoking a native tool."""
import importlib.util
from pathlib import Path
import unittest

SPEC = importlib.util.spec_from_file_location('pharokka_plot', Path(__file__).parents[1] / 'bin/pharokka_plot.py')
plot = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(plot)


class PlotArgumentsTests(unittest.TestCase):
    def test_native_styling_flags_are_preserved(self):
        value = '--interval 1000 --label_size 8 --remove_other_features_labels'
        self.assertEqual(plot.plotting_options(value), value.split())

    def test_file_paths_and_overwrite_flags_are_not_styling(self):
        for value in ['--genbank original.gbk', '--outdir original', '--force', '--label_ids unknown.txt', '--dpi 1']:
            with self.assertRaises(ValueError):
                plot.plotting_options(value)

    def test_broken_native_hypothetical_flag_and_invalid_numbers_are_rejected(self):
        for value in ['--label_hypotheticals', '--interval 0', '--truncate -1', '--label_size', '--title_size text']:
            with self.assertRaises(ValueError):
                plot.plotting_options(value)


if __name__ == '__main__':
    unittest.main()
