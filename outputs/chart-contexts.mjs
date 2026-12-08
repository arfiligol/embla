import {config, plotlyVersion} from "./embla-layout.mjs";
import {observeFigure, preserveFigureSize} from "./embla-responsive.mjs";

const {default: Plotly} = await import(
  `https://cdn.jsdelivr.net/npm/plotly.js-dist-min@${plotlyVersion}/+esm`
);
const figures = [...document.querySelectorAll("[data-embla-chart]")].map(host => ({
  host,
  lazy: host.hasAttribute("data-embla-3d"),
  ready: false,
}));
const figureByHost = new Map(figures.map(figure => [figure.host, figure]));
// Keep Plotly's SVG column-* classes out of Quarto's layout scan at startup.
if (figures.some(({host}) => host.hasAttribute("data-embla-table"))
    && document.readyState !== "complete") {
  await new Promise(resolve => window.addEventListener("load", resolve, {once: true}));
}
const hasSlideTable = figures.some(({host}) =>
  host.dataset.emblaChart === "slides" && host.hasAttribute("data-embla-table"));
const tablePalettes = hasSlideTable
  ? await fetch(new URL("./table-slide-palettes.json", import.meta.url), {cache: "no-cache"})
    .then(response => response.json())
  : {};
let drawing = Promise.resolve();
let redrawQueued = false;
const print = new URLSearchParams(location.search).has("print-pdf");

if ("IntersectionObserver" in window && !print) {
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      figureByHost.get(entry.target).nearby = entry.isIntersecting;
    }
    redraw();
  }, {rootMargin: "180px 0px"});
  const retainObserver = new IntersectionObserver(entries => {
    for (const entry of entries) {
      figureByHost.get(entry.target).retain = entry.isIntersecting;
    }
    redraw();
  }, {rootMargin: "1100px 0px"});
  for (const figure of figures.filter(figure => figure.lazy)) {
    observer.observe(figure.host);
    retainObserver.observe(figure.host);
  }
} else {
  for (const figure of figures) figure.nearby = figure.retain = true;
}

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
    if (column !== last || example === "coherence-table") return bands;
    if (example === "yield-table" && palette.rate && trace.meta?.passRates) {
      return trace.meta.passRates.map(rate => passRateFill(rate, palette.rate));
    }
    return trace.cells.fill.color[column];
  });
}

async function releaseFigure(figure) {
  const {host} = figure;
  figure.camera = host.layout?.scene?.camera;
  await figure.stopAnimation?.();
  await figure.stopField?.();
  figure.stopObserving?.();
  Plotly.purge(host);
  figure.stopAnimation = undefined;
  figure.stopObserving = undefined;
  figure.stopField = undefined;
  figure.ready = false;
}

async function drawFigure(figure, appearance, style, palette) {
  const {host} = figure;
  const context = host.dataset.emblaChart;
  const slides = context === "slides";
  const key = `${appearance}|${palette}`;
  const visible = Boolean(host.getClientRects().length);
  if (!visible || (figure.lazy && !figure.nearby)) {
    if (figure.lazy && figure.ready && (!visible || figure.retain === false)) {
      await releaseFigure(figure);
    }
    return;
  }
  if (figure.ready && figure.key === key) return;
  const script = host.querySelector(`script[data-appearance="${appearance}"]`);
  const {data: appearanceData, layout} = JSON.parse(script.textContent);
  const data = appearanceData ?? JSON.parse(host.querySelector('script[data-appearance="light"]').textContent).data;
  if (context !== "colors") {
    const role = slides ? "--askr-slide-surface" : "--askr-chart-paper";
    const paper = style.getPropertyValue(role).trim();
    if (paper) layout.paper_bgcolor = paper;
  }
  const tableTheme = tablePalettes[palette]?.[appearance];
  if (slides && tableTheme && data[0].type === "table") {
    themeTable(data[0], tableTheme, host.dataset.example);
  }
  // The Reveal cell wrapper can be wider than the inset figure.
  if (slides) Object.assign(layout, {width: host.clientWidth, autosize: false});
  layout.uirevision = "embla-chart-context";
  const hasScene = Boolean(layout.scene);
  if (hasScene && figure.camera) layout.scene.camera = figure.camera;
  const frames = host.querySelector("script[data-animation-frames]");
  if (frames) {
    for (const menu of layout.updatemenus) {
      for (const button of menu.buttons) button.execute = false;
    }
    for (const slider of layout.sliders) {
      for (const step of slider.steps) step.execute = false;
    }
    await figure.stopAnimation?.();
  }
  await Plotly.react(host, data, preserveFigureSize(host, layout), {
    ...config, displayModeBar: hasScene ? "hover" : false,
    scrollZoom: hasScene ? "gl3d" : config.scrollZoom, staticPlot: print,
  });
  figure.stopObserving ??= observeFigure(Plotly, host);
  if (frames && !print) {
    const {mountBlochControls} = await import("./bloch-controls.mjs");
    figure.frames ??= JSON.parse(frames.textContent);
    figure.stopAnimation = await mountBlochControls(Plotly, host, figure.frames);
  }
  if (host.dataset.example === "electric-field" && !print) {
    const {mountFieldControls} = await import("./field-slice.mjs");
    figure.stopField = await mountFieldControls(Plotly, host);
  }
  figure.ready = true;
  figure.key = key;
}

function redraw() {
  if (redrawQueued) return drawing;
  redrawQueued = true;
  drawing = drawing.catch(error => console.error(error)).then(async () => {
    redrawQueued = false;
    const root = document.documentElement;
    const appearance = root.dataset.askrTheme ?? "light";
    const style = getComputedStyle(root);
    const palette = root.dataset.askrPalette ?? "spring-glass";
    await Promise.all(figures.map(figure => drawFigure(figure, appearance, style, palette)));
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
