"""Copyable Embla presentation recipe; not an installed or accepted API.

Only appearance defaults belong here. Figures own data, units, geometry,
axis ranges, and any figure-specific layout. Invalid inputs use native errors.
"""

import json
import math
from pathlib import Path
import re

import plotly.graph_objects as go

# This file and the browser recipe consume one checked-in presentation source.
_TOKENS = json.loads(Path(__file__).with_name("embla-tokens.json").read_text())
SEQUENCES = {
    appearance: {int(size): colors for size, colors in sequences.items()}
    for appearance, sequences in _TOKENS["sequences"].items()
}
CHROME = _TOKENS["chrome"]
SCALES = _TOKENS["scales"]
FONT = _TOKENS["font"]
METRICS = _TOKENS["metrics"]
_SPACING = _TOKENS["spacing"]
OUTER = _SPACING["outer"]
STANDOFF = _SPACING["standoff"]
TITLE_LEADING = _SPACING["titleLeading"]
TITLE_DESCENT = _SPACING["titleDescent"]
COLORBAR_XPAD = _SPACING["colorbarXpad"]
COLORBAR_BEFORE_TICKS = _SPACING["colorbarBeforeTicks"]
CONFIG = _TOKENS["config"]
PLOTLY_VERSION = _TOKENS["plotlyVersion"]


def _effective_chrome(appearance, chrome=None):
    """Fill omitted chart surface colors from the selected Embla appearance."""
    return {**CHROME[appearance], **_chrome_overrides(chrome)}


def _chrome_overrides(chrome):
    return {key: value for key, value in (chrome or {}).items() if value is not None}


def template(appearance, colors=5, *, chrome=None, sequence=None):
    """Clone native light/dark defaults and apply presentation colors and type."""
    color_overrides = bool(_chrome_overrides(chrome))
    chrome = _effective_chrome(appearance, chrome)
    sequence = sequence if sequence is not None else SEQUENCES[appearance][colors]
    result = go.layout.Template(_TOKENS["nativeTemplates"][appearance])
    result.layout.update(
        paper_bgcolor=chrome["paper"],
        plot_bgcolor=chrome["plot"],
        title={"font": {"family": FONT, "size": METRICS["title"]}},
        legend={"font": {"family": FONT, "size": METRICS["legend"]}},
        font={
            "family": FONT,
            "size": 16,
            "color": chrome["text"],
        },
        colorway=sequence,
        xaxis={"gridcolor": chrome["grid"], "automargin": True,
               "tickfont": {"color": chrome["muted"]},
               "title": {"font": {"size": METRICS["axis"]}, "standoff": STANDOFF},
               "linecolor": chrome["axis"], "zeroline": False},
        yaxis={"gridcolor": chrome["grid"], "automargin": True,
               "tickfont": {"color": chrome["muted"]},
               "title": {"font": {"size": METRICS["axis"]}, "standoff": STANDOFF},
               "linecolor": chrome["axis"], "zeroline": False},
    )
    if color_overrides:
        result.layout.update(
            title={"font": {"color": chrome["text"]}},
            legend={"font": {"color": chrome["text"]}},
            hoverlabel={"bgcolor": chrome["plot"], "bordercolor": chrome["axis"],
                        "font": {"family": FONT, "size": METRICS["tick"],
                                 "color": chrome["text"]}},
            xaxis={"tickcolor": chrome["axis"],
                   "title": {"font": {"color": chrome["text"]}}},
            yaxis={"tickcolor": chrome["axis"],
                   "title": {"font": {"color": chrome["text"]}}},
        )
    for trace in result.data.scatter:
        trace.update(_TOKENS["traceDefaults"]["scatter"])
    for trace in result.data.bar:
        trace.update(_TOKENS["traceDefaults"]["bar"])
    return result


def _numbers(values) -> list[float]:
    if values is None:
        return []
    return [float(v) for v in values if isinstance(v, (int, float)) and not isinstance(v, bool)]


