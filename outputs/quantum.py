"""Illustrative figures for visual review; no consumer data or device model.

Geometry and analytic rotations belong to these named examples. Appearance
choices are candidates, not an accepted Embla API.
"""

import math
import plotly.graph_objects as go
from plotly.colors import sample_colorscale
from plotly.subplots import make_subplots
from design import SEQUENCES, CHROME, apply_layout

def appearance(fig, style, dark, kind="cartesian"):
    if style == "default":
        fig.update_layout(template="plotly")
        return fig
    return apply_layout(fig, "dark" if dark else "light", kind=kind)


def pulse(style="reference", dark=True):
    """Schematic normalized frequency tracks; a 40 ns interaction window."""
    fig = go.Figure()
    for label, idle, active in [("Coupler", 2.7, 2.2), ("Qᵢ", 1.7, 1.1), ("Qⱼ", 1.1, 1.1)]:
        fig.add_trace(go.Scatter(x=[0, 20, 20, 60, 60, 100],
            y=[idle, idle, active, active, idle, idle], mode="lines", name=label,
            line=dict(width=3), hovertemplate=label + "<br>t = %{x} ns<extra></extra>"))
    fig.add_vrect(x0=20, x1=60, fillcolor="#7BAED0", opacity=.12, line_width=0)
    fig.add_annotation(x=40, y=3.15, text="Interaction · 40 ns", showarrow=False)
    fig.update_layout(height=350, hovermode="x unified", meta=dict(embla_kind="pulse"))
    fig.update_xaxes(title="Time (ns)", range=[0, 100])
    fig.update_yaxes(title="Frequency · schematic", showticklabels=False, range=[.7, 3.4])
    return appearance(fig, style, dark, kind="pulse")


def bloch(style="reference", dark=True, axes=False):
    """Animate a pulse sequence and compare ideal and T₁/T₂-damped Bloch vectors."""
    mode = "dark" if dark else "light"
    colors = _bloch_colors(mode)
    times, stages, ideal, damped = _pulse_sequence()
    fig = make_subplots(
        rows=2, cols=1, specs=[[{"type": "scene"}], [{"type": "xy"}]],
        row_heights=[.82, .18], vertical_spacing=.01,
    )
    _sphere(fig, colors, row=1, col=1)
    _state_markers(fig, colors, row=1, col=1)
    state_indices = _state_traces(fig, colors, ideal[0], damped[0], row=1, col=1)
    _pulse_timeline(fig, times, stages, colors, row=2, col=1)
    dynamic_traces = [
        *state_indices, len(fig.data) - 1,
    ]
    fig.frames = [
        _pulse_frame(index, time, ideal[:index + 1], damped[:index + 1],
                     dynamic_traces)
        for index, time in enumerate(times)
    ]
    fig.update_layout(
        height=700, meta=dict(embla_kind="bloch"),
        scene=dict(
            aspectmode="cube", domain=dict(y=[.25, 1]),
            camera=dict(eye=dict(x=1.45, y=1.35, z=.9)),
            bgcolor=CHROME[mode]["plot"],
            **{
                f"{axis}axis": dict(
                    visible=axes, range=[-1.15, 1.15],
                    title=axis, backgroundcolor=CHROME[mode]["plot"],
                    gridcolor=CHROME[mode]["grid"],
                )
                for axis in "xyz"
            },
        ),
        xaxis2=dict(
            title="Sequence time (ns)", range=[times[0], times[-1]],
            tickvals=[(start + end) / 2 for start, end, _ in stages],
            ticktext=[label for _, _, label in stages],
            showgrid=False, zeroline=False, automargin=True,
        ),
        yaxis2=dict(range=[0, 1], visible=False, fixedrange=True),
        showlegend=True,
        legend=dict(orientation="h", x=.5, xanchor="center", y=1.02),
        margin=dict(l=40, r=35, t=64, b=100),
        updatemenus=[dict(
            type="buttons", direction="left", x=0, y=1.06,
            xanchor="left", yanchor="top", active=-1, showactive=False,
            buttons=[
                dict(label="▶ Play", method="animate",
                     args=[None, dict(frame=dict(duration=75, redraw=True),
                                      transition=dict(duration=0), fromcurrent=True)]),
                dict(label="Ⅱ Pause", method="animate",
                     args=[[None], dict(mode="immediate",
                                        frame=dict(duration=0, redraw=False))]),
            ],
        )],
        sliders=[dict(
            x=.02, len=.96, y=-.18, minorticklen=0,
            currentvalue=dict(prefix="Sequence time: ", suffix=" ns"),
            steps=[
                dict(label=f"{time:g}", method="animate",
                     args=[[str(index)], dict(mode="immediate",
                                              frame=dict(duration=0, redraw=True),
                                              transition=dict(duration=0))])
                for index, time in enumerate(times)
            ],
        )],
    )
    if style != "default":
        fig.layout.updatemenus[0].update(
            bgcolor=colors["control"], bordercolor=colors["wire"],
            font=dict(color=colors["text"]),
        )
        fig.layout.sliders[0].update(
            bgcolor=colors["wire"], activebgcolor=colors["accent"],
            bordercolor=colors["wire"], font=dict(color=colors["text"]),
        )
    appearance(fig, style, dark, kind="three-d")
    return fig


