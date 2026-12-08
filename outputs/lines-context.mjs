import {applyLayout, config, plotlyVersion} from "./embla-layout.mjs";

const {default: Plotly} = await import(
  `https://cdn.jsdelivr.net/npm/plotly.js-dist-min@${plotlyVersion}/+esm`
);

const figures = [...document.querySelectorAll("[data-line-series-count]")];
const x = Array.from({length: 101}, (_, index) => index / 10);

function lineSeries(count) {
  return Array.from({length: count}, (_, index) => ({
    x,
    y: x.map(t => 0.76 * Math.sin((0.62 + 0.045 * index) * t + 0.64 * index)
      + 0.26 * Math.cos(2.1 * t + 1.29 * index)),
    name: `Series ${index + 1}`,
    type: "scatter",
    mode: "lines",
    line: {width: 2},
    hovertemplate: "%{y:.2f}<extra>%{fullData.name}</extra>",
  }));
}

let drawing = Promise.resolve();

function redraw() {
  const root = document.documentElement;
  const style = getComputedStyle(root);
  const appearance = root.dataset.askrTheme ?? "light";
  drawing = drawing.catch(error => console.error(error)).then(() => Promise.all(
    figures.filter(figure => figure.getClientRects().length).map(figure => {
      const colors = Number(figure.dataset.lineSeriesCount);
      const data = lineSeries(colors);
      const isSlide = figure.dataset.lineContext === "slides";
      const paperRole = isSlide ? "--askr-slide-surface" : "--askr-chart-paper";
      const paper = style.getPropertyValue(paperRole).trim() || undefined;
      const layout = applyLayout(data, {
        height: isSlide ? 468 : 400,
        xaxis: {title: {text: "Illustrative parameter"}, range: [0, 10]},
        yaxis: {title: {text: "Amplitude"}, range: [-1.12, 1.12]},
        showlegend: false,
        uirevision: "line-context",
      }, {appearance, colors, chrome: {paper}});
      return Plotly.react(figure, data, layout, {...config, displayModeBar: false});
    })
  ));
  return drawing;
}

document.addEventListener("askr:theme-change", redraw);
if (window.Reveal) {
  window.Reveal.on("ready", redraw);
  window.Reveal.on("slidechanged", redraw);
}
await redraw();
