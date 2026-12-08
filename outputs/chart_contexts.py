"""Color recipes and shared figure data for the bar and table gallery pages."""

import inspect
from html import escape
from pprint import pformat

from design import CHROME, FONT, apply_layout
from gallery import bars as grouped_bars
from review import bars, table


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
TABLE_COLORS = {
    "light": {
        "header": "#E4EBF3", "row": "#FFFFFF", "stripe": "#F3F5F8",
        "focus": "#E8F2F0", "rule": "#DAE1E8", "text": "#252D38",
    },
    "dark": {
        "header": "#333F4E", "row": "#22262D", "stripe": "#2A2F38",
        "focus": "#263F3D", "rule": "#414B58", "text": "#EDF2F6",
    },
}


def bar_example(example, appearance, *, slides=False):
    """Use fill and outline for bars, with shape separating point roles."""
    palette = BAR_COLORS[appearance]
    figure = bars() if example == "coherence" else grouped_bars()
    for index, trace in enumerate(figure.select_traces(selector={"type": "bar"})):
        trace.marker.update(
            color=palette["fills"][index],
            line=dict(color=palette["outlines"][index], width=1.5),
            pattern=dict(shape=("", "/", ".")[index], fgcolor=palette["outlines"][index],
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
    """Add row bands and focus the final column without encoding a status."""
    palette = TABLE_COLORS[appearance]
    figure = table(appearance)
    trace = figure.data[0]
    values = [list(column) for column in trace.cells.values]
    banding = [palette["row"], palette["stripe"]] * (len(values[0]) // 2 + 1)
    bands = banding[:len(values[0])]
    values[-1] = [f"<b>{value}</b>" for value in values[-1]]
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
        values=values, fill_color=[bands, bands, bands, [palette["focus"]] * len(bands)],
        line_color=palette["rule"], align=alignment,
        height=64 if slides else 42,
        font=dict(family=FONT, color=palette["text"], size=26 if slides else 16),
    )
    return apply_layout(figure, appearance, kind="table")


def show_chart(example, context):
    """Embed the two figure appearances for one live Askr chart."""
    def figure(appearance):
        slides = context == "slides"
        if example == "coherence-table":
            return table_example(appearance, slides=slides)
        return bar_example(example, appearance, slides=slides)

    light, dark = (figure(appearance).to_json() for appearance in ("light", "dark"))
    print(
        f'<div data-embla-chart="{context}" data-embla-managed>'
        f'<script type="application/json" data-appearance="light">{light}</script>'
        f'<script type="application/json" data-appearance="dark">{dark}</script>'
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
            "Emphasis": ("focus",), "Rule": ("rule",), "Text": ("text",),
        }
        palette = TABLE_COLORS
    else:
        columns = {
            "Blue bar": ("fills", 0), "Teal bar": ("fills", 1), "Amber bar": ("fills", 2),
            "Model": ("model",), "Reference": ("reference",),
        }
        palette = BAR_COLORS
    cells = "".join(f'<th scope="col">{role}</th>' for role in columns)
    rows = []
    for appearance, colors in palette.items():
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