def _bloch_colors(mode):
    sequence = SEQUENCES[mode][10]
    return {
        "surface": CHROME[mode]["grid"],
        "wire": CHROME[mode]["axis"],
        "ideal": sequence[0],
        "damped": sequence[3],
        "accent": sequence[1],
        "control": CHROME[mode]["plot"],
        "text": CHROME[mode]["text"],
    }


def _rotate(vector, axis, angle):
    """Apply a right-handed Bloch-sphere rotation using Rodrigues' formula."""
    x, y, z = vector
    ax, ay, az = axis
    cosine, sine = math.cos(angle), math.sin(angle)
    dot = ax * x + ay * y + az * z
    cross = (ay * z - az * y, az * x - ax * z, ax * y - ay * x)
    return [
        x * cosine + cross[0] * sine + ax * dot * (1 - cosine),
        y * cosine + cross[1] * sine + ay * dot * (1 - cosine),
        z * cosine + cross[2] * sine + az * dot * (1 - cosine),
    ]


def _pulse_sequence():
    """Sample RX90, free evolution, RY90, free evolution, and RX−90."""
    stages = [
        (0, 20, "X₉₀"),
        (20, 90, "Idle · Δ"),
        (90, 110, "Y₉₀"),
        (110, 180, "Idle · Δ"),
        (180, 200, "X₋₉₀"),
    ]
    samples = 10
    times = [0.0]
    ideal_states = [[0.0, 0.0, 1.0]]
    damped_states = [[0.0, 0.0, 1.0]]
    pulse_specs = ((1.0, 0.0, 0.0, math.pi / 2), None,
                   (0.0, 1.0, 0.0, math.pi / 2), None,
                   (1.0, 0.0, 0.0, -math.pi / 2))
    t1_ns, t2_ns = 500.0, 300.0
    detuning_radians_per_ns = 2 * math.pi * .001

    for stage, pulse in zip(stages, pulse_specs):
        start, end, _ = stage
        duration = (end - start) / samples
        for sample in range(1, samples + 1):
            previous_ideal = ideal_states[-1]
            previous_damped = damped_states[-1]
            if pulse is None:
                phase = detuning_radians_per_ns * duration
                free_evolution = (0.0, 0.0, 1.0, phase)
                next_ideal = _rotate(previous_ideal, free_evolution[:3], phase)
                relaxed = _rotate(previous_damped, free_evolution[:3], phase)
                next_damped = [
                    relaxed[0] * math.exp(-duration / t2_ns),
                    relaxed[1] * math.exp(-duration / t2_ns),
                    1 + (relaxed[2] - 1) * math.exp(-duration / t1_ns),
                ]
            else:
                axis = pulse[:3]
                angle = pulse[3] / samples
                next_ideal = _rotate(previous_ideal, axis, angle)
                next_damped = _rotate(previous_damped, axis, angle)
            ideal_states.append(next_ideal)
            damped_states.append(next_damped)
            times.append(start + duration * sample)
    return times, stages, ideal_states, damped_states


