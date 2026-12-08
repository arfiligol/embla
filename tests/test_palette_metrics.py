"""Acceptance checks for the shared categorical sequences and Usage example."""

import ast
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "outputs"))

from design import CHROME, SEQUENCES
from palette_metrics import contrast_ratios, nearest_color_distances


class PaletteAcceptance(unittest.TestCase):
    def test_categorical_colors_contrast_with_embla_plot(self):
        for appearance, palettes in SEQUENCES.items():
            for size, sequence in palettes.items():
                with self.subTest(appearance=appearance, size=size):
                    self.assertEqual(len(set(sequence)), size)
                    self.assertGreaterEqual(
                        min(contrast_ratios(sequence, CHROME[appearance]["plot"])), 3
                    )

    def test_first_five_distinguish_series(self):
        for appearance, palettes in SEQUENCES.items():
            for size, sequence in palettes.items():
                with self.subTest(appearance=appearance, size=size):
                    distances = nearest_color_distances(sequence[:5])
                    self.assertGreaterEqual(min(distances.values()), 6, distances)

    def test_usage_six_series_have_distinct_colors(self):
        for appearance, sequence in _usage_example_colors().items():
            with self.subTest(appearance=appearance):
                self.assertEqual(len(sequence), 6)
                self.assertGreaterEqual(
                    min(contrast_ratios(sequence, CHROME[appearance]["plot"])), 3
                )
                distances = nearest_color_distances(sequence)
                self.assertGreaterEqual(min(distances.values()), 6, distances)


def _usage_example_colors():
    # Read the authored tutorial cell so this check never relies on copied HEX values.
    cells = (ROOT / "usage.qmd").read_text(encoding="utf-8").split("```{python}")
    source = next(cell.split("```", 1)[0] for cell in cells[1:] if "example_colors = {" in cell)
    tree = ast.parse(source.strip())
    assignment = next(
        item for item in tree.body
        if isinstance(item, ast.Assign)
        and any(isinstance(name, ast.Name) and name.id == "example_colors" for name in item.targets)
    )
    return ast.literal_eval(assignment.value)
