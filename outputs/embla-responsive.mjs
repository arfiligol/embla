// Consume sizing carried by the figure so rendered and live charts behave alike.
export function observeFigure(Plotly, plot, container = plot.parentElement) {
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
    const widthChanged = width !== previousWidth;
    previousWidth = width;
    const meta = plot.layout?.meta;
    const responsive = meta?.embla_responsive;
    const sizing = meta?.embla_sizing;
    const patch = {};

    busy = true;
    try {
      if (responsive) {
        const profile = width < responsive.breakpoint ? responsive.narrow : responsive.wide;
        for (const [key, value] of Object.entries(profile)) {
          const [section, field] = key.split(".");
          if (plot.layout[section]?.[field] !== value) patch[key] = value;
        }
      }

      if (sizing) {
        const figureWidth = plot.layout.autosize === false ? plot.layout.width ?? width : width;
        const reserve = sizing.reserveToolbar || width < sizing.toolbarBreakpoint;
        const left = figureWidth > width;
        const toolbar = plot.querySelector(".modebar");
        const stripHeight = configureToolbar(toolbar, reserve, width, left);
        const marginTop = sizing.toolbarTop + stripHeight;
        const height = sizing.height + stripHeight + legendOverflow(sizing, figureWidth);
        if (plot.layout.height !== height) patch.height = height;
        if (plot.layout.width !== figureWidth) patch.width = figureWidth;
        if (plot.layout.margin?.t !== marginTop) patch["margin.t"] = marginTop;
      }

      if (Object.keys(patch).length) {
        await Plotly.relayout(plot, patch);
      }
      if (!sizing && widthChanged) {
        await Plotly.Plots.resize(plot);
        // WebGL may need a redraw after a hidden appearance/tab panel opens.
        if (meta?.embla_kind === "bloch") await Plotly.redraw(plot);
      }
    } finally {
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
    if (frame !== undefined) cancelAnimationFrame(frame);
    plot.removeListener?.("plotly_afterplot", schedule);
    configureToolbar(plot.querySelector(".modebar"), false, 0);
  };
}

/** Carry the observer's current dimensions into the next Plotly.react layout. */
export function preserveFigureSize(plot, layout) {
  const drawn = plot.layout;
  const previous = drawn?.meta?.embla_sizing;
  const incoming = layout.meta?.embla_sizing;
  if (!previous || !incoming) return layout;

  const next = {...layout};
  if (layout.autosize !== false && Number.isFinite(drawn.width)) next.width = drawn.width;
  if (Number.isFinite(drawn.height)) next.height = incoming.height + drawn.height - previous.height;
  if (Number.isFinite(drawn.margin?.t)) {
    next.margin = {...layout.margin, t: incoming.toolbarTop + drawn.margin.t - previous.toolbarTop};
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
