"""Color recipes and shared figure data for the bar and table gallery pages."""

import inspect
import json
import math
from html import escape
from pprint import pformat

import plotly.graph_objects as go

from design import CHROME, FONT, SCALES, apply_layout
from gallery import bars as grouped_bars, heatmap as analytical_field
from review import bars, heatmaps, table


BAR_COLORS = {
    "light": {
        "fills": ("#6DA6D6", "#67B9A8", "#E2AB64"),
        "outlines": ("#245784", "#176458", "#884B13"),
        "model": "#243D5A",
        "reference": "#78528F",
    },
    "dark": {
        "fills": ("#376B99", "#2F7A6E", "#9A6634"),
        "outlines": ("#A3CFF9", "#91DFCB", "#FFD099"),
        "model": "#DBE7F5",
        "reference": "#E3B9FA",
    },
}
BAR_PATTERNS = ("", "/", ".")
TABLE_COLORS = {
    "light": {
        "header": "#E4EBF3", "row": "#FFFFFF", "stripe": "#F3F5F8",
        "rule": "#DAE1E8", "text": "#252D38",
    },
    "dark": {
        "header": "#333F4E", "row": "#22262D", "stripe": "#2A2F38",
        "rule": "#414B58", "text": "#EDF2F6",
    },
}
SEMANTIC_COLORS = {
    "light": {
        "increase": "#078479", "decrease": "#C34F6B", "interval": "#7541A1",
        "review": "#FFDE9B", "hold": "#F6CDDA", "ready": "#BCE9D9",
        "increase_cell": "#D4F1E8", "decrease_cell": "#F8DAE4",
    },
    "dark": {
        "increase": "#52D5B5", "decrease": "#F788AB", "interval": "#CE9CFF",
        "review": "#664B19", "hold": "#683247", "ready": "#145743",
        "increase_cell": "#1E5046", "decrease_cell": "#5B3044",
    },
}

POPULATION_COLORS = (
    ("Ground", "", "#4086CC", "#254A73"),
    ("Excited", "/", "#A674DC", "#49336A"),
    ("Leakage", ".", "#F0AD54", "#6A3C12"),
)

CHANNELS = ("Q1", "Q2", "Q3", "Q4", "Q5")
REFERENCE_US = (22.4, 27.1, 18.6, 33.8, 24.0)
UPDATED_US = (26.2, 25.0, 18.6, 39.2, 22.8)


def bar_example(example, appearance, *, slides=False):
    """Use fill and outline for bars, with shape separating point roles."""
    palette = BAR_COLORS[appearance]
    figure = bars() if example == "coherence" else grouped_bars()
    for index, trace in enumerate(figure.select_traces(selector={"type": "bar"})):
        trace.marker.update(
            color=palette["fills"][index],
            line=dict(color=palette["outlines"][index], width=1.5),
            pattern=dict(shape=BAR_PATTERNS[index], fgcolor=palette["outlines"][index],
                         fillmode="overlay", solidity=0.2),
        )
    if example == "coherence":
        surface = CHROME[appearance]["plot"]
        model, reference = tuple(figure.select_traces(selector={"type": "scatter"}))
        model.marker.update(color=palette["model"], size=13,
                            line=dict(color=surface, width=2))
        reference.marker.update(color=surface, size=13,
                                line=dict(color=palette["reference"], width=2.5))
        figure.data[0].name = "Illustrative T₁"
        figure.data[1].name = "Illustrative T₂*"
        model.name = "Model"
        reference.name = "2 T₁ limit"
    else:
        figure.update_layout(title_text="Grouped comparison")
    figure.update_layout(height=464 if slides else 414, hovermode="closest")
    return apply_layout(figure, appearance)