def _text_px(text: str, size: int) -> int:
    """Estimate English label advances; native automargin handles font differences."""
    text = re.sub(r"<[^>]*>", "", text)
    width = 0.0
    for ch in text:
        if ch.isdigit():
            width += 0.50
        elif ch == ".":
            width += 0.25
        elif ch == " ":
            width += 0.28
        elif ch == "/":
            width += 0.33
        elif ch in "()":
            width += 0.35
        else:
            width += 0.53
    return math.ceil(width * size)


def _nice_step(span: float) -> float:
    raw = span / 5 if span else 1
    exp = math.floor(math.log10(raw)) if raw > 0 else 0
    frac = raw / 10**exp
    nice = 1 if frac <= 1 else 2 if frac <= 2 else 5 if frac <= 5 else 10
    return nice * 10**exp


def _fmt_tick(value: float, step: float) -> str:
    if abs(value) < 1e-8:
        value = 0.0
    if step >= 1 and abs(value - round(value)) < 1e-6:
        return str(int(round(value)))
    decimals = max(0, -math.floor(math.log10(step))) if step > 0 else 0
    return f"{value:.{decimals}f}"


def _span(fig: go.Figure, axis: str) -> tuple[float, float] | None:
    ax = fig.layout[axis]
    if ax.range is not None:
        return float(ax.range[0]), float(ax.range[1])
    attr = "x" if axis.startswith("x") else "y"
    trace_axis = axis[0] + axis[5:]
    values: list[float] = []
    for trace in fig.data:
        if (getattr(trace, f"{attr}axis", None) or attr) != trace_axis:
            continue
        if getattr(trace, "type", None) == "heatmap":
            values.extend(_numbers(getattr(trace, attr)))
        else:
            values.extend(_numbers(getattr(trace, attr, None)))
    if not values:
        return None
    return min(values), max(values)


def _tick_width(fig: go.Figure, axis: str, size: int) -> int:
    span = _span(fig, axis)
    if span is None:
        return 0
    lo, hi = span
    step = _nice_step(hi - lo)
    start = math.ceil(lo / step - 1e-9) * step
    labels = []
    value = start
    while value <= hi + step * 1e-6 and len(labels) < 12:
        labels.append(_fmt_tick(value, step))
        value += step
    if not labels:
        return 0
    return max(_text_px(label, size) for label in labels)


def _left_ink(fig: go.Figure, metrics: dict) -> int:
    # Subplots can expose several left-side y axes; reserve for the widest one.
    axis_names = [name for name in fig.layout.to_plotly_json()
                  if re.fullmatch(r"yaxis\d*", name)] or ["yaxis"]
    widths = []
    for name in axis_names:
        axis = fig.layout[name]
        if axis.visible is False or axis.side == "right":
            continue
        ink = _SPACING["axisTickGap"]
        if axis.showticklabels is not False:
            ink += _tick_width(fig, name, metrics["tick"])
        if axis.title and axis.title.text:
            ink += STANDOFF + metrics["axis"] + _SPACING["axisTitleHeightExtra"]
        widths.append(ink)
    return max(widths, default=0)


def _bottom_ink(fig: go.Figure, metrics: dict) -> int:
    if fig.layout.xaxis.visible is False:
        return 0
    ink = _SPACING["axisTickGap"] + (metrics["tick"] + _SPACING["xTickHeightExtra"])
    if fig.layout.xaxis.title and fig.layout.xaxis.title.text:
        ink += _SPACING["xTitleGap"] + (metrics["axis"] + _SPACING["axisTitleHeightExtra"])
    return ink


def _legend_names(fig: go.Figure) -> list[str]:
    if fig.layout.showlegend is False:
        return []
    names = []
    for trace in fig.data:
        if getattr(trace, "type", None) == "heatmap":
            continue
        if trace.showlegend is False or not getattr(trace, "name", None):
            continue
        names.append(trace.name)
    return names


