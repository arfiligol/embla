/** Browser-native Plotly layout recipe. Data, units and ranges belong to callers.
 * The checked-in token file is also consumed by design.py; no Python execution
 * is needed to load this module over HTTP, including from a Quarto OJS cell.
 */
const response = await fetch(new URL('./embla-tokens.json', import.meta.url));
if (!response.ok) throw new Error(`Cannot load Embla tokens: HTTP ${response.status}`);
export const tokens = await response.json();
export const plotlyVersion = tokens.plotlyVersion;
export const config = structuredClone(tokens.config);

const {font, metrics, spacing} = tokens;

/** Return a new layout, preserving authored geometry and coordinate ranges. */
export function applyLayout(data, layout = {}, {
  appearance = 'light', colors = 5, kind = 'cartesian', chrome: chromeOverrides, sequence,
} = {}) {
  if (!['cartesian', 'complex-plane', 'heatmap'].includes(kind)) {
    throw new RangeError(`Unsupported Embla browser layout kind: ${kind}`);
  }
  const overrides = Object.fromEntries(
    Object.entries(chromeOverrides ?? {}).filter(([, value]) => value != null),
  );
  const chrome = {...tokens.chrome[appearance], ...overrides};
  const colorSequence = sequence ?? tokens.sequences[appearance][colors];
  if (!colorSequence) throw new RangeError(`Unsupported Embla color count: ${colors}`);
  const result = structuredClone(layout);
  result.title = normalizeTitle(result.title);
  merge(result, {
    paper_bgcolor: chrome.paper, plot_bgcolor: chrome.plot,
    font: {family: font, size: metrics.tick, color: chrome.text},
    title: {font: {family: font, size: metrics.title, color: chrome.text}},
    legend: {font: {family: font, size: metrics.legend, color: chrome.text}},
    hoverlabel: {bgcolor: chrome.plot, bordercolor: chrome.axis,
      font: {family: font, size: metrics.tick, color: chrome.text}},
  });
  // Replace an authored template, just as Python apply_layout does.
  result.template = template(appearance, chrome, colorSequence, Object.keys(overrides).length > 0);
  if (kind === 'heatmap') applyHeatmapDefaults(data, result.template, tokens.scales.shared, chrome);
  applySequence(result, sequence);
  for (const axisName of new Set(['xaxis', 'yaxis', ...Object.keys(result).filter(key => /^[xy]axis\d*$/.test(key))])) {
    const axis = result[axisName] ??= {};
    axis.title = normalizeTitle(axis.title);
    merge(axis, {
      title: {font: {family: font, size: metrics.axis, color: chrome.text}, standoff: spacing.standoff},
      tickfont: {size: metrics.tick, color: chrome.muted},
      gridcolor: chrome.grid, linecolor: chrome.axis, tickcolor: chrome.axis,
      zeroline: false, automargin: true,
    });
    if (kind === 'complex-plane') {
      axis.constrain = 'domain';
      if (axisName.startsWith('y')) merge(axis, {scaleanchor: 'x', scaleratio: 1});
    }
  }
  frame(data, result);
  return result;
}

function normalizeTitle(title) {
  return typeof title === 'string' ? {text: title} : title ?? {};
}

function applyHeatmapDefaults(data, template, scales, chrome) {
  const defaults = template.data.heatmap;
  const heatmaps = data.filter(trace => trace.type === 'heatmap');
  if (!heatmaps.length) return;
  // A per-trace template entry keeps explicitly authored trace colors intact.
  template.data.heatmap = heatmaps.map((trace, index) => {
    const entry = structuredClone(defaults[index % defaults.length]);
    if (trace.colorscale == null) {
      entry.colorscale = structuredClone(scales[trace.zmid != null ? 'diverging' : 'sequential']);
      entry.autocolorscale = false;
    }
    merge(entry, {
      colorbar: {
        thickness: 30, xpad: spacing.colorbarXpad,
        tickfont: {size: metrics.tick, color: chrome.muted},
        title: {font: {size: metrics.axis, color: chrome.text}},
      },
    });
    return entry;
  });
}