def _sphere(fig, colors, *, row, col):
    """Draw a translucent sphere and three latitude/longitude guide circles."""
    divisions = 16
    ring_count = 32
    longitude = [2 * math.pi * i / ring_count for i in range(ring_count + 1)]
    latitude = [-math.pi / 2 + math.pi * i / divisions for i in range(divisions + 1)]
    x = [[math.cos(phi) * math.cos(theta) for theta in longitude] for phi in latitude]
    y = [[math.cos(phi) * math.sin(theta) for theta in longitude] for phi in latitude]
    z = [[math.sin(phi) for _ in longitude] for phi in latitude]
    fig.add_trace(go.Surface(
        x=x, y=y, z=z, showscale=False, hoverinfo="skip",
        colorscale=[[0, colors["surface"]], [1, colors["surface"]]],
        opacity=.10, showlegend=False,
    ), row=row, col=col)
    angles = [2 * math.pi * i / 96 for i in range(97)]
    for plane in ("xy", "xz", "yz"):
        coordinates = {name: [0.0] * len(angles) for name in "xyz"}
        coordinates[plane[0]] = [math.cos(angle) for angle in angles]
        coordinates[plane[1]] = [math.sin(angle) for angle in angles]
        fig.add_trace(go.Scatter3d(
            **coordinates, mode="lines", line=dict(color=colors["wire"], width=2),
            hoverinfo="skip", showlegend=False,
        ), row=row, col=col)
    fig.add_trace(go.Scatter3d(
        x=[0, 0], y=[0, 0], z=[-1, 1], mode="lines+text",
        text=["|1⟩", "|0⟩"], textposition="top center",
        line=dict(color=colors["wire"], width=2),
        hoverinfo="skip", showlegend=False,
    ), row=row, col=col)


def _state_markers(fig, colors, *, row, col):
    fig.add_trace(go.Scatter3d(
        x=[0, 0], y=[0, 0], z=[1, -1], mode="markers",
        marker=dict(size=4, color=colors["wire"]),
        text=["|0⟩", "|1⟩"], hoverinfo="skip", showlegend=False,
    ), row=row, col=col)


def _vector_traces(vector, color, name, *, row, col, width):
    """Return a trajectory line, visible vector shaft, and vector arrowhead."""
    x, y, z = vector
    return [
        go.Scatter3d(
            x=[0, x], y=[0, y], z=[0, z], mode="lines",
            line=dict(color=color, width=width), name=name,
            hovertemplate="r = (%{x:.2f}, %{y:.2f}, %{z:.2f})<extra>%{fullData.name}</extra>",
        ),
        go.Cone(
            x=[x - .12 * x], y=[y - .12 * y], z=[z - .12 * z],
            u=[.12 * x], v=[.12 * y], w=[.12 * z],
            anchor="tail", sizemode="absolute", sizeref=.20,
            colorscale=[[0, color], [1, color]], showscale=False,
            hoverinfo="skip", showlegend=False,
        ),
    ]


def _state_traces(fig, colors, ideal, damped, *, row, col):
    for color, name in ((colors["ideal"], "Ideal trajectory"),
                        (colors["damped"], "T₁/T₂ trajectory")):
        fig.add_trace(go.Scatter3d(
            x=[0], y=[0], z=[1], mode="lines",
            line=dict(color=color, width=4), name=name,
            hoverinfo="skip",
        ), row=row, col=col)
    trajectory_indices = [len(fig.data) - 2, len(fig.data) - 1]
    for vector, color, name in (
        (ideal, colors["ideal"], "Ideal vector"),
        (damped, colors["damped"], "T₁/T₂ vector"),
    ):
        shaft, arrow = _vector_traces(vector, color, name, row=row, col=col, width=7)
        shaft.showlegend = True
        fig.add_trace(shaft, row=row, col=col)
        fig.add_trace(arrow, row=row, col=col)
    return [*trajectory_indices, len(fig.data) - 4, len(fig.data) - 3,
            len(fig.data) - 2, len(fig.data) - 1]


