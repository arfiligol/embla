"""Illustrative Plotly geometry, mesh, field, and package inspection figures.

These small, deterministic fixtures are presentation examples only. They are
not SCQ device models, solver results, or CAD imports.
"""

from __future__ import annotations

import itertools
import math
from collections import Counter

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
    # The bridge crosses the signal above it. Each stem continues down to its
    # ground plane, where the wider foot visibly overlaps the metal landing.
    figure.add_trace(_box(-.24, .24, -1.18, 1.18, .66, .82, palette[3], name="Airbridge"))
    for index, (y0, y1) in enumerate(((-1.12, -0.90), (.90, 1.12))):
        figure.add_trace(_box(-.14, .14, y0, y1, -.12, .66, palette[3],
                              name="Bridge stem", showlegend=index == 0))
        figure.add_trace(_box(-.24, .24, y0, y1, -.16, -.08, palette[4],
                              name="Ground landing", showlegend=index == 0))
    figure.add_trace(go.Scatter3d(
        x=[-4.7, 4.7], y=[0, 0], z=[-.08, -.08], mode="markers+text",
        text=["Port 1", "Port 2"], textposition="top center",
        marker=dict(size=6, color=palette[4], symbol="diamond"),
        textfont=dict(size=14, color=CHROME[appearance]["text"]), name="Ports",
        showlegend=False,
        hovertemplate="Illustrative port<extra></extra>",
    ))
    figure.update_layout(scene=dict(xaxis_range=[-7, 7], yaxis_range=[-4, 4], zaxis_range=[-1.5, 1.4]))
    return figure


def _mesh_topology():
    """Build a conforming tetrahedral grid with edge and boundary-face sets."""
    axes = (
        (0, .35, .7, .9, 1.0, 1.1, 1.3, 1.65, 2),
        (0, .2, .4, .6, .8, 1),
        (0, .2, .4, .6, .8, 1),
    )
    nx, ny, nz = (len(axis) for axis in axes)

    def node(i, j, k):
        return (i * ny + j) * nz + k

    vertices = [
        (x, y, z)
        for x in axes[0]
        for y in axes[1]
        for z in axes[2]
    ]
    tetrahedra = []
    for i, j, k in itertools.product(range(nx - 1), range(ny - 1), range(nz - 1)):
        for permutation in itertools.permutations(range(3)):
            coordinates = [i, j, k]
            cell = [node(*coordinates)]
            for axis in permutation:
                coordinates = coordinates.copy()
                coordinates[axis] += 1
                cell.append(node(*coordinates))
            tetrahedra.append(tuple(cell))

    face_counts = Counter()
    edges = set()
    for cell in tetrahedra:
        for face in itertools.combinations(cell, 3):
            face_counts[tuple(sorted(face))] += 1
        edges.update(tuple(sorted(edge)) for edge in itertools.combinations(cell, 2))

    boundary_faces = [face for face, count in face_counts.items() if count == 1]
    return vertices, tetrahedra, boundary_faces, sorted(edges), face_counts


def _mesh(appearance: str, slides: bool) -> go.Figure:
    """Show nodes, unique element edges, and the exterior of a refined tetrahedral grid."""
    palette = _colors(appearance)
    figure = _base(appearance, height=500, slides=slides, title="Refined tetrahedral mesh · schematic")
    vertices, tetrahedra, boundary_faces, edges, _ = _mesh_topology()
    figure.add_trace(go.Mesh3d(
        x=[point[0] for point in vertices],
        y=[point[1] for point in vertices],
        z=[point[2] for point in vertices],
        i=[face[0] for face in boundary_faces],
        j=[face[1] for face in boundary_faces],
        k=[face[2] for face in boundary_faces],
        color=palette[0], opacity=.18, flatshading=True, hoverinfo="skip",
        name="Mesh boundary",
    ))
    ex, ey, ez = [], [], []
    for start, end in edges:
        ex.extend((vertices[start][0], vertices[end][0], None))
        ey.extend((vertices[start][1], vertices[end][1], None))
        ez.extend((vertices[start][2], vertices[end][2], None))
    figure.add_trace(go.Scatter3d(
        x=ex, y=ey, z=ez, mode="lines", line=dict(color=palette[1], width=3),
        hoverinfo="skip", name="Unique element edges",
    ))
    figure.add_trace(go.Scatter3d(
        x=[point[0] for point in vertices],
        y=[point[1] for point in vertices],
        z=[point[2] for point in vertices],
        text=[f"{index:03d}" for index in range(len(vertices))],
        mode="markers", marker=dict(size=3.4, color=palette[3]),
        hovertemplate="Node %{text}<br>(%{x:.2f}, %{y:.2f}, %{z:.2f})<extra></extra>",
        name=f"Nodes · {len(vertices)}",
    ))
    figure.update_layout(
        scene=dict(
            xaxis_title="x (normalized)", yaxis_title="y (normalized)", zaxis_title="z (normalized)",
            xaxis_range=[-.1, 2.1], yaxis_range=[-.1, 1.1], zaxis_range=[-.1, 1.1],
            aspectmode="data",
        ),
        meta={"embla_kind": "three-d", "embla_data": "synthetic illustration",
              "nodes": len(vertices), "tetrahedra": len(tetrahedra),
              "boundary_faces": len(boundary_faces), "unique_edges": len(edges)},
    )
    return figure


