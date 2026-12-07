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
    return [{"label": label, "data": data, "layout": layout,
             "options": {"appearance": appearance, "colors": colors, "kind": kind}}
            for label, data, layout, kind in examples
            for appearance in ("light", "dark") for colors in (5, 10, 20)]


_NODE_RUNNER = """
import fs from 'node:fs';
const request = JSON.parse(fs.readFileSync(0, 'utf8'));
const fetchHttp = globalThis.fetch;
globalThis.fetch = url => fetchHttp(new URL(new URL(url).pathname.split('/').pop(), request.base + '/outputs/'));
const recipe = await import(request.module);
const before = JSON.stringify(request.fixtures);
const layouts = request.fixtures.map(f => recipe.applyLayout(f.data, f.layout, f.options));
console.log(JSON.stringify({layouts, config: recipe.config, tokens: recipe.tokens,
  version: recipe.plotlyVersion, inputsUnchanged: JSON.stringify(request.fixtures) === before}));
"""


if __name__ == "__main__":
    unittest.main()
