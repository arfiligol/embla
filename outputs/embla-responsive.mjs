const legendAdjustments = new WeakMap();
const autoMarginWithoutBottom = "left+right+top";

// Consume sizing carried by the figure so rendered and live charts behave alike.
export function observeFigure(Plotly, plot, container = plot.parentElement) {
  const heightElement = pixelHeightElement(plot);
  let fixedWidth;
  let frame;
  let busy = false;
  let pending = false;
  let disposed = false;
  let previousWidth = 0;

  function schedule() {
    if (disposed) return;
    if (busy) {
      pending = true;
    } else if (frame === undefined) {
      frame = requestAnimationFrame(resize);
    }
  }

  async function resize() {
    frame = undefined;
    if (!plot.isConnected || !plot.getClientRects().length) {
      previousWidth = 0;
      return;
    }
    // Plotly may set an explicit chart width. Observe its container to allow
    // the same chart to grow or shrink on the next resize.
    const width = Math.floor(container.clientWidth);
    if (!width) return;
    const staticPlot = plot._context?.staticPlot;
    const fitStaticWidth = staticPlot && hasMeasuredLegend(plot) && plot.layout.autosize !== false;
    const widthChanged = width !== previousWidth;
    previousWidth = width;
    const meta = plot.layout?.meta;
    const responsive = meta?.embla_responsive;
    const sizing = meta?.embla_sizing;
    const patch = {};

    busy = true;
    try {
      const profile = responsive && (width < responsive.breakpoint ? responsive.narrow : responsive.wide);
      if (profile) {
        for (const [key, value] of Object.entries(profile)) {
          if (key === "height" && sizing) continue;
          if (key === "margin.b" && profile["legend.orientation"] === "h" &&
              plot.layout.legend?.orientation === "h" && plot.layout.legend?.yref === "container") {
            continue;
          }
          const path = key.replace(/\[(\d+)\]/g, ".$1").split(".");
          const existing = path.reduce((item, part) => item?.[part], plot.layout);
          if (!sameLayoutValue(existing, value)) patch[key] = value;
        }
      }

      if (sizing && !staticPlot) {
        // Plotly can clear autosize after a height-only relayout.
        if (plot.layout.autosize === false && Number.isFinite(plot.layout.width)) {
          fixedWidth = plot.layout.width;
        } else if (plot.layout.autosize === true) {
          fixedWidth = undefined;
        }
        const figureWidth = fixedWidth ?? width;
        const left = figureWidth > width;
        const toolbar = plot.querySelector(".modebar");
        configureToolbar(toolbar, false, width, left);
        const previousToolbarRow = Math.max(0,
          (plot.layout.margin?.t ?? sizing.toolbarTop) - sizing.toolbarTop) *
          figureScale(plot);
        const reserve = sizing.reserveToolbar || width < sizing.toolbarBreakpoint ||
          toolbarOverlapsContent(plot, toolbar, previousToolbarRow);
        const stripHeight = configureToolbar(toolbar, reserve, width, left);
        const marginTop = sizing.toolbarTop + stripHeight;
        const baseHeight = profile?.height ?? sizing.height;
        const orientation = profile?.["legend.orientation"] ?? plot.layout.legend?.orientation;
        const overflow = orientation === "h" ? legendOverflow(sizing, figureWidth) : 0;
        const height = baseHeight + stripHeight + overflow +
          tableHeaderOverflow(plot);
        if (plot.layout.height !== height) patch.height = height;
        if (plot.layout.width !== figureWidth) patch.width = figureWidth;
        if (plot.layout.margin?.t !== marginTop) patch["margin.t"] = marginTop;
      }

      const resizeStatic = fitStaticWidth && plot._fullLayout?.width !== width;
      if (resizeStatic) {
        patch.width = width;
        const adjustment = legendAdjustments.get(plot);
        if (adjustment && plot.layout.margin?.b === adjustment.bottom) {
          patch["margin.b"] = sizing.marginBottom;
          for (const axis of adjustment.axes) {
            if (plot.layout[axis]?.automargin === autoMarginWithoutBottom) {
              patch[`${axis}.automargin`] = true;
            }
          }
        }
      }
      const legendPatch = resizeStatic ? undefined : bottomLegendPatch(plot);
      Object.assign(patch, legendPatch?.layout);
      if (Object.keys(patch).length) {
        await Plotly.relayout(plot, patch);
        if (resizeStatic) pending = true;
        if (legendPatch) {
          rememberLegendAdjustment(plot, legendPatch);
          if (staticPlot || legendPatch.axes.length) pending = true;
        }
      }
      if (heightElement && sizing && heightElement.style.height !== `${plot.layout.height}px`) {
        heightElement.style.height = `${plot.layout.height}px`;
      }
      if (!sizing && widthChanged) {
        await Plotly.Plots.resize(plot);
        // WebGL may need a redraw after a hidden appearance/tab panel opens.
        if (meta?.embla_kind === "bloch") await Plotly.redraw(plot);
      }
    } finally {
      // Leave native controls usable if Plotly cannot apply the layout.
      plot.classList?.add("embla-toolbar-ready");
      busy = false;
      // Relayout can redraw the toolbar while a newer container size arrives.
      if (pending) {
        pending = false;
        schedule();
      }
    }
  }

  const observer = new ResizeObserver((entries) => {
    if (entries.some(({ target, contentRect }) => target === plot && !contentRect.width)) {
      previousWidth = 0;
    }
    schedule();
  });
  observer.observe(plot);
  if (container) observer.observe(container);
  plot.on("plotly_afterplot", schedule);
  schedule();

  return () => {
    disposed = true;
    observer.disconnect();
    legendAdjustments.delete(plot);
    if (frame !== undefined) cancelAnimationFrame(frame);
    plot.removeListener?.("plotly_afterplot", schedule);
    configureToolbar(plot.querySelector(".modebar"), false, 0);
  };
}