def _field(appearance: str, slides: bool) -> go.Figure:
    """Compare a 3D dipole-field isosurface with a depth-swept XY slice."""
    from design import SCALES

    mode = appearance if appearance in ("light", "dark") else "light"
    coordinates = [index * .25 for index in range(-6, 7)]
    depths = [index * .25 for index in range(-4, 5)]
    field = _dipole_field(coordinates)
    peak = max(field.values())
    field = {point: value / peak for point, value in field.items()}

    plane_points = [(x, y) for y in coordinates for x in coordinates]
    plane_i, plane_j, plane_k = _plane_triangles(len(coordinates))
    slice_values = [
        [[field[(x, y, depth)] for x in coordinates] for y in coordinates]
        for depth in depths
    ]
    slice_intensities = [
        [field[(x, y, depth)] for x, y in plane_points]
        for depth in depths
    ]
    initial_slice = len(depths) // 2

    figure = _base(
        mode, height=610, slides=slides,
        title="Dipole field magnitude · normalized illustration",
    )
    volume_points = list(field)
    figure.add_trace(go.Isosurface(
        x=[point[0] for point in volume_points],
        y=[point[1] for point in volume_points],
        z=[point[2] for point in volume_points],
        value=[field[point] for point in volume_points],
        isomin=.15, isomax=.78, surface_count=5,
        opacity=.32, caps=dict(x_show=False, y_show=False, z_show=False),
        coloraxis="coloraxis", name="3D field magnitude",
        hovertemplate="x=%{x:.2f}<br>y=%{y:.2f}<br>z=%{z:.2f}<br>|E|/E₀=%{value:.2f}<extra></extra>",
    ))
    figure.add_trace(go.Mesh3d(
        x=[point[0] for point in plane_points],
        y=[point[1] for point in plane_points],
        z=[depths[initial_slice]] * len(plane_points),
        i=plane_i, j=plane_j, k=plane_k,
        intensity=slice_intensities[initial_slice],
        intensitymode="vertex", coloraxis="coloraxis", opacity=.92,
        name="Selected XY slice",
        hovertemplate="x=%{x:.2f}<br>y=%{y:.2f}<br>z=%{z:.2f}<br>|E|/E₀=%{intensity:.2f}<extra></extra>",
    ))
    figure.add_trace(go.Heatmap(
        x=coordinates, y=coordinates, z=slice_values[initial_slice],
        coloraxis="coloraxis", xaxis="x", yaxis="y", name="XY slice",
        hovertemplate="x=%{x:.2f}<br>y=%{y:.2f}<br>|E|/E₀=%{z:.2f}<extra></extra>",
    ))
    steps = []
    for index, depth in enumerate(depths):
        steps.append(dict(
            label=f"{depth:+.2f}",
            method="restyle",
            args=[{
                "z": [[depth] * len(plane_points), slice_values[index]],
                "intensity": [slice_intensities[index]],
            }, [1, 2]],
        ))

    figure.update_layout(
        height=610 if slides else 650,
        showlegend=False,
        coloraxis=dict(
            colorscale=SCALES["colorful"]["sequential"],
            cmin=0, cmax=1, colorbar=dict(title="|E| / E₀", len=.72, x=.995),
        ),
        scene=dict(
            domain=dict(x=[0, .55], y=[.2, .93]),
            xaxis_title="x", yaxis_title="y", zaxis_title="z",
            xaxis_range=[-1.55, 1.55], yaxis_range=[-1.55, 1.55], zaxis_range=[-1.55, 1.55],
            camera=dict(eye=dict(x=1.65, y=1.75, z=1.45), center=dict(x=0, y=0, z=0)),
            aspectmode="cube",
        ),
        xaxis=dict(
            domain=[.62, .96], anchor="y", title="x",
            range=[-1.55, 1.55], constrain="domain",
        ),
        yaxis=dict(
            domain=[.24, .88], anchor="x", title="y",
            range=[-1.55, 1.55], scaleanchor="x", scaleratio=1,
        ),
        annotations=[
            dict(x=.27, y=.99, xref="paper", yref="paper", text="3D field volume",
                 showarrow=False, font=dict(size=16)),
            dict(x=.79, y=.99, xref="paper", yref="paper", text="XY slice at selected z",
                 showarrow=False, font=dict(size=16)),
            dict(x=.5, y=.145, xref="paper", yref="paper", text="Slice depth z",
                 showarrow=False, font=dict(size=13)),
        ],
        sliders=[dict(
            active=initial_slice, steps=steps, x=.18, y=.075, len=.66,
            xanchor="left", yanchor="middle", pad=dict(t=0, b=0),
            currentvalue=dict(prefix="z = ", suffix="", visible=True, xanchor="center"),
            font=dict(size=11 if slides else 13),
            bgcolor=CHROME[mode]["plot"], bordercolor=CHROME[mode]["axis"],
            activebgcolor=CHROME[mode]["axis"], tickcolor=CHROME[mode]["muted"],
        )],
        margin=dict(t=50 if slides else 60, b=70, l=45, r=45),
        scene_bgcolor=CHROME[mode]["plot"],
        paper_bgcolor=CHROME[mode]["paper"],
        plot_bgcolor=CHROME[mode]["plot"],
        meta={
            "embla_kind": "three-d",
            "embla_data": "synthetic analytical dipole field, normalized to sampled maximum",
            "embla_field_formula": "|E| = sqrt((3xz)^2 + (3yz)^2 + (2z^2 - x^2 - y^2)^2) / (x^2 + y^2 + z^2 + 0.18^2)^(5/2)",
            "embla_volume_shape": [len(coordinates)] * 3,
            "embla_slice_depths": depths,
            "embla_slice_initial_depth": depths[initial_slice],
        },
    )
    for annotation in figure.layout.annotations:
        annotation.font.color = CHROME[mode]["text"]
    if not slides:
        figure.update_layout(meta={
            **figure.layout.meta,
            "embla_responsive": {
                "breakpoint": 600,
                "wide": {
                    "height": 650,
                    "scene.domain.x": [0, .55], "scene.domain.y": [.20, .93],
                    "xaxis.domain": [.62, .96], "yaxis.domain": [.24, .88],
                    "annotations[0].x": .27, "annotations[0].y": .99,
                    "annotations[1].x": .79, "annotations[1].y": .99,
                    "coloraxis.colorbar.len": .72, "coloraxis.colorbar.y": .5,
                    "sliders[0].x": .18, "sliders[0].len": .66,
                },
                "narrow": {
                    "height": 780,
                    "scene.domain.x": [0, 1], "scene.domain.y": [.55, .95],
                    "xaxis.domain": [0, .94], "yaxis.domain": [.18, .46],
                    "annotations[0].x": .5, "annotations[0].y": .99,
                    "annotations[1].x": .5, "annotations[1].y": .51,
                    "coloraxis.colorbar.len": .28, "coloraxis.colorbar.y": .32,
                    "sliders[0].x": .03, "sliders[0].len": .94,
                },
            },
        })
    return figure


def _dipole_field(coordinates):
    """Evaluate a smoothed dipole magnitude on a regular Cartesian grid."""
    softening = .18
    field = {}
    for x in coordinates:
        for y in coordinates:
            for z in coordinates:
                radius_squared = x * x + y * y + z * z + softening * softening
                ex = 3 * x * z
                ey = 3 * y * z
                ez = 2 * z * z - x * x - y * y
                field[(x, y, z)] = math.sqrt(ex * ex + ey * ey + ez * ez) / radius_squared ** 2.5
    return field


def _plane_triangles(side_length):
    """Triangulate a regular XY sample plane for its matching 3D surface."""
    faces = []
    for row in range(side_length - 1):
        for column in range(side_length - 1):
            lower_left = row * side_length + column
            lower_right = lower_left + 1
            upper_left = lower_left + side_length
            upper_right = upper_left + 1
            faces.extend(((lower_left, lower_right, upper_right),
                          (lower_left, upper_right, upper_left)))
    return ([face[0] for face in faces],
            [face[1] for face in faces],
            [face[2] for face in faces])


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