def _pulse_timeline(fig, times, stages, colors, *, row, col):
    pulse_colors = (colors["ideal"], colors["accent"], colors["damped"])
    for index, (start, end, label) in enumerate(stages):
        is_idle = label.startswith("Idle")
        color = colors["wire"] if is_idle else pulse_colors[index // 2]
        opacity = .25 if is_idle else .72
        fig.add_trace(go.Scatter(
            x=[start, end, end, start, start],
            y=[.15, .15, .85, .85, .15],
            mode="lines", fill="toself",
            fillcolor=color, opacity=opacity,
            line=dict(color=color, width=1), showlegend=False,
            hovertemplate=f"{label}<br>%{{x}} ns<extra></extra>",
        ), row=row, col=col)
        if not is_idle:
            fig.add_trace(go.Scatter(
                x=[(start + end) / 2], y=[.5], mode="text",
                text=[label], textfont=dict(color=colors["text"], size=13),
                hoverinfo="skip", showlegend=False,
            ), row=row, col=col)
    fig.add_trace(go.Scatter(
        x=[times[0], times[0]], y=[0, 1], mode="lines",
        line=dict(color=colors["accent"], width=3),
        hoverinfo="skip", showlegend=False,
    ), row=row, col=col)


def _pulse_frame(index, time, ideal_states, damped_states, trace_indices):
    """Update both Bloch paths, vector arrows, and the pulse-time cursor."""
    ideal_x, ideal_y, ideal_z = zip(*ideal_states)
    damped_x, damped_y, damped_z = zip(*damped_states)
    ideal, damped = ideal_states[-1], damped_states[-1]
    moving = [
        go.Scatter3d(x=ideal_x, y=ideal_y, z=ideal_z),
        go.Scatter3d(x=damped_x, y=damped_y, z=damped_z),
        go.Scatter3d(x=[0, ideal[0]], y=[0, ideal[1]], z=[0, ideal[2]]),
        _arrow_frame(ideal),
        go.Scatter3d(x=[0, damped[0]], y=[0, damped[1]], z=[0, damped[2]]),
        _arrow_frame(damped),
        go.Scatter(x=[time, time], y=[0, 1]),
    ]
    return go.Frame(
        name=str(index), traces=trace_indices, data=moving,
        layout=dict(sliders=[dict(active=index)]),
    )


def _arrow_frame(vector):
    x, y, z = vector
    return go.Cone(
        x=[.88 * x], y=[.88 * y], z=[.88 * z],
        u=[.12 * x], v=[.12 * y], w=[.12 * z],
    )


def curves(style="reference", dark=True):
    """Analytical envelope family for judging overlapping line colors."""
    fig = go.Figure()
    x = list(range(61))
    decay_times = [19, 14, 10, 8, 6, 4]
    mode = "dark" if dark else "light"
    colors = sample_colorscale(SEQUENCES[mode][20], len(decay_times))
    for tau, color in zip(decay_times, colors):
        y = [.3 * (t / tau) * math.exp(1 - t / tau) for t in x]
        line = dict(width=2.5)
        if style != "default":
            line["color"] = color
        fig.add_trace(go.Scatter(x=x, y=y, mode="lines", name=f"τ = {tau}", line=line))
    fig.update_layout(height=400, hovermode="x unified")
    fig.update_xaxes(title="Step N")
    fig.update_yaxes(title="Illustrative envelope")
    return appearance(fig, style, dark)
