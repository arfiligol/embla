"""Illustrative Plotly geometry, mesh, field, and package inspection figures.

These small, deterministic fixtures are presentation examples only. They are
not SCQ device models, solver results, or CAD imports.
"""

from __future__ import annotations

import itertools
import math

import plotly.graph_objects as go

from design import CHROME, SEQUENCES, apply_layout


def _colors(appearance: str) -> tuple[str, ...]:
    return tuple(SEQUENCES[appearance][10])


def _box(x0, x1, y0, y1, z0, z1, color, *, opacity=1, name=None, showlegend=True):
    """Return a cuboid mesh; coordinates describe its six planar faces."""
    vertices = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    faces = [
        (0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6),
        (0, 4, 5), (0, 5, 1), (1, 5, 6), (1, 6, 2),
        (2, 6, 7), (2, 7, 3), (3, 7, 4), (3, 4, 0),
    ]
    return go.Mesh3d(
        x=[v[0] for v in vertices], y=[v[1] for v in vertices], z=[v[2] for v in vertices],
        i=[face[0] for face in faces], j=[face[1] for face in faces], k=[face[2] for face in faces],
        color=color, opacity=opacity, flatshading=True, name=name,
        hovertemplate=f"{name}<extra></extra>" if name else None,
        showlegend=showlegend, legendgroup=name, showscale=False,
    )


def _base(appearance: str, *, height: int, title: str, slides: bool) -> go.Figure:
    mode = appearance if appearance in ("light", "dark") else "light"
    figure = go.Figure()
    figure.update_layout(
        title=None if slides else title,
        height=450 if slides else height,
        showlegend=True,
        scene=dict(
            aspectmode="data",
            camera=dict(eye=dict(x=1.85, y=1.95, z=1.5)),
            domain=dict(y=[0.12, 1]),
            xaxis_title="x (normalized)", yaxis_title="y (normalized)", zaxis_title="z (normalized)",
        ),
        meta={"embla_kind": "three-d", "embla_data": "synthetic illustration"},
    )
    apply_layout(figure, mode, kind="three-d")
    # The Plotly scene controls grid/axis surfaces as well as the common frame.
    figure.update_layout(scene=dict(
        bgcolor=CHROME[mode]["plot"],
        xaxis=dict(showbackground=True, showgrid=True, zeroline=False),
        yaxis=dict(showbackground=True, showgrid=True, zeroline=False),
        zaxis=dict(showbackground=True, showgrid=True, zeroline=False),
    ))
    return figure


def _geometry(appearance: str, slides: bool) -> go.Figure:
    """CPW substrate with an airbridge and two bump-contact markers."""
    palette = _colors(appearance)
    figure = _base(appearance, height=480, slides=slides, title="CPW with airbridge · schematic")
    figure.add_trace(_box(-6, 6, -3, 3, -1.2, -0.3, palette[0], opacity=.28, name="Substrate"))
    # Center trace and ground planes sit on the substrate; the gap is visible.
    figure.add_trace(_box(-6, 6, -.38, .38, -.28, -.12, palette[1], name="Center trace"))
    figure.add_trace(_box(-6, 6, -3, -1.0, -.28, -.12, palette[2], opacity=.9, name="Ground"))
    figure.add_trace(_box(-6, 6, 1.0, 3, -.28, -.12, palette[2], opacity=.9, name="Ground", showlegend=False))
    # Bridge is raised over the center conductor on short supports.
    figure.add_trace(_box(-.22, .22, -.95, .95, .12, .30, palette[3], name="Airbridge"))
    figure.add_trace(_box(-.22, .22, -.95, -.78, -.12, .12, palette[3], name="Support"))
    figure.add_trace(_box(-.22, .22, .78, .95, -.12, .12, palette[3], name="Support", showlegend=False))
    figure.add_trace(go.Scatter3d(
        x=[-4.7, 4.7], y=[0, 0], z=[-.08, -.08], mode="markers+text",
        text=["Port 1", "Port 2"], textposition="top center",
        marker=dict(size=6, color=palette[4], symbol="diamond"),
        textfont=dict(size=14, color=CHROME[appearance]["text"]), name="Ports",
        showlegend=False,
        hovertemplate="Illustrative port<extra></extra>",
    ))
    figure.update_layout(scene=dict(xaxis_range=[-7, 7], yaxis_range=[-4, 4], zaxis_range=[-1.5, 1.0]))
    return figure