function sameLayoutValue(left, right) {
  if (Array.isArray(left) && Array.isArray(right)) {
    return left.length === right.length && left.every((value, index) => value === right[index]);
  }
  return left === right;
}

function toolbarOverlapsContent(plot, toolbar, previousToolbarRow) {
  if (!toolbar?.getClientRects?.().length) return false;
  const toolbarBounds = toolbar.getBoundingClientRect();
  if (!toolbarBounds.width || !toolbarBounds.height) return false;
  const content = plot.querySelectorAll?.(
    ".nsewdrag, .gl-canvas, canvas, .scene, .gtitle, .legend, .colorbar",
  ) ?? [];
  return [...content].some((element) => {
    if (!element.getClientRects().length) return false;
    const bounds = element.getBoundingClientRect();
    const top = bounds.top - previousToolbarRow;
    return toolbarBounds.left < bounds.right && toolbarBounds.right > bounds.left &&
      toolbarBounds.top < top + bounds.height && toolbarBounds.bottom > top;
  });
}

function figureScale(plot) {
  if (!Number.isFinite(plot.offsetHeight) || plot.offsetHeight <= 0) return 1;
  const renderedHeight = plot.getBoundingClientRect().height;
  return renderedHeight > 0 ? renderedHeight / plot.offsetHeight : 1;
}

function pixelHeightElement(plot) {
  if (!Number.isFinite(plot.layout?.height)) return;
  const height = `${plot.layout.height}px`;
  if (plot.style?.height === height) return plot;
  // Plotly.py wraps the 100%-high graph in an inline base height.
  const wrapper = plot.parentElement;
  if (plot.style?.height === "100%" && wrapper?.style?.height === height) {
    return wrapper;
  }
}

function tableHeaderOverflow(plot) {
  const table = plot.data?.find(trace => trace.type === "table");
  if (!table) return 0;
  // Plotly can make a wrapped header taller than the height authored on the trace.
  const header = plot.querySelector(".table-control-view .column-block[id='header'] .cell-rect");
  const actual = header?.getBBox().height ?? 0;
  return Math.max(0, Math.ceil(actual - (table.header?.height ?? 28)));
}

