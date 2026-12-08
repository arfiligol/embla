import {config, plotlyVersion} from "./embla-layout.mjs";
import {observeFigure, preserveFigureSize} from "./embla-responsive.mjs";

const {default: Plotly} = await import(
  `https://cdn.jsdelivr.net/npm/plotly.js-dist-min@${plotlyVersion}/+esm`
);
const figures = [...document.querySelectorAll("[data-embla-chart]")].map(host => ({
  host,
  appearances: Object.fromEntries([...host.querySelectorAll("script[data-appearance]")]
    .map(script => [script.dataset.appearance, JSON.parse(script.textContent)])),
}));
let drawing = Promise.resolve();

function redraw() {
  drawing = drawing.catch(error => console.error(error)).then(() => {
    const root = document.documentElement;
    const appearance = root.dataset.askrTheme ?? "light";
    const style = getComputedStyle(root);
    return Promise.all(figures.filter(({host}) => host.getClientRects().length)
      .map(async figure => {
        const {host, appearances} = figure;
        const {data, layout} = structuredClone(appearances[appearance]);
        const context = host.dataset.emblaChart;
        const slides = context === "slides";
        if (context !== "colors") {
          const role = slides ? "--askr-slide-surface" : "--askr-chart-paper";
          const paper = style.getPropertyValue(role).trim();
          if (paper) layout.paper_bgcolor = paper;
        }
        // The Reveal cell wrapper can be wider than the inset figure.
        if (slides) Object.assign(layout, {width: host.clientWidth, autosize: false});
        layout.uirevision = "embla-chart-context";
        await Plotly.react(host, data, preserveFigureSize(host, layout), {
          ...config, displayModeBar: false, staticPlot: new URLSearchParams(location.search).has("print-pdf"),
        });
        figure.stopObserving ??= observeFigure(Plotly, host);
      }));
  });
  return drawing;
}

document.addEventListener("askr:theme-change", redraw);
if (window.Reveal) {
  window.Reveal.on("ready", redraw);
  window.Reveal.on("slidechanged", redraw);
}
await redraw();