def _mesh(appearance: str, slides: bool) -> go.Figure:
    """Small explicit tetrahedral mesh in a CPW cross-section volume."""
    palette = _colors(appearance)
    figure = _base(appearance, height=470, slides=slides, title="Coarse tetrahedral mesh · schematic")
    # Eight corners of a normalized dielectric volume, split into six tetrahedra.
    vertices = [
        (0, 0, 0), (2, 0, 0), (2, 1, 0), (0, 1, 0),
        (0, 0, 1), (2, 0, 1), (2, 1, 1), (0, 1, 1),
    ]
    cells = [(0, 1, 2, 6), (0, 2, 3, 6), (0, 3, 7, 6),
             (0, 7, 4, 6), (0, 4, 5, 6), (0, 5, 1, 6)]
    faces = []
    edges = set()
    for cell in cells:
        a, b, c, d = cell
        faces.extend(((a, b, c), (a, b, d), (a, c, d), (b, c, d)))
        edges.update(tuple(sorted(pair)) for pair in itertools.combinations(cell, 2))
    figure.add_trace(go.Mesh3d(
        x=[p[0] for p in vertices], y=[p[1] for p in vertices], z=[p[2] for p in vertices],
        i=[f[0] for f in faces], j=[f[1] for f in faces], k=[f[2] for f in faces],
        color=palette[0], opacity=.20, flatshading=True, hoverinfo="skip",
        name="Dielectric elements",
    ))
    ex, ey, ez = [], [], []
    for u, v in sorted(edges):
        ex.extend((vertices[u][0], vertices[v][0], None))
        ey.extend((vertices[u][1], vertices[v][1], None))
        ez.extend((vertices[u][2], vertices[v][2], None))
    figure.add_trace(go.Scatter3d(
        x=ex, y=ey, z=ez, mode="lines", line=dict(color=palette[1], width=4),
        hoverinfo="skip", name="Element edges",
    ))
    figure.add_trace(go.Scatter3d(
        x=[p[0] for p in vertices], y=[p[1] for p in vertices], z=[p[2] for p in vertices],
        mode="markers", marker=dict(size=4, color=palette[3]), hovertemplate="Mesh node<extra></extra>",
        name="Nodes",
    ))
    figure.update_layout(scene=dict(
        xaxis_title="x (normalized)", yaxis_title="y (normalized)", zaxis_title="z (normalized)",
        xaxis_range=[-.15, 2.15], yaxis_range=[-.15, 1.15], zaxis_range=[-.15, 1.15],
    ))
    return figure


