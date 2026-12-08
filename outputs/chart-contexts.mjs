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
// Keep Plotly's SVG column-* classes out of Quarto's layout scan at startup.
if (figures.some(({appearances}) => appearances.light.data.some(trace => trace.type === "table"))
    && document.readyState !== "complete") {
  await new Promise(resolve => window.addEventListener("load", resolve, {once: true}));
}
const hasSlideTable = figures.some(({host, appearances}) =>
  host.dataset.emblaChart === "slides" && appearances.light.data[0].type === "table");
const tablePalettes = hasSlideTable
  ? await fetch(new URL("./table-slide-palettes.json", import.meta.url), {cache: "no-cache"})
    .then(response => response.json())
  : {};
let drawing = Promise.resolve();

function passRateFill(rate, [low, high]) {
  const fraction = Math.min(1, Math.max(0, rate / 100));
  const channels = [1, 3, 5].map(start => {
    const from = Number.parseInt(low.slice(start, start + 2), 16);
    const to = Number.parseInt(high.slice(start, start + 2), 16);
    return Math.round(from + (to - from) * fraction).toString(16).padStart(2, "0");
  });
  return `#${channels.join("")}`;
}

function themeTable(trace, palette, example) {
  const rows = trace.cells.values[0].length;
  const bands = Array.from({length: rows}, (_, row) => row % 2 ? palette.stripe : palette.row);
  const last = trace.cells.values.length - 1;
  trace.header.fill.color = palette.header;
  trace.header.line.color = palette.rule;
  trace.header.font.color = palette.text;
  trace.cells.line.color = palette.rule;
  trace.cells.font.color = palette.text;
  trace.cells.fill.color = trace.cells.values.map((_, column) => {
    if (column !== last) return bands;
    if (example === "coherence-table") return Array(rows).fill(palette.focus);
    if (example === "yield-table" && palette.rate && trace.meta?.passRates) {
      return trace.meta.passRates.map(rate => passRateFill(rate, palette.rate));
    }
    return trace.cells.fill.color[column];
  });
}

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
        if (host.dataset.example === "electric-field") {
          const active = host.layout?.sliders?.[0]?.active;
          const slider = layout.sliders[0];
          if (Number.isInteger(active) && slider.steps[active]) {
            const [updates, indices] = slider.steps[active].args;
            for (const [key, values] of Object.entries(updates)) {
              indices.forEach((traceIndex, index) => {
                if (index < values.length) data[traceIndex][key] = values[index];
              });
            }
            slider.active = active;
          }
        }
        if (context !== "colors") {
          const role = slides ? "--askr-slide-surface" : "--askr-chart-paper";
          const paper = style.getPropertyValue(role).trim();
          if (paper) layout.paper_bgcolor = paper;
        }
        const tableTheme = tablePalettes[root.dataset.askrPalette ?? "spring-glass"]?.[appearance];
        if (slides && tableTheme && data[0].type === "table") {
          themeTable(data[0], tableTheme, host.dataset.example);
        }
        // The Reveal cell wrapper can be wider than the inset figure.
        if (slides) Object.assign(layout, {width: host.clientWidth, autosize: false});
        layout.uirevision = "embla-chart-context";
        const hasScene = Boolean(layout.scene);
        await Plotly.react(host, data, preserveFigureSize(host, layout), {
          ...config, displayModeBar: hasScene ? "hover" : false,
          scrollZoom: hasScene ? "gl3d" : config.scrollZoom,
          staticPlot: new URLSearchParams(location.search).has("print-pdf"),
        });
        figure.stopObserving ??= observeFigure(Plotly, host);
      }));
  });
  return drawing;
}

document.addEventListener("askr:theme-change", redraw);
document.addEventListener("shown.bs.tab", redraw);
if (window.Reveal) {
  window.Reveal.on("ready", redraw);
  window.Reveal.on("slidechanged", redraw);
}
await redraw();