function applySequence(layout, sequence) {
  const previous = layout.meta?.embla_sequence;
  if (sequence == null && !previous) return;
  const meta = {...layout.meta};
  let authored = layout.colorway;
  if (previous && authored?.length === previous.applied.length &&
      authored.every((color, index) => color === previous.applied[index])) {
    authored = previous.authored;
  }
  if (sequence != null) {
    meta.embla_sequence = {authored: authored ?? null, applied: structuredClone(sequence)};
    layout.colorway = structuredClone(sequence);
  } else {
    delete meta.embla_sequence;
    if (authored == null) delete layout.colorway;
    else layout.colorway = authored;
  }
  layout.meta = meta;
}

function template(appearance, effectiveChrome, sequence, colorOverrides) {
  const result = structuredClone(tokens.nativeTemplates[appearance]);
  const axis = {
    gridcolor: effectiveChrome.grid, automargin: true,
    tickfont: {color: effectiveChrome.muted},
    title: {font: {size: metrics.axis}, standoff: spacing.standoff},
    linecolor: effectiveChrome.axis, zeroline: false,
  };
  if (colorOverrides) merge(axis, {
    tickcolor: effectiveChrome.axis,
    title: {font: {color: effectiveChrome.text}},
  });
  merge(result.layout, {
    paper_bgcolor: effectiveChrome.paper, plot_bgcolor: effectiveChrome.plot,
    title: {font: {family: font, size: metrics.title}},
    legend: {font: {family: font, size: metrics.legend}},
    font: {family: font, size: metrics.tick, color: effectiveChrome.text},
    colorway: sequence, xaxis: axis, yaxis: axis,
  });
  if (colorOverrides) merge(result.layout, {
    title: {font: {color: effectiveChrome.text}},
    legend: {font: {color: effectiveChrome.text}},
    hoverlabel: {bgcolor: effectiveChrome.plot, bordercolor: effectiveChrome.axis,
      font: {family: font, size: metrics.tick, color: effectiveChrome.text}},
  });
  for (const trace of result.data.scatter ?? []) merge(trace, tokens.traceDefaults.scatter);
  for (const trace of result.data.bar ?? []) merge(trace, tokens.traceDefaults.bar);
  return result;
}

function merge(target, source) {
  for (const [key, value] of Object.entries(source)) {
    if (value && typeof value === 'object' && !Array.isArray(value)) {
      const destination = target[key];
      if (!destination || typeof destination !== 'object' || Array.isArray(destination)) target[key] = {};
      merge(target[key], value);
    } else target[key] = structuredClone(value);
  }
  return target;
}

function textPixels(text, size) {
  let width = 0;
  for (const character of text.replace(/<[^>]*>/g, '')) {
    if (/\p{Nd}/u.test(character)) width += .5;
    else if (character === '.') width += .25;
    else if (character === ' ') width += .28;
    else if (character === '/') width += .33;
    else if ('()'.includes(character)) width += .35;
    else width += .53;
  }
  return Math.ceil(width * size);
}

function niceStep(span) {
  const raw = span ? span / 5 : 1;
  const exponent = raw > 0 ? Math.floor(Math.log10(raw)) : 0;
  const fraction = raw / 10 ** exponent;
  const nice = fraction <= 1 ? 1 : fraction <= 2 ? 2 : fraction <= 5 ? 5 : 10;
  return nice * 10 ** exponent;
}

function roundEven(value) {
  const floor = Math.floor(value);
  return value - floor === .5 ? floor + (floor % 2 ? 1 : 0) : Math.round(value);
}

function formatTick(value, step) {
  if (Math.abs(value) < 1e-8) value = 0;
  if (step >= 1 && Math.abs(value - roundEven(value)) < 1e-6) return String(roundEven(value));
  const decimals = step > 0 ? Math.max(0, -Math.floor(Math.log10(step))) : 0;
  return value.toFixed(decimals);
}

function axisSpan(data, layout, axisName) {
  if (layout[axisName].range != null) return layout[axisName].range.map(Number);
  const attribute = axisName.startsWith('x') ? 'x' : 'y';
  const traceAxis = attribute + axisName.slice(5);
  const values = data.filter(trace => (trace[`${attribute}axis`] ?? attribute) === traceAxis)
    .flatMap(trace => Array.from(trace[attribute] ?? []))
    .filter(value => typeof value === 'number');
  return values.length ? values.reduce(([low, high], value) => [Math.min(low, value), Math.max(high, value)], [Infinity, -Infinity]) : null;
}