/** Carry the observer's current dimensions into the next Plotly.react layout. */
export function preserveFigureSize(plot, layout) {
  const drawn = plot.layout;
  const previous = drawn?.meta?.embla_sizing;
  const incoming = layout.meta?.embla_sizing;
  if (!previous || !incoming) return layout;
  const next = {...layout};
  if (layout.autosize !== false && Number.isFinite(drawn.width)) next.width = drawn.width;
  if (Number.isFinite(drawn.height)) {
    const toolbarHeight = Number.isFinite(drawn.margin?.t)
      ? Math.max(0, drawn.margin.t - previous.toolbarTop) : 0;
    const width = next.width ?? plot.clientWidth ?? 0;
    const hasBottomLegend = layout.legend?.orientation === "h" &&
      layout.legend?.yref === "container" && incoming.itemWidths?.length;
    if (hasBottomLegend) {
      const overflow = horizontalLegendOverflow(layout, incoming, width);
      next.height = incoming.height + toolbarHeight + overflow;
    } else {
      // Keep prior observer-added geometry for legacy, 3D, diagram and table figures.
      next.height = incoming.height + drawn.height - previous.height;
    }
    const adjustment = legendAdjustments.get(plot);
    if (adjustment && hasBottomLegend && drawn.legend?.orientation === "h" &&
        drawn.legend?.yref === "container" && previous.itemWidths?.length &&
        drawn.margin?.b === adjustment.bottom && Number.isFinite(layout.margin?.b) &&
        layout.margin.b === incoming.marginBottom && incoming.marginBottom === previous.marginBottom) {
      // A changed base margin needs to be measured again.
      next.margin = {...layout.margin, b: adjustment.bottom};
      for (const axis of adjustment.axes) {
        const current = drawn[axis];
        const proposed = layout[axis];
        if (current?.automargin === autoMarginWithoutBottom && proposed?.automargin === true &&
            current.title?.text === proposed.title?.text && current.side === proposed.side &&
            current.ticklabelposition === proposed.ticklabelposition) {
          next[axis] = {...proposed, automargin: autoMarginWithoutBottom};
        }
      }
    }
  }
  if (Number.isFinite(drawn.margin?.t)) {
    next.margin = {...(next.margin ?? layout.margin),
      t: incoming.toolbarTop + drawn.margin.t - previous.toolbarTop};
  }
  return next;
}

function configureToolbar(toolbar, reserve, width, left = false) {
  if (!toolbar) return 0;
  if (!reserve) {
    for (const property of ["display", "flex-wrap", "justify-content", "max-width", "left", "right"]) {
      toolbar.style.removeProperty(property);
    }
    return 0;
  }

  toolbar.style.display = "flex";
  toolbar.style.flexWrap = "wrap";
  toolbar.style.justifyContent = left ? "flex-start" : "flex-end";
  toolbar.style.maxWidth = `${width}px`;
  toolbar.style.left = left ? "2px" : "";
  toolbar.style.right = left ? "auto" : "";
  // Plotly margins use layout pixels even inside a CSS-scaled slide.
  return toolbar.offsetHeight;
}

function legendOverflow(sizing, width) {
  if (!Array.isArray(sizing.itemWidths) || !sizing.itemWidths.length) return 0;
  const available = width - sizing.sideMargins;
  let rows = 0;
  let occupied = 0;
  for (const item of sizing.itemWidths) {
    if (!occupied || occupied + item > available) {
      rows += 1;
      occupied = 0;
    }
    occupied += item;
  }
  return Math.max(0, rows - 1) * sizing.rowHeight;
}

function horizontalLegendOverflow(layout, sizing, width) {
  return layout.legend?.orientation === "h" ? legendOverflow(sizing, width) : 0;
}

export function hasMeasuredLegend(plot) {
  const {legend, meta} = plot.layout ?? {};
  const sizing = meta?.embla_sizing;
  return legend?.orientation === "h" && legend.yref === "container" &&
    !!sizing?.itemWidths?.length && Number.isFinite(sizing.legendGap);
}

function bottomLegendPatch(plot) {
  if (!hasMeasuredLegend(plot)) return;
  const sizing = plot.layout.meta.embla_sizing;
  const authored = plot.layout.margin?.b ?? 0;
  const prior = legendAdjustments.get(plot);
  // Only refine the recipe's margin or a correction generated by this module.
  if (authored !== sizing.marginBottom && authored !== prior?.bottom) return;
  const {correction, axes: axisNames} = legendGapCorrection(plot, sizing);
  if (!correction) return;

  const layout = {};
  const axes = [];
  const effective = plot._fullLayout?._size?.b ?? authored;
  const bottom = Math.max(0, effective + correction);
  if (correction < 0 && (effective > authored + 1 || prior?.axes.size)) {
    // Other subplot axes can also reserve bottom space for their labels.
    for (const axis of axisNames) {
      if (plot.layout[axis]?.automargin !== true) continue;
      layout[`${axis}.automargin`] = autoMarginWithoutBottom;
      axes.push(axis);
    }
  }
  if (Math.abs(bottom - authored) >= 1) layout["margin.b"] = bottom;
  if (axes.length || "margin.b" in layout) return {layout, axes};
}

