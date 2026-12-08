"""Direct contract parity for the shared Python and HTTP-token browser recipes."""

import functools
import http.server
import json
from pathlib import Path
import subprocess
import sys
import threading
import unittest

import plotly.graph_objects as go

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "outputs"))
import design


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    """Serve real presentation tokens without writing HTTP logs into test output."""

    def log_message(self, format, *args):
        pass


class BrowserLayoutParity(unittest.TestCase):
    """A browser implementation must track Python, including complex-plane ranges."""

    @classmethod
    def setUpClass(cls):
        handler = functools.partial(QuietHandler, directory=str(ROOT))
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def test_heatmap_uses_shared_scales_in_both_appearances(self):
        tokens = json.loads((ROOT / "outputs/embla-tokens.json").read_text())
        scales = tokens["scales"]["shared"]
        for appearance in ("light", "dark"):
            with self.subTest(appearance=appearance):
                figure = go.Figure([
                    go.Heatmap(z=[[0, 1]]),
                    go.Heatmap(z=[[-1, 1]], zmid=0),
                ])
                design.apply_layout(figure, appearance=appearance, kind="heatmap")
                sequential, diverging = figure.layout.to_plotly_json()["template"]["data"]["heatmap"]
                self.assertEqual(sequential["colorscale"], scales["sequential"])
                self.assertEqual(diverging["colorscale"], scales["diverging"])

    def test_heatmap_margin_handles_numpy_values(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("NumPy is not installed")
        values = [[0, 120], [40, 999]]
        reference = design.apply_layout(go.Figure(go.Heatmap(z=values)), kind="heatmap")
        for dtype in (np.int64, np.float32):
            with self.subTest(dtype=dtype):
                trace = go.Heatmap(z=np.asarray(values, dtype=dtype))
                actual = design.apply_layout(go.Figure(trace), kind="heatmap")
                self.assertEqual(actual.layout.margin.r, reference.layout.margin.r)

    def test_shared_tokens_config_and_layouts(self):
        fixtures = _fixtures()
        request = {"fixtures": fixtures, "module": (ROOT / "outputs/embla-layout.mjs").as_uri(),
                   "base": f"http://127.0.0.1:{self.server.server_port}"}
        # Node imports the unmodified product ESM; only its file-resource loader is
        # redirected to HTTP, the same transport used by a Quarto browser page.
        node = subprocess.run(["node", "--input-type=module", "-e", _NODE_RUNNER],
                              input=json.dumps(request), text=True, capture_output=True, check=True)
        actual = json.loads(node.stdout)
        self.assertEqual(actual["config"], design.CONFIG)
        self.assertEqual(actual["version"], design.PLOTLY_VERSION)
        self.assertEqual(actual["tokens"], json.loads((ROOT / "outputs/embla-tokens.json").read_text()))
        self.assertTrue(actual["inputsUnchanged"])
        self.assertEqual(design.CONFIG["toImageButtonOptions"]["scale"], 5)
        self.assertTrue(design.CONFIG["displayModeBar"])
        for fixture, browser in zip(fixtures, actual["layouts"]):
            with self.subTest(fixture["label"], **fixture["options"]):
                figure = go.Figure(data=fixture["data"], layout=fixture["layout"])
                design.apply_layout(figure, **fixture["options"])
                self.assertEqual(browser, figure.layout.to_plotly_json())
                if fixture["options"]["kind"] == "complex-plane":
                    self.assertEqual(browser["xaxis"]["range"], fixture["layout"]["xaxis"]["range"])
                    self.assertEqual(browser["yaxis"]["range"], fixture["layout"]["yaxis"]["range"])
                    self.assertEqual(browser["xaxis"]["constrain"], "domain")
                    self.assertEqual(browser["yaxis"]["constrain"], "domain")
                    self.assertEqual(browser["yaxis"]["scaleanchor"], "x")
                    self.assertEqual(browser["yaxis"]["scaleratio"], 1)
                if fixture["options"].get("sequence") is not None:
                    self.assertEqual(browser["colorway"], fixture["options"]["sequence"])
                    self.assertEqual(browser["template"]["layout"]["colorway"],
                                     fixture["options"]["sequence"])
                chrome = fixture["options"].get("chrome")
                if chrome:
                    overrides = {name: color for name, color in chrome.items() if color is not None}
                    expected = {**design.CHROME[fixture["options"]["appearance"]], **overrides}
                    template_layout = browser["template"]["layout"]
                    self.assertEqual(browser["paper_bgcolor"], expected["paper"])
                    self.assertEqual(browser["plot_bgcolor"], expected["plot"])
                    self.assertEqual(browser["font"]["color"], expected["text"])
                    self.assertEqual(browser["title"]["font"]["color"], expected["text"])
                    self.assertEqual(browser["legend"]["font"]["color"], expected["text"])
                    self.assertEqual(browser["hoverlabel"]["bgcolor"], expected["plot"])
                    self.assertEqual(browser["hoverlabel"]["bordercolor"], expected["axis"])
                    self.assertEqual(browser["hoverlabel"]["font"]["color"], expected["text"])
                    self.assertEqual(template_layout["paper_bgcolor"], expected["paper"])
                    self.assertEqual(template_layout["plot_bgcolor"], expected["plot"])
                    self.assertEqual(template_layout["font"]["color"], expected["text"])
                    self.assertEqual(template_layout["title"]["font"]["color"], expected["text"])
                    self.assertEqual(template_layout["legend"]["font"]["color"], expected["text"])
                    self.assertEqual(template_layout["hoverlabel"]["bgcolor"], expected["plot"])
                    self.assertEqual(template_layout["hoverlabel"]["bordercolor"], expected["axis"])
                    self.assertEqual(template_layout["hoverlabel"]["font"]["color"], expected["text"])
                    for axis_name in ("xaxis", "yaxis", "xaxis2", "yaxis2"):
                        axis = browser[axis_name]
                        self.assertEqual(axis["gridcolor"], expected["grid"])
                        self.assertEqual(axis["linecolor"], expected["axis"])
                        self.assertEqual(axis["tickcolor"], expected["axis"])
                        self.assertEqual(axis["tickfont"]["color"], expected["muted"])
                        self.assertEqual(axis["title"]["font"]["color"], expected["text"])
                    for axis_name in ("xaxis", "yaxis"):
                        axis = browser[axis_name]
                        template_axis = template_layout[axis_name]
                        self.assertEqual(template_axis["gridcolor"], expected["grid"])
                        self.assertEqual(template_axis["linecolor"], expected["axis"])
                        self.assertEqual(template_axis["tickcolor"], expected["axis"])
                        self.assertEqual(template_axis["tickfont"]["color"], expected["muted"])
                        self.assertEqual(template_axis["title"]["font"]["color"], expected["text"])
        self.assertEqual(actual["restoredColorways"], [["black", "white"], None, ["green", "cyan"]])

        for original, changed, restored in (
            (["black", "white"], None, ("black", "white")),
            (None, None, None),
            (["black", "white"], ["green", "cyan"], ("green", "cyan")),
        ):
            with self.subTest(original=original, changed=changed):
                figure = go.Figure(layout={"colorway": original, "meta": {"caller": "kept"}})
                design.apply_layout(figure, sequence=["red", "blue"])
                design.apply_layout(figure, sequence=["orange", "purple"])
                if changed is not None:
                    figure.layout.colorway = changed
                design.apply_layout(figure, appearance="dark", colors=10)
                self.assertEqual(figure.layout.colorway, restored)
                self.assertEqual(figure.layout.meta["caller"], "kept")
                self.assertNotIn("embla_sequence", figure.layout.meta)

    def test_bottom_legend_anchor_and_pulse_breakpoints(self):
        figure = go.Figure([
            go.Scatter(x=[0, 1], y=[1, 2], name="Coupler"),
            go.Scatter(x=[0, 1], y=[2, 1], name="Qubit"),
        ])
        figure.update_xaxes(title="Time (ns)")
        design.apply_layout(figure, kind="pulse")
        responsive = figure.layout.meta["embla_responsive"]

        self.assertEqual(figure.layout.legend.orientation, "v")
        self.assertEqual(figure.layout.legend.xref, "paper")
        self.assertEqual(figure.layout.legend.yref, "paper")
        self.assertEqual(responsive["wide"]["legend.orientation"], "v")
        self.assertEqual(responsive["wide"]["legend.xref"], "paper")
        self.assertEqual(responsive["wide"]["margin.b"], figure.layout.margin.b)
        self.assertEqual(responsive["narrow"]["legend.orientation"], "h")
        self.assertEqual(responsive["narrow"]["legend.xref"], "container")
        self.assertEqual(responsive["narrow"]["legend.yref"], "container")
        self.assertEqual(responsive["narrow"]["legend.yanchor"], "bottom")
        self.assertGreater(responsive["narrow"]["margin.b"], responsive["wide"]["margin.b"])
        self.assertEqual(len(figure.layout.meta["embla_sizing"]["itemWidths"]), 2)

        no_legend = go.Figure(figure.data, layout={"showlegend": False})
        ordinary = go.Figure(no_legend)
        design.apply_layout(ordinary)
        design.apply_layout(no_legend, kind="pulse")
        profiles = no_legend.layout.meta["embla_responsive"]
        self.assertEqual(profiles["wide"]["margin.b"], ordinary.layout.margin.b)
        self.assertEqual(profiles["narrow"]["margin.b"], ordinary.layout.margin.b)


def _fixtures():
    examples = [
        ("named lines", [{"x": [0, .5, 1, 2], "y": [-.01, .12, .05, .2],
                           "name": "Ramsey / signal", "mode": "lines"}],
         {"height": 360, "title": {"text": "<b>Coherence</b>"},
          "xaxis": {"title": {"text": "Delay (μs)"}},
          "yaxis": {"title": {"text": "Population"}},
          "meta": {"consumer": "preserved"}, "margin": {"pad": 3}}, "cartesian"),
        ("categorical bars", [{"type": "bar", "x": ["A", "B", "C"], "y": [2, 5, 3],
                                "name": "Series 1"}],
         {"height": 450, "xaxis": {"title": {"text": "Category"}},
          "yaxis": {"title": {"text": "Count"}}, "barmode": "group"}, "cartesian"),
        ("hidden axes / legend", [{"x": [1, 2], "y": [3, 5], "showlegend": False}],
         {"showlegend": False, "xaxis": {"visible": False}, "yaxis": {"visible": False}},
         "cartesian"),
        ("secondary axis", [{"x": [1, 2], "y": [3, 5]}],
         {"yaxis2": {"title": {"text": "Secondary"}, "overlaying": "y", "side": "right"}},
         "cartesian"),
        ("subplot y-axis margin uses widest tick labels", [
            {"x": [0, 1], "y": [0, 1], "name": "Small scale"},
            {"x": [0, 1], "y": [-12000, 12000], "name": "Large scale",
             "xaxis": "x2", "yaxis": "y2"},
         ], {
            "xaxis": {"domain": [0, .44]}, "yaxis": {"domain": [0, 1]},
            "xaxis2": {"domain": [.56, 1], "anchor": "y2"},
            "yaxis2": {"domain": [0, 1], "anchor": "x2", "side": "left",
                       "title": {"text": "Wide tick labels"}},
         }, "cartesian"),
        ("cartesian heatmap margin", [{"type": "heatmap", "x": [0, 1], "y": [0, 1],
                                        "z": [[-.2, .1], [.5, 1.2]]}],
         {"xaxis": {"title": {"text": "x"}}, "yaxis": {"title": {"text": "y"}}},
         "cartesian"),
        ("complex circle", [{"x": [2, 1, 0, 1, 2], "y": [0, 1, 0, -1, 0],
                              "name": "S21", "mode": "lines"}],
         {"height": 360, "xaxis": {"range": [-.25, 2.25], "title": {"text": "Re"}},
          "yaxis": {"range": [-1.25, 1.25], "title": {"text": "Im"}},
          "annotations": [{"text": "Resonance", "x": 1, "y": 0, "showarrow": False}]},
         "complex-plane"),
        ("complex plane with secondary axes",
         [{"x": [0, 1], "y": [0, 1]}, {"x": [-1, 1], "y": [-1, 1], "xaxis": "x2", "yaxis": "y2"}],
         {"xaxis": {"range": [-2, 2]}, "yaxis": {"range": [-1.5, 1.5]},
          "xaxis2": {"range": [-2, 2], "overlaying": "x", "side": "top"},
          "yaxis2": {"range": [-1.5, 1.5], "overlaying": "y", "side": "right"}},
         "complex-plane"),
    ]
    fixtures = [
        {"label": label, "data": data, "layout": layout,
         "options": {"appearance": appearance, "colors": colors, "kind": kind}}
        for label, data, layout, kind in examples
        for appearance in ("light", "dark") for colors in (5, 10, 20)
    ]
    overrides = [
        ("full chart theme", {
            "paper": "#101820", "plot": "#18222C", "text": "#E0E6EA",
            "muted": "#A8B2BA", "grid": "#2A3642", "axis": "#56626E",
        }, ["#E41A1C", "#377EB8", "#4DAF4A", "#984EA3", "#FF7F00"]),
        ("partial chart theme", {"grid": "#123456", "plot": None}, None),
    ]
    for label, chrome, sequence in overrides:
        options = {"appearance": "dark", "colors": 5, "kind": "cartesian", "chrome": chrome}
        if sequence is not None:
            options["sequence"] = sequence
        fixtures.append({
            "label": label,
            "data": [{"x": [0, 1], "y": [0, 1], "name": "Series", "mode": "lines"}],
            "layout": {"xaxis": {"title": {"text": "x"}},
                       "yaxis": {"title": {"text": "y"}},
                       "xaxis2": {"title": {"text": "x2"}, "overlaying": "x"},
                       "yaxis2": {"title": {"text": "y2"}, "overlaying": "y"}},
            "options": options,
        })
    for appearance in ("light", "dark"):
        fixtures.append({
            "label": "sequential, diverging and caller-authored heatmaps",
            "data": [
                {"type": "heatmap", "z": [[0, 1], [None, .4]], "x": [0, 1], "y": [0, 1]},
                {"type": "heatmap", "z": [[-1, 0], [.4, 1]], "zmid": 0},
                {"type": "heatmap", "z": [[0, 1]], "colorscale": [[0, "black"], [1, "white"]]},
                {"type": "heatmap", "z": ["500", "999"], "x": [0, 1], "y": [0, 1]},
            ],
            "layout": {"showlegend": False, "height": 400},
            "options": {"kind": "heatmap", "appearance": appearance},
        })
    fixtures.append({
        "label": "implicit trace axis belongs only to the primary axis",
        "data": [
            {"x": [0, 1], "y": [-900000, 900000], "yaxis": None},
            {"x": [0, 1], "y": [-1, 1], "yaxis": "y2"},
        ],
        "layout": {"height": 360, "yaxis": {"side": "right"}, "yaxis2": {"side": "left"}},
        "options": {"kind": "cartesian"},
    })
    return fixtures


_NODE_RUNNER = """
import fs from 'node:fs';
const request = JSON.parse(fs.readFileSync(0, 'utf8'));
const fetchHttp = globalThis.fetch;
globalThis.fetch = url => fetchHttp(new URL(new URL(url).pathname.split('/').pop(), request.base + '/outputs/'));
const recipe = await import(request.module);
const before = JSON.stringify(request.fixtures);
const layouts = request.fixtures.map(f => recipe.applyLayout(f.data, f.layout, f.options));
const restoredColorways = [
  [['black', 'white'], undefined],
  [undefined, undefined],
  [['black', 'white'], ['green', 'cyan']],
].map(([original, changed]) => {
  let layout = recipe.applyLayout([], {colorway: original, meta: {caller: 'kept'}}, {sequence: ['red', 'blue']});
  layout = recipe.applyLayout([], layout, {sequence: ['orange', 'purple']});
  if (changed) layout.colorway = changed;
  layout = recipe.applyLayout([], layout, {appearance: 'dark', colors: 10});
  if (layout.meta.embla_sequence || layout.meta.caller !== 'kept') throw Error('Sequence metadata leaked or lost caller metadata');
  return layout.colorway ?? null;
});
console.log(JSON.stringify({layouts, config: recipe.config, tokens: recipe.tokens,
  version: recipe.plotlyVersion, inputsUnchanged: JSON.stringify(request.fixtures) === before,
  restoredColorways}));
"""


if __name__ == "__main__":
    unittest.main()