function tickWidth(data, layout, axisName) {
  const span = axisSpan(data, layout, axisName);
  if (!span) return 0;
  return numericTickWidth(...span);
}

function numericTickWidth(low, high) {
  const step = niceStep(high - low);
  const labels = [];
  for (let value = Math.ceil(low / step - 1e-9) * step;
    value <= high + step * 1e-6 && labels.length < 12; value += step) {
    labels.push(formatTick(value, step));
  }
  return labels.length ? Math.max(...labels.map(label => textPixels(label, metrics.tick))) : 0;
}

function rightMargin(data, layout) {
  const scales = data.filter(trace => trace.type === 'heatmap' && trace.showscale !== false);
  if (!scales.length) return Math.floor(tickWidth(data, layout, 'xaxis') / 2) + spacing.outer;
  return Math.max(...scales.map(trace => {
    const cells = Array.from(trace.z ?? []).flatMap(row =>
      Array.isArray(row) || ArrayBuffer.isView(row) ? Array.from(row) : [row]);
    const values = cells.filter(value => value != null).map(Number).filter(Number.isFinite);
    const span = values.reduce(([low, high], value) => [Math.min(low, value), Math.max(high, value)], [Infinity, -Infinity]);
    return (values.length ? numericTickWidth(...span) : 0) + spacing.colorbarBeforeTicks + spacing.outer;
  }));
}

function legendNames(data, layout) {
  if (layout.showlegend === false) return [];
  return data.filter(trace => trace.type !== 'heatmap' && trace.showlegend !== false && trace.name)
    .map(trace => trace.name);
}

function frame(data, layout) {
  const names = legendNames(data, layout);
  if (names.length) merge(layout.legend, tokens.legend);
  const titleGap = spacing.outer + spacing.titleLeading + spacing.titleDescent;
  if (layout.title.text) merge(layout.title, {
    xref: 'container', x: 0, xanchor: 'left', yref: 'paper', y: 1, yanchor: 'bottom',
    pad: {b: titleGap, l: spacing.outer, t: 0},
  });
  let leftInk = 0;
  leftInk = Math.max(0, ...Object.keys(layout).filter(axisName => /^yaxis\d*$/.test(axisName)).map(axisName => {
    const axis = layout[axisName];
    if (axis.visible === false || axis.side === 'right') return 0;
    let ink = spacing.axisTickGap + (axis.showticklabels !== false ? tickWidth(data, layout, axisName) : 0);
    if (axis.title.text) ink += spacing.standoff + metrics.axis + spacing.axisTitleHeightExtra;
    return ink;
  }));
  let bottomInk = 0;
  if (layout.xaxis.visible !== false) {
    bottomInk = spacing.axisTickGap + metrics.tick + spacing.xTickHeightExtra;
    if (layout.xaxis.title.text) bottomInk += spacing.xTitleGap + metrics.axis + spacing.axisTitleHeightExtra;
  }
  merge(layout, {
    margin: {
      l: leftInk + spacing.outer,
      r: rightMargin(data, layout),
      t: layout.title.text ? spacing.outer + metrics.title + titleGap : spacing.outer,
      b: bottomInk + spacing.outer + (names.length
        ? metrics.legend + spacing.legendRowGap + spacing.legendGap : 0), autoexpand: true,
    }, title: {automargin: false},
  });
  layout.meta ??= {};
  layout.meta.embla_sizing = {
    height: layout.height || spacing.defaultHeight,
    itemWidths: names.map(name => spacing.legendSymbolWidth + textPixels(name, metrics.legend)),
    rowHeight: metrics.legend + spacing.legendRowGap,
    legendGap: spacing.legendGap,
    marginBottom: layout.margin.b,
    sideMargins: layout.margin.l + layout.margin.r,
    toolbarBreakpoint: spacing.toolbarBreakpoint, toolbarTop: layout.margin.t,
  };
}