function rememberLegendAdjustment(plot, patch) {
  const previous = legendAdjustments.get(plot)?.axes ?? [];
  legendAdjustments.set(plot, {bottom: plot.layout.margin.b,
    axes: new Set([...previous, ...patch.axes])});
}

export async function toPrintSvg(Plotly, plot, width, height) {
  const options = {format: "svg", width, height};
  if (!hasMeasuredLegend(plot)) return Plotly.toImage(plot, options);
  await document.fonts?.ready;

  // Export at its own width so a narrow page's wrapped legend cannot affect the file.
  const output = document.createElement("div");
  output.dataset.emblaManaged = "";
  output.style.cssText = "position:fixed;left:-200vw;top:0;pointer-events:none";
  output.setAttribute("aria-hidden", "true");
  document.body.append(output);
  try {
    const layout = structuredClone(plot.layout);
    Object.assign(layout, {width, height, autosize: false});
    // A detached SVG cannot load the site's web font. Measure the font it will use.
    const svgFont = "Arial, sans-serif";
    layout.font = {...layout.font, family: svgFont};
    if (layout.title?.font) layout.title.font.family = svgFont;
    if (layout.legend?.font) layout.legend.font.family = svgFont;
    for (const [name, axis] of Object.entries(layout)) {
      if (!/^[xy]axis\d*$/.test(name)) continue;
      if (axis.tickfont) axis.tickfont.family = svgFont;
      if (axis.title?.font) axis.title.font.family = svgFont;
    }
    const adjustment = legendAdjustments.get(plot);
    if (adjustment && layout.margin.b === adjustment.bottom) {
      layout.margin.b = layout.meta.embla_sizing.marginBottom;
      for (const name of adjustment.axes) {
        if (layout[name]?.automargin === autoMarginWithoutBottom) layout[name].automargin = true;
      }
    }
    const data = structuredClone(plot.data);
    await Plotly.newPlot(output, data, layout, {staticPlot: true, displayModeBar: false});
    // Native automargin can change after the shared correction removes its bottom reservation.
    for (let pass = 0; pass < 3; pass++) {
      const patch = bottomLegendPatch(output);
      if (!patch) break;
      await Plotly.relayout(output, patch.layout);
      rememberLegendAdjustment(output, patch);
    }
    return await Plotly.toImage(output, options);
  } finally {
    legendAdjustments.delete(output);
    Plotly.purge(output);
    output.remove();
  }
}

function legendGapCorrection(plot, sizing) {
  const legend = plot.querySelector?.(".legend");
  if (!legend?.getClientRects?.().length) return {correction: 0};
  const legendTexts = [...(legend.querySelectorAll?.(".legendtext") ?? [])]
    .filter(element => element.getClientRects().length);
  if (!legendTexts.length) return {correction: 0};
  const legendTop = Math.min(...legendTexts.map(element => element.getBoundingClientRect().top));
  const axisInk = [...(plot.querySelectorAll?.(
    ".xtitle, .xtick, .infolayer > g[class^='g-x'][class$='title'] > text, " +
    ".xaxislayer-above > g[class$='tick'], .xaxislayer-below > g[class$='tick']",
  ) ?? [])].filter(element => element.getClientRects().length);
  if (!axisInk.length) return {correction: 0};
  const axes = new Set();
  let axisBottom = -Infinity;
  for (const element of axisInk) {
    axisBottom = Math.max(axisBottom, element.getBoundingClientRect().bottom);
    const className = element.getAttribute?.("class") ?? "";
    const axisNumber = className.match(/^x(\d*)(?:title|tick)$/)?.[1] ?? "";
    axes.add(`xaxis${axisNumber}`);
  }
  const plotAreas = plot.querySelectorAll?.(".bglayer rect.bg") ?? [];
  for (const area of plotAreas) {
    if (area.getClientRects().length) {
      axisBottom = Math.max(axisBottom, area.getBoundingClientRect().bottom);
    }
  }
  const scale = figureScale(plot);
  const gap = (legendTop - axisBottom) / scale;
  const correction = sizing.legendGap - gap;
  return {correction: Math.abs(correction) >= 1.5 ? Math.round(correction * 10) / 10 : 0,
    axes};
}