def _z_tick_width(trace, size: int) -> int:
    values = []
    for row in trace.z if trace.z is not None else ():
        cells = row if hasattr(row, "__iter__") and not isinstance(row, str) else (row,)
        for cell in cells:
            if cell is None:
                continue
            value = float(cell)
            if math.isfinite(value):
                values.append(value)
    if not values:
        return 0
    lo, hi = min(values), max(values)
    step = _nice_step(hi - lo)
    start = math.ceil(lo / step - 1e-9) * step
    labels = []
    value = start
    while value <= hi + step * 1e-6 and len(labels) < 12:
        labels.append(_fmt_tick(value, step))
        value += step
    if not labels:
        return 0
    return max(_text_px(label, size) for label in labels)


def _place_legend(fig: go.Figure) -> None:
    """Anchor the horizontal legend to the figure edge, below the plotting area."""
    if not _legend_names(fig):
        return
    fig.update_layout(legend=_TOKENS["legend"])


def _right_margin(fig: go.Figure, metrics: dict) -> int:
    stacks = []
    for trace in fig.data:
        if getattr(trace, "type", None) == "heatmap" and trace.showscale is not False:
            stacks.append(_z_tick_width(trace, metrics["tick"]) + COLORBAR_BEFORE_TICKS + OUTER)
    if not stacks:
        stacks.append(_tick_width(fig, "xaxis", metrics["tick"]) // 2 + OUTER)
    return max(stacks)


def _frame(fig: go.Figure, metrics: dict, color: str | None = None) -> None:
    """Pad the diagram ink from the image edge. The modebar is not part of that ink."""
    _place_legend(fig)
    _title_inside(fig, size=metrics["title"], color=color)
    text = fig.layout.title.text if fig.layout.title else None
    title_gap = OUTER + TITLE_LEADING + TITLE_DESCENT
    top = OUTER + metrics["title"] + title_gap if text else OUTER
    legend_reserve = (METRICS["legend"] + _SPACING["legendRowGap"] + _SPACING["legendGap"]
                      if _legend_names(fig) else 0)
    fig.update_layout(
        margin={
            "l": _left_ink(fig, metrics) + OUTER,
            "r": _right_margin(fig, metrics),
            "t": top,
            "b": _bottom_ink(fig, metrics) + OUTER + legend_reserve,
            "autoexpand": True,
        },
        title_automargin=False,
    )


def _title_inside(fig: go.Figure, *, size: int, color: str | None = None) -> None:
    """Keep the title inside the diagram, above the plot."""
    text = fig.layout.title.text if fig.layout.title else None
    if not text:
        return
    font = {"family": FONT, "size": size, "color": color or fig.layout.title.font.color}
    fig.update_layout(
        title={
            "text": text,
            "font": font,
            "xref": "container",
            "x": 0,
            "xanchor": "left",
            "yref": "paper",
            "y": 1,
            "yanchor": "bottom",
            "pad": {"b": OUTER + TITLE_LEADING + TITLE_DESCENT, "l": OUTER, "t": 0},
        },
    )




def apply_layout(fig, appearance="light", colors=5, kind="cartesian", *,
                 chrome=None, sequence=None):
    """Apply one presentation layout after setting figure data, titles and geometry.

    Text-based margins differ by content so the intended outer ink padding stays
    16 px. Native automargin accommodates actual font metrics and wrapped legends.
    Pulse breakpoint layouts travel with the figure for the HTML observer.
    """
    chrome_overrides = chrome
    chrome = _effective_chrome(appearance, chrome_overrides)
    fig.update_layout(template=template(appearance, colors, chrome=chrome_overrides, sequence=sequence),
                      paper_bgcolor=chrome["paper"], plot_bgcolor=chrome["plot"],
                      font=dict(family=FONT, size=METRICS["tick"], color=chrome["text"]),
                      title_font=dict(family=FONT, size=METRICS["title"], color=chrome["text"]),
                      legend_font=dict(family=FONT, size=METRICS["legend"], color=chrome["text"]),
                      hoverlabel=dict(bgcolor=chrome["plot"], bordercolor=chrome["axis"],
                                      font=dict(family=FONT, size=METRICS["tick"], color=chrome["text"])))
    _apply_sequence(fig, sequence)
    fig.update_xaxes(title_font=dict(family=FONT, size=METRICS["axis"], color=chrome["text"]),
                     tickfont=dict(size=METRICS["tick"], color=chrome["muted"]),
                     title_standoff=STANDOFF, gridcolor=chrome["grid"], linecolor=chrome["axis"],
                     tickcolor=chrome["axis"], zeroline=False, automargin=True)
    fig.update_yaxes(title_font=dict(family=FONT, size=METRICS["axis"], color=chrome["text"]),
                     tickfont=dict(size=METRICS["tick"], color=chrome["muted"]),
                     title_standoff=STANDOFF, gridcolor=chrome["grid"], linecolor=chrome["axis"],
                     tickcolor=chrome["axis"], zeroline=False, automargin=True)
    # Layout profiles reserve content space without owning data or coordinate ranges.
    if kind == "heatmap":
        _cartesian_layout(fig, chrome, use_heatmap_template=True)
        _heatmap_scale_defaults(fig, chrome)
    else:
        {"cartesian": _cartesian_layout, "complex-plane": _complex_plane_layout,
         "pulse": _pulse_layout, "three-d": _three_d_layout,
         "diagram": _diagram_layout, "table": _table_layout}[kind](fig, chrome)
    return fig


def _apply_sequence(fig, sequence):
    """Restore the caller's colorway when an explicit Embla override ends."""
    meta = dict(fig.layout.meta or {})
    previous = meta.pop("embla_sequence", None)
    authored = fig.layout.colorway
    if previous and authored == tuple(previous["applied"]):
        authored = previous["authored"]
    if sequence is not None:
        meta["embla_sequence"] = {"authored": authored, "applied": sequence}
        fig.layout.colorway = sequence
    elif previous:
        fig.layout.colorway = authored
    if previous or sequence is not None:
        fig.layout.meta = meta or None


def _cartesian_layout(fig, chrome, *, use_heatmap_template=False):
    for trace in fig.data:
        if use_heatmap_template and trace.type == "heatmap":
            continue
        colorbar = getattr(trace, "colorbar", None)
        if colorbar is not None:
            colorbar.update(tickfont=dict(size=METRICS["tick"], color=chrome["muted"]),
                            xpad=COLORBAR_XPAD, thickness=30,
                            title_font=dict(size=METRICS["axis"], color=chrome["text"]))
    _frame(fig, METRICS)
    legend_widths = [_SPACING["legendSymbolWidth"] + _text_px(name, METRICS["legend"])
                     for name in _legend_names(fig)]
    _figure_sizing(fig, legend_widths=legend_widths)


def _heatmap_scale_defaults(fig, chrome):
    """Keep each heatmap's defaults in its template slot so trace options win."""
    defaults = fig.layout.template.data.heatmap
    scales = _TOKENS["scales"]["shared"]
    heatmaps = [trace for trace in fig.data if trace.type == "heatmap"]
    fig.layout.template.data.heatmap = [
        _heatmap_template_entry(defaults[index % len(defaults)], scales, trace, chrome)
        for index, trace in enumerate(heatmaps)
    ] or defaults


def _heatmap_template_entry(default, scales, trace, chrome):
    entry = default.to_plotly_json()
    entry.setdefault("colorbar", {}).update(
        thickness=30, xpad=COLORBAR_XPAD,
        tickfont={"size": METRICS["tick"], "color": chrome["muted"]},
        title={"font": {"size": METRICS["axis"], "color": chrome["text"]}},
    )
    if trace.colorscale is None:
        entry["colorscale"] = scales["diverging" if trace.zmid is not None else "sequential"]
        entry["autocolorscale"] = False
    return entry


def _figure_sizing(fig, *, legend_widths=(), reserve_toolbar=False):
    # Let HTML containers grow for wrapped legends instead of shrinking the axes.
    meta = dict(fig.layout.meta or {})
    meta["embla_sizing"] = dict(height=fig.layout.height or _SPACING["defaultHeight"],
        itemWidths=list(legend_widths),
        rowHeight=METRICS["legend"] + _SPACING["legendRowGap"],
        legendGap=_SPACING["legendGap"],
        marginBottom=fig.layout.margin.b,
        sideMargins=fig.layout.margin.l + fig.layout.margin.r,
        toolbarBreakpoint=_SPACING["toolbarBreakpoint"], toolbarTop=fig.layout.margin.t)
    if reserve_toolbar:
        meta["embla_sizing"]["reserveToolbar"] = True
    fig.update_layout(meta=meta)


def _complex_plane_layout(fig, chrome):
    """Keep real and imaginary units equal while preserving authored ranges."""
    _cartesian_layout(fig, chrome)
    fig.update_xaxes(constrain="domain")
    fig.update_yaxes(scaleanchor="x", scaleratio=1, constrain="domain")


def _pulse_layout(fig, chrome):
    _cartesian_layout(fig, chrome)
    base = fig.layout.margin.to_plotly_json()
    names = _legend_names(fig)
    legend_width = max((_text_px(name, METRICS["legend"]) for name in names), default=0) + 40
    legend_reserve = (METRICS["legend"] + _SPACING["legendRowGap"] + _SPACING["legendGap"]
                      if names else 0)
    wide = {"legend.orientation": "v", "legend.x": 1.02, "legend.y": 1,
            "legend.xanchor": "left", "legend.yanchor": "top",
            "legend.xref": "paper", "legend.yref": "paper",
            "margin.r": OUTER + legend_width, "margin.b": base["b"] - legend_reserve}
    narrow = {"legend.orientation": "h", "legend.x": 0, "legend.y": 0,
              "legend.xanchor": "left", "legend.yanchor": "bottom",
              "legend.xref": "container", "legend.yref": "container",
              "margin.r": base["r"], "margin.b": base["b"]}
    legend_widths = [_SPACING["legendSymbolWidth"] + _text_px(name, METRICS["legend"])
                     for name in names]
    _figure_sizing(fig, legend_widths=legend_widths)
    meta = dict(fig.layout.meta or {})
    meta["embla_responsive"] = dict(breakpoint=540, narrow=narrow, wide=wide)
    fig.update_layout(meta=meta)
    fig.update_layout(wide)


def _three_d_layout(fig, chrome):
    _title_inside(fig, size=METRICS["title"])
    top = OUTER + METRICS["title"] + OUTER + TITLE_LEADING + TITLE_DESCENT if fig.layout.title.text else OUTER
    bottom = OUTER + 144 if fig.layout.sliders or fig.layout.updatemenus else OUTER
    fig.update_layout(margin=dict(l=OUTER, r=OUTER, t=top, b=bottom),
                      scene_bgcolor=chrome["plot"])
    for name in ("xaxis", "yaxis", "zaxis"):
        getattr(fig.layout.scene, name).update(backgroundcolor=chrome["plot"], gridcolor=chrome["grid"],
            linecolor=chrome["axis"], tickfont=dict(size=METRICS["tick"], color=chrome["muted"]),
            title_font=dict(size=METRICS["axis"], color=chrome["text"]))
    _figure_sizing(fig)


def _diagram_layout(fig, chrome):
    fig.update_layout(margin=dict(l=OUTER, r=OUTER, t=OUTER, b=OUTER))
    _figure_sizing(fig, reserve_toolbar=True)
    # Figure annotations own their semantic colors and positions.


def _table_layout(fig, chrome):
    fig.update_layout(margin=dict(l=OUTER, r=OUTER, t=OUTER, b=OUTER))
    table = next(trace for trace in fig.data if trace.type == "table")
    row_count = len(table.cells.values[0])
    fig.update_layout(height=2 * OUTER + (table.header.height or 32) + row_count * (table.cells.height or 30))
    _figure_sizing(fig, reserve_toolbar=True)
