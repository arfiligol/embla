"""Declared illustrative inputs for comparing presentation, not measurement."""
import math
import plotly.graph_objects as go
from design import apply_layout, CONFIG, SEQUENCES, CHROME, SCALES
from review import display_figure

def dense(appearance="light", focus=2):
    fig=go.Figure()
    context = "#a3a3a3" if appearance == "light" else "#77777b"
    focus_color = SEQUENCES[appearance][5][focus]
    for i in range(6):
        x=list(range(61))
        y=[.03+.025*math.exp(-t/9)+.005*math.sin(t*1.7+i)+.004*math.cos(t*.8+i*2) for t in x]
        highlighted = i == focus
        fig.add_trace(go.Scatter(
            x=x, y=y, mode="lines+markers" if highlighted else "lines",
            name=f"Series {i+1}" + (" · focus" if highlighted else " · context"),
            line={"color": focus_color if highlighted else context,
                  "width": 2.8 if highlighted else 1.1,
                  "dash": "solid" if highlighted else "dot"},
            marker={"color": focus_color, "size": 5} if highlighted else None,
            opacity=1 if highlighted else 0.58,
        ))
    fig.update_layout(height=450)
    fig.update_xaxes(title="Step N")
    fig.update_yaxes(title="Illustrative amplitude")
    return fig

def bars():
    fig=go.Figure()
    for i,values in enumerate([[4,7,5,8],[6,3,7,5],[5,6,4,7]]):
        fig.add_trace(go.Bar(x=["A","B","C","D"],y=values,name=f"Series {i+1}"))
    fig.update_layout(height=380,barmode="group")
    fig.update_yaxes(title="Illustrative value")
    return fig

def heatmap():
    axis=[i/10 for i in range(31)]
    fig=go.Figure(go.Heatmap(x=axis,y=axis,z=[[math.sin(x)*math.cos(y) for x in axis] for y in axis],colorscale=SCALES["shared"]["diverging"],zmid=0,colorbar=dict(title="sin x cos y")))
    fig.update_layout(height=400)
    fig.update_xaxes(title="x")
    fig.update_yaxes(title="y")
    return fig

def table(appearance="light",custom=True):
    chrome=CHROME[appearance]
    options={}
    if custom:
        options=dict(header=dict(fill_color=SEQUENCES[appearance][5][0],font=dict(color="white"),height=32),
                     cells=dict(fill_color=chrome["plot"],font=dict(color=chrome["text"]),height=30))
    fig=go.Figure(go.Table(header=dict(values=["Category","Value","Status"],**options.get("header",{})),
        cells=dict(values=[["A","B","C"],[4,7,5],["Example"]*3],**options.get("cells",{}))))
    fig.update_layout(height=230)
    return fig

def show(kind,appearance="light",custom=True):
    fig=table(appearance,custom) if kind=="table" else ({"dense":lambda:dense(appearance),"bars":bars,"heatmap":heatmap}[kind]())
    if custom:
        apply_layout(fig, appearance, kind={"dense": "cartesian", "bars": "cartesian", "heatmap": "heatmap", "table": "table"}[kind])
    else:
        fig.update_layout(template="plotly")
    display_figure(fig, config=CONFIG)