def table_example(appearance, *, slides=False):
    """Use the same row banding for all metrics in the coherence summary."""
    palette = TABLE_COLORS[appearance]
    figure = table(appearance)
    trace = figure.data[0]
    values = [list(column) for column in trace.cells.values]
    banding = [palette["row"], palette["stripe"]] * (len(values[0]) // 2 + 1)
    bands = banding[:len(values[0])]
    # Plotly can overrun a right-aligned cell when Reveal scales its SVG text.
    numeric_alignment = "center" if slides else "right"
    alignment = ["left", numeric_alignment, numeric_alignment, numeric_alignment]
    trace.columnwidth = [0.8, 1.1, 1.05, 1.05]
    trace.header.update(
        values=["<b>Qubit</b>", "<b>f₀₁</b><br>GHz", "<b>T₁</b><br>µs", "<b>T₂*</b><br>µs"],
        fill_color=palette["header"], line_color=palette["rule"],
        align=alignment, height=76 if slides else 56,
        font=dict(family=FONT, color=palette["text"], size=26 if slides else 16),
    )
    trace.cells.update(
        values=values, fill_color=[bands] * len(values),
        line_color=palette["rule"], align=alignment,
        height=64 if slides else 42,
        font=dict(family=FONT, color=palette["text"], size=26 if slides else 16),
    )
    return apply_layout(figure, appearance, kind="table")


def population_example(appearance, *, slides=False):
    """Show the parts of a normalized population without tinting the plot."""
    population_values = ((68, 52, 43, 31), (28, 39, 45, 51), (4, 9, 12, 18))
    figure = go.Figure()
    for (name, pattern, fill, ink), values in zip(POPULATION_COLORS, population_values):
        figure.add_bar(
            name=name, x=["A", "B", "C", "D"], y=values,
            marker=dict(color=fill, line=dict(color=ink, width=1),
                        pattern=dict(shape=pattern, fgcolor=ink, solidity=0.2)),
            hovertemplate="%{y:.0f}%<extra>%{fullData.name}</extra>",
        )
    figure.update_layout(height=440 if slides else 382, barmode="stack")
    figure.update_yaxes(title_text="Population", range=[0, 100], ticksuffix="%")
    return apply_layout(figure, appearance)


def change_example(appearance, *, slides=False):
    """Keep sign visible in position and labels as well as color."""
    colors = SEMANTIC_COLORS[appearance]
    changes = [round(updated - reference, 1) for reference, updated in zip(REFERENCE_US, UPDATED_US)]
    figure = go.Figure(go.Bar(
        x=changes, y=CHANNELS, orientation="h",
        marker_color=[colors["increase"] if value >= 0 else colors["decrease"] for value in changes],
        text=[_signed(value) for value in changes], textposition="outside",
        textfont=dict(color=CHROME[appearance]["text"], size=16),
        hovertemplate="%{y}: %{x:+.1f} µs<extra></extra>",
    ))
    figure.update_layout(height=430 if slides else 350)
    figure.update_xaxes(title_text="Change in T₁ (µs)", range=[-3.9, 7.4])
    figure.update_yaxes(autorange="reversed")
    figure = apply_layout(figure, appearance)
    figure.update_xaxes(zeroline=True, zerolinewidth=2, zerolinecolor=CHROME[appearance]["muted"])
    return figure


def interval_example(appearance, *, slides=False):
    """Compare overlapping estimates with a positional and marker cue."""
    colors = SEMANTIC_COLORS[appearance]
    locations = list(range(len(CHANNELS)))
    figure = go.Figure()
    estimates = (
        ("Reference", REFERENCE_US, [2.1, 2.4, 1.8, 3.2, 2.5], -0.12, "circle", colors["interval"]),
        ("Updated", UPDATED_US, [2.8, 1.7, 2.1, 2.6, 1.9], 0.12, "diamond", colors["increase"]),
    )
    for name, values, deviations, offset, symbol, color in estimates:
        figure.add_scatter(
            name=name, x=values, y=[row + offset for row in locations],
            customdata=list(zip(CHANNELS, deviations, strict=True)),
            mode="markers", marker=dict(symbol=symbol, size=12, color=color),
            error_x=dict(type="data", array=deviations, color=color, thickness=2, width=5),
            hovertemplate="%{customdata[0]}: %{x:.1f} ± %{customdata[1]:.1f} µs<extra>%{fullData.name}</extra>",
        )
    figure.update_layout(height=440 if slides else 380, hovermode="closest")
    figure.update_xaxes(title_text="T₁ (µs)", range=[13, 45])
    figure.update_yaxes(tickvals=locations, ticktext=CHANNELS, range=[4.5, -0.5])
    return apply_layout(figure, appearance)


def status_example(appearance, *, slides=False):
    """Keep a short textual status in each colored cell."""
    states = ["Ready", "Review", "Hold", "Ready", "Review"]
    colors = SEMANTIC_COLORS[appearance]
    state_fills = [colors[state.lower()] for state in states]
    return _colored_table(
        appearance, slides=slides, headers=("Qubit", "Check", "Status"),
        values=(CHANNELS, ("Readout", "Reset", "Bias", "Readout", "Drift"), states),
        fills=state_fills, column_widths=(0.8, 1.15, 1.05), numeric=False,
    )


def delta_table_example(appearance, *, slides=False):
    """Use signed text with diverging fills and a neutral zero."""
    colors = SEMANTIC_COLORS[appearance]
    neutral = TABLE_COLORS[appearance]["stripe"]
    changes = [round(updated - reference, 1) for reference, updated in zip(REFERENCE_US, UPDATED_US)]
    fills = [colors["increase_cell"] if value > 0 else colors["decrease_cell"] if value < 0 else neutral
             for value in changes]
    return _colored_table(
        appearance, slides=slides, headers=("Qubit", "Before<br>µs", "After<br>µs", "Δ T₁<br>µs"),
        values=(CHANNELS, [f"{value:.1f}" for value in REFERENCE_US],
                [f"{value:.1f}" for value in UPDATED_US], [_signed(value) for value in changes]),
        fills=fills, column_widths=(0.8, 1, 1, 1), numeric=True,
    )


def yield_table_example(appearance, *, slides=False):
    """Shade normalized pass rates on one 0–100% scale."""
    rates = (41, 64, 72, 83, 97)
    figure = _colored_table(
        appearance, slides=slides, headers=("Qubit", "Pass<br>count", "Pass<br>rate"),
        values=(CHANNELS, [f"{rate} / 100" for rate in rates], [f"{rate}%" for rate in rates]),
        fills=[_yield_fill(appearance, rate) for rate in rates],
        column_widths=(0.9, 1.2, 1.1), numeric=True,
    )
    figure.data[0].meta = {"passRates": rates}
    return figure


def _yield_fill(appearance, rate):
    base, high = (("#F7FAFC", "#8FCBE9") if appearance == "light" else ("#202C38", "#235E7D"))
    return "#" + "".join(
        f"{round(int(base[i:i+2], 16) * (1 - rate / 100) + int(high[i:i+2], 16) * rate / 100):02x}"
        for i in (1, 3, 5)
    )


def _colored_table(appearance, *, slides, headers, values, fills, column_widths, numeric):
    palette = TABLE_COLORS[appearance]
    bands = [palette["row" if row % 2 == 0 else "stripe"] for row in range(len(fills))]
    alignment = ["left"] + ["right" if numeric and not slides else "center"] * (len(headers) - 1)
    font = dict(family=FONT, color=palette["text"], size=25 if slides else 16)
    trace = go.Table(
        columnwidth=column_widths,
        header=dict(values=[f"<b>{value}</b>" for value in headers], align=alignment,
                    fill_color=palette["header"], line_color=palette["rule"], font=font,
                    height=68 if slides else 52),
        cells=dict(values=[*values[:-1], [f"<b>{value}</b>" for value in values[-1]]],
                   fill_color=[*[bands] * (len(headers) - 1), fills], align=alignment,
                   line_color=palette["rule"], font=font, height=60 if slides else 40),
    )
    return apply_layout(go.Figure(trace), appearance, kind="table")


def _signed(value):
    return f"{value:+.1f}".replace("-", "−") if value else "0.0"


def heatmap_example(example, appearance, *, slides=False, colorful=False):
    """Build a heatmap example with a fixed Embla scale and domain."""
    if example == "analytical-field":
        figure = analytical_field()
    elif example == "readout-matrix":
        figure = _readout_matrix()
    elif example == "frequency-bias-map":
        figure = _frequency_bias_map()
    else:
        sequential, signed = heatmaps()
        figure = sequential if example == "rabi-population" else signed
    trace = figure.data[0]
    scale = "sequential" if example in ("rabi-population", "readout-matrix") else "diverging"
    stops = SCALES["colorful" if colorful else "shared"][scale]
    limits = {
        "rabi-population": (0, 1), "readout-matrix": (0, 1),
        "signed-chevrons": (-1, 1), "analytical-field": (-1, 1),
        "frequency-bias-map": (-1.2, 1.2),
    }[example]
    labels = {
        "rabi-population": "P(|1⟩)", "signed-chevrons": "⟨Z⟩",
        "analytical-field": "sin x cos y", "readout-matrix": "Assignment probability",
        "frequency-bias-map": "Δf₀₁ (MHz)",
    }
    trace.update(colorscale=stops, autocolorscale=False,
                 zmin=limits[0], zmax=limits[1],
                 zmid=0 if scale == "diverging" else None,
                 colorbar=dict(title_text=labels[example], len=0.92))
    figure.update_layout(height=446 if slides else 416, title_text=None)
    return apply_layout(figure, appearance, kind="heatmap")


def _readout_matrix():
    """Illustrative assignment probabilities with explicit cell labels."""
    states = ("|0⟩", "|1⟩", "|2⟩")
    probabilities = [
        [0.972, 0.024, 0.004],
        [0.031, 0.951, 0.018],
        [0.009, 0.037, 0.954],
    ]
    figure = go.Figure(go.Heatmap(
        x=states, y=states, z=probabilities, zmin=0, zmax=1,
        showscale=True, hovertemplate="prepared %{y}, assigned %{x}<br>%{z:.1%}<extra></extra>",
    ))
    for row, prepared in zip(probabilities, states):
        for value, assigned in zip(row, states):
            figure.add_annotation(x=assigned, y=prepared, text=f"{value:.1%}",
                                  showarrow=False, font=dict(color="#FFFFFF" if value > .65 else "#15253D"))
    figure.update_layout(height=420, showlegend=False)
    figure.update_xaxes(title_text="Assigned state", type="category", side="bottom")
    figure.update_yaxes(title_text="Prepared state", type="category", autorange="reversed")
    return figure


def _frequency_bias_map():
    """Synthetic signed response surface over bias and frequency offset."""
    offsets = [round(-2 + index * 0.1, 1) for index in range(41)]
    biases = [round(-0.5 + index * 0.025, 3) for index in range(41)]
    values = [
        [0.88 * math.sin(math.pi * bias) * math.exp(-0.12 * offset**2) - 0.12 * offset
         for offset in offsets]
        for bias in biases
    ]
    figure = go.Figure(go.Heatmap(
        x=offsets, y=biases, z=values, zmin=-1.2, zmax=1.2, zmid=0,
        colorbar=dict(title_text="Δf₀₁ (MHz)"),
        hovertemplate="Δf = %{z:.2f} MHz<br>offset = %{x:.1f} MHz<br>bias = %{y:.3f} Φ₀<extra></extra>",
    ))
    figure.update_layout(height=416)
    figure.update_xaxes(title_text="Drive frequency offset (MHz)")
    figure.update_yaxes(title_text="Normalized bias offset (Φ₀)")
    return figure


THREE_D_EXAMPLES = (
    "chip-geometry", "tetrahedral-mesh", "electric-field", "packaging-assembly",
    "bloch-no-axes", "bloch-axes",
)


def show_chart(example, context, *, colorful=False):
    """Embed the two figure appearances for one live Askr chart."""
    def figure(appearance):
        if example == "coherence-table":
            builder = table_example
        elif example in ("coherence", "grouped"):
            return bar_example(example, appearance, slides=context == "slides")
        elif example in (
            "rabi-population", "signed-chevrons", "analytical-field",
            "readout-matrix", "frequency-bias-map",
        ):
            return heatmap_example(example, appearance, slides=context == "slides", colorful=colorful)
        elif example in ("bloch-no-axes", "bloch-axes"):
            from quantum import bloch

            return bloch(dark=appearance == "dark", axes=example == "bloch-axes")
        elif example in THREE_D_EXAMPLES:
            from three_d_examples import three_d_example

            return three_d_example(example, appearance, slides=context == "slides")
        else:
            builder = {
                "population": population_example, "change": change_example, "interval": interval_example,
                "status": status_example, "delta-table": delta_table_example,
                "yield-table": yield_table_example,
            }[example]
        return builder(appearance, slides=context == "slides")

    light, dark = (figure(appearance).to_json() for appearance in ("light", "dark"))
    frames = ""
    deferred = ""
    if example in THREE_D_EXAMPLES:
        light_spec, dark_spec = json.loads(light), json.loads(dark)
        if example in ("bloch-no-axes", "bloch-axes"):
            frames_json = json.dumps(light_spec.pop("frames"), separators=(",", ":"))
            dark_spec.pop("frames")
            frames = f'<script type="application/json" data-animation-frames>{frames_json}</script>'
        if dark_spec["data"] == light_spec["data"]:
            dark_spec.pop("data")
        deferred = f' data-embla-3d style="min-height:{light_spec["layout"]["height"]}px"'
        light, dark = (json.dumps(spec, separators=(",", ":")) for spec in (light_spec, dark_spec))
    table = " data-embla-table" if example in ("coherence-table", "status", "delta-table", "yield-table") else ""
    print(
        f'<div data-embla-chart="{context}" data-example="{example}" '
        f'data-color-scale="{"colorful" if colorful else "shared"}" data-embla-managed{deferred}{table}>'
        f'<script type="application/json" data-appearance="light">{light}</script>'
        f'<script type="application/json" data-appearance="dark">{dark}</script>'
        f'{frames}'
        '</div>'
    )


def show_color_recipe(example):
    """Show the values and the same styling code used by the rendered figure."""
    if example == "table":
        imports = "from design import FONT, apply_layout\nfrom review import table"
        palette, name, recipe = TABLE_COLORS, "TABLE_COLORS", table_example
        call = 'table_example("light")'
    else:
        imports = ("from design import CHROME, apply_layout\nfrom review import bars\n"
                   "from gallery import bars as grouped_bars")
        palette, name, recipe = BAR_COLORS, "BAR_COLORS", bar_example
        call = 'bar_example("coherence", "light")'
    source = escape(f"{imports}\n\n{name} = {pformat(palette, sort_dicts=False)}"
                    f"\n\n{inspect.getsource(recipe)}\n{call}.show()")
    print('<details class="embla-copyable-source"><summary>Plotly color recipe</summary>'
          f'<pre><code>{source}</code></pre></details>')


def show_color_swatches(example):
    """Show which visual role each hex value serves in both appearances."""
    if example == "table":
        columns = {
            "Header": ("header",), "Row": ("row",), "Alternate row": ("stripe",),
            "Ready": ("ready",), "Review": ("review",),
            "Hold": ("hold",), "Increase": ("increase_cell",), "Decrease": ("decrease_cell",),
        }
        palette = TABLE_COLORS
        cells = "".join(f'<th scope="col">{role}</th>' for role in columns)
        rows = []
        for appearance, colors in palette.items():
            colors = {**colors, **SEMANTIC_COLORS[appearance]}
            swatches = []
            for key, *index in columns.values():
                color = colors[key][index[0]] if index else colors[key]
                swatches.append(
                    f'<td><span aria-hidden="true" style="display:block;height:1rem;'
                    f'width:2.5rem;background:{color};border:1px solid currentColor"></span>'
                    f'<code>{color}</code></td>'
                )
            label = appearance.capitalize()
            rows.append(f'<tr><th scope="row">{label}</th>{"".join(swatches)}</tr>')
        print(
            '<div class="table-responsive"><table class="table" aria-label="Color values">'
            f'<thead><tr><th scope="col">Appearance</th>{cells}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>'
        )
        return

    role_groups = [
        ("Grouped bars", [
            (f"Series {index + 1}",
             (BAR_COLORS["light"]["fills"][index], BAR_COLORS["light"]["outlines"][index]),
             (BAR_COLORS["dark"]["fills"][index], BAR_COLORS["dark"]["outlines"][index]))
            for index in range(3)
        ]),
        ("Stacked populations", [
            (name,
             (fill, outline), (fill, outline))
            for name, _, fill, outline in POPULATION_COLORS
        ]),
        ("Signed change", [
            (name.capitalize(),
             (SEMANTIC_COLORS["light"][name], None),
             (SEMANTIC_COLORS["dark"][name], None))
            for name in ("increase", "decrease")
        ]),
        ("Markers and intervals", [
            ("Model point · square", (BAR_COLORS["light"]["model"], None),
             (BAR_COLORS["dark"]["model"], None)),
            ("2 T₁ limit · diamond outline", (None, BAR_COLORS["light"]["reference"]),
             (None, BAR_COLORS["dark"]["reference"])),
            ("Reference interval", (SEMANTIC_COLORS["light"]["interval"], None),
             (SEMANTIC_COLORS["dark"]["interval"], None)),
            ("Updated interval", (SEMANTIC_COLORS["light"]["increase"], None),
             (SEMANTIC_COLORS["dark"]["increase"], None)),
        ]),
    ]

    def color_cell(pair):
        fill, outline = pair
        color = fill or outline
        style = f'background:{fill or "transparent"};border:2px solid {outline or fill};'
        swatch = (f'<span aria-hidden="true" style="display:inline-block;width:.7rem;height:.7rem;'
                  f'vertical-align:middle;{style}"></span> ')
        if fill is not None and outline is not None:
            return (swatch + f'Fill <code class="text-nowrap">{fill}</code><br>'
                    f'<span aria-hidden="true" style="display:inline-block;width:.7rem;height:.7rem;'
                    f'vertical-align:middle;background:transparent;border:2px solid {outline};"></span> '
                    f'Outline <code class="text-nowrap">{outline}</code>')
        return swatch + f'<code class="text-nowrap">{color}</code>'

    for title, group in role_groups:
        rows = "".join(
            f'<tr><th scope="row">{name}</th><td>{color_cell(light)}</td><td>{color_cell(dark)}</td></tr>'
            for name, light, dark in group
        )
        print(
            f'<h3>{title}</h3><table class="table table-sm" aria-label="{title} color roles">'
            '<colgroup><col style="width:36%"><col style="width:32%">'
            '<col style="width:32%"></colgroup>'
            '<thead><tr><th scope="col">Role</th><th scope="col">Light</th>'
            f'<th scope="col">Dark</th></tr></thead><tbody>{rows}</tbody></table>'
        )


def show_heatmap_scales():
    """Render scale swatches and directly copyable Plotly stop lists."""
    from pathlib import Path

    tokens = json.loads(Path(__file__).with_name("embla-tokens.json").read_text())
    alternatives = tokens["heatmapAlternatives"]
    groups = (
        ("Shared · Sequential", "shared", "sequential", "Values from 0 to 1.",
         (("Mint", alternatives["sequential"]["Mint"]),)),
        ("Colorful · Sequential", "colorful", "sequential", "Values from 0 to 1.",
         (("Sunset", alternatives["sequential"]["Sunset"]),)),
        ("Shared · Diverging", "shared", "diverging", "Negative to positive, centered at 0.",
         (("Blue–orange", alternatives["diverging"]["Blue–orange"]),)),
        ("Colorful · Diverging", "colorful", "diverging", "Negative to positive, centered at 0.",
         (("Plum–teal", alternatives["diverging"]["Plum–teal"]),)),
    )

    def card(name, stops, domain, role):
        gradient = ", ".join(f"{color} {position * 100:g}%" for position, color in stops)
        labels = domain
        code = "colorscale = " + pformat(stops, width=78, sort_dicts=False)
        escaped = escape(code)
        endpoints = "".join(f"<span>{label}</span>" for label in labels)
        return (
            '<article class="embla-scale-card">'
            f'<h4>{escape(name)} <small>{role}</small></h4>'
            f'<div class="embla-scale-swatch" role="img" aria-label="{escape(name)} gradient, {", ".join(labels)}" '
            f'style="background:linear-gradient(to right,{gradient})"></div>'
            f'<p>{endpoints}</p>'
            '<details><summary>Plotly colorscale</summary>'
            f'<div class="embla-scale-source"><pre><code>{escaped}</code></pre>'
            '<button type="button" data-copy-scale>Copy</button></div></details>'
            '</article>'
        )

    for heading, palette, kind, domain_note, extras in groups:
        stops = SCALES[palette][kind]
        domain = ("0", "1") if kind == "sequential" else ("−1", "0", "+1")
        primary_name = "Blue" if palette == "shared" and kind == "sequential" else {
            ("colorful", "sequential"): "Viridis",
            ("shared", "diverging"): "Red–blue",
            ("colorful", "diverging"): "Purple–green",
        }.get((palette, kind), "Blue")
        cards = [card(primary_name, stops, domain, "Embla palette")]
        cards.extend(card(name, colors, domain, "Alternative") for name, colors in extras)
        print(
            f'<section class="embla-scale-group" aria-label="{escape(heading)}">'
            f'<h3>{escape(heading)}</h3><p>{domain_note}</p>'
            f'<div class="embla-scale-grid">{"".join(cards)}</div></section>'
        )
