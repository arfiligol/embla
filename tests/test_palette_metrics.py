"""Acceptance checks for the shared sequences, Usage figure, and Decay example."""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "outputs"))

from design import CHROME, SEQUENCES
from palette_metrics import contrast_ratios, nearest_color_distances
from quantum import curves


class PaletteAcceptance(unittest.TestCase):
    def test_categorical_colors_contrast_with_embla_plot(self):
        self.assertEqual(set(SEQUENCES), {"light", "dark"})
        for appearance, palettes in SEQUENCES.items():
            self.assertEqual(set(palettes), {5, 10, 20})
            for size, sequence in palettes.items():
                with self.subTest(appearance=appearance, size=size):
                    self.assertEqual(len(sequence), size)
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
        figures = _usage_figures()
        self.assertEqual(len(figures), 2)
        for figure in figures:
            with self.subTest(background=figure.layout.plot_bgcolor):
                colors = figure.layout.colorway
                self.assertEqual(len(figure.data), 6)
                self.assertEqual(len(colors), 6)
                self.assertTrue(all(trace.line.color is None for trace in figure.data))
                self.assertGreaterEqual(
                    min(contrast_ratios(colors, figure.layout.plot_bgcolor)), 3
                )
                distances = nearest_color_distances(colors)
                self.assertGreaterEqual(min(distances.values()), 6, distances)

    def test_decay_has_six_distinct_ordered_colors(self):
        for dark in (False, True):
            with self.subTest(dark=dark):
                figure = curves(dark=dark)
                self.assertEqual(len(figure.data), 6)
                colors = {trace.line.color for trace in figure.data}
                self.assertEqual(len(colors), 6)
                self.assertNotIn(None, colors)


def _usage_figures():
    # Execute the two authored Python cells and capture the figures passed to display.
    usage = (ROOT / "usage.qmd").read_text(encoding="utf-8")
    cells = [cell.split("```", 1)[0] for cell in usage.split("```{python}")[1:]]
    sources = [next((cell for cell in cells if term in cell), None)
               for term in ("example_colors = {", 'title="Analytical trigonometric curves"')]
    if any(source is None for source in sources):
        raise AssertionError("Usage must define and render the six-series example.")

    figures = []
    namespace = {}
    exec(sources[0], namespace)
    namespace["display_figure"] = lambda figure, **kwargs: figures.append(figure)
    exec(sources[1], namespace)
    return figures