def _field(appearance: str, slides: bool) -> go.Figure:
    """Analytic normalized electrostatic-like field, with a sampled vector view."""
    palette = _colors(appearance)
    figure = _base(appearance, height=485, slides=slides, title="Pad field · analytical illustration")
    grid = [i / 4 for i in range(-8, 9)]
    xs, ys = [], []
    values = []
    for x in grid:
        for y in grid:
            # Smooth decaying scalar around a central pad; normalized to [0, 1].
            r2 = x * x + y * y + .18
            xs.append(x)
            ys.append(y)
            values.append(math.exp(-r2 / 1.8))
    figure.add_trace(go.Scatter3d(
        x=xs, y=ys, z=[.15] * len(xs), mode="markers",
        marker=dict(size=4, color=values, colorscale="Viridis", cmin=0, cmax=1,
                    colorbar=dict(title="Normalized field", len=.72), opacity=.9),
        hovertemplate="x=%{x:.2f}<br>y=%{y:.2f}<br>|E|/E₀=%{marker.color:.2f}<extra></extra>",
        name="Scalar samples",
    ))
    # Sparse radial arrows show a vector direction without suggesting solver output.
    vx, vy, vz, uu, vv, ww = [], [], [], [], [], []
    for x in (-1.5, -.75, .75, 1.5):
        for y in (-1.5, -.75, .75, 1.5):
            norm = math.hypot(x, y) or 1
            vx.append(x); vy.append(y); vz.append(.15)
            uu.append(-x / norm); vv.append(-y / norm); ww.append(0)
    figure.add_trace(go.Cone(
        x=vx, y=vy, z=vz, u=uu, v=vv, w=ww, anchor="tail",
        sizemode="absolute", sizeref=.32, colorscale=[[0, palette[2]], [1, palette[2]]],
        showscale=False, hoverinfo="skip", name="Illustrative field direction",
    ))
    figure.add_trace(_box(-.55, .55, -.55, .55, -.04, .08, palette[4], opacity=.72, name="Pad"))
    figure.update_layout(scene=dict(
        xaxis_title="x", yaxis_title="y", zaxis_title="z",
        xaxis_range=[-2.2, 2.2], yaxis_range=[-2.2, 2.2], zaxis_range=[-.35, .8],
        camera=dict(eye=dict(x=2.35, y=2.4, z=2.0), center=dict(x=0, y=0, z=-0.18)),
    ))
    return figure


def _packaging(appearance: str, slides: bool) -> go.Figure:
    """Exploded view of a generic enclosure, lid, chip, and carrier."""
    palette = _colors(appearance)
    figure = _base(appearance, height=480, slides=slides, title="Package assembly · exploded inspection view")
    figure.add_trace(_box(-4.2, 4.2, -3.0, 3.0, -.55, -.15, palette[0], opacity=.26, name="Carrier"))
    figure.add_trace(_box(-1.1, 1.1, -.85, .85, -.05, .20, palette[1], name="Chip"))
    # Four simplified bump contacts under the chip.
    for x in (-.75, .75):
        for y in (-.5, .5):
            figure.add_trace(go.Scatter3d(
                x=[x], y=[y], z=[-.12], mode="markers",
                marker=dict(size=7, color=palette[3], symbol="circle"),
                hovertemplate="Illustrative bump contact<extra></extra>", showlegend=False,
            ))
    # Four walls and a separately exploded lid make the assembly order visible.
    walls = [(-4.2, -3.8, -3, 3), (3.8, 4.2, -3, 3),
             (-3.8, 3.8, -3, -2.6), (-3.8, 3.8, 2.6, 3)]
    for index, (x0, x1, y0, y1) in enumerate(walls):
        figure.add_trace(_box(x0, x1, y0, y1, -.1, 2.4, palette[2], opacity=.38,
                              name="Enclosure walls", showlegend=index == 0))
    figure.add_trace(_box(-4.4, 4.4, -3.2, 3.2, 3.4, 3.85, palette[4], opacity=.42, name="Lid · exploded"))
    figure.update_layout(scene=dict(
        xaxis_title="x (normalized)", yaxis_title="y (normalized)", zaxis_title="z (normalized)",
        xaxis_range=[-5, 5], yaxis_range=[-4, 4], zaxis_range=[-.8, 4.8],
        camera=dict(eye=dict(x=1.75, y=1.85, z=1.25)),
    ))
    return figure


_BUILDERS = {
    "chip-geometry": _geometry,
    "tetrahedral-mesh": _mesh,
    "electric-field": _field,
    "packaging-assembly": _packaging,
}


def three_d_example(example: str, appearance: str, *, slides: bool = False) -> go.Figure:
    """Build one synthetic 3D gallery figure for the requested appearance."""
    try:
        builder = _BUILDERS[example]
    except KeyError as exc:
        choices = ", ".join(_BUILDERS)
        raise ValueError(f"Unknown 3D example {example!r}; choose from {choices}.") from exc
    return builder(appearance, slides)
