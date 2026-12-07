// Consume sizing carried by the figure so rendered and live charts behave alike.
export function observeFigure(Plotly, plot) {
  let frame;
  let busy = false;
  let disposed = false;
  let previousWidth = 0;

  function schedule() {
    if (!disposed && !busy && frame === undefined) frame = requestAnimationFrame(resize);
  }

  async function resize() {
    frame = undefined;
    if (!plot.isConnected || !plot.getClientRects().length) {
      previousWidth = 0;
      return;
    }
    // Plotly may set an explicit chart width. Observe its container to allow
    // the same chart to grow or shrink on the next resize.
    const width = Math.floor(plot.parentElement.clientWidth);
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
        const narrow = width < sizing.toolbarBreakpoint;
        const toolbar = plot.querySelector(".modebar");
        const stripHeight = configureToolbar(toolbar, narrow, width);
        const marginTop = sizing.toolbarTop + stripHeight;
        const height = sizing.height + stripHeight + legendOverflow(sizing, width);
        if (plot.layout.height !== height) patch.height = height;
        if (plot.layout.width !== width) patch.width = width;
        if (plot.layout.margin?.t !== marginTop) patch["margin.t"] = marginTop;
      }

      if (Object.keys(patch).length) {
        await Plotly.relayout(plot, patch);
        if (sizing) configureToolbar(plot.querySelector(".modebar"), width < sizing.toolbarBreakpoint, width);
      }
      if (!sizing && widthChanged) {
        await Plotly.Plots.resize(plot);
        // WebGL may need a redraw after a hidden appearance/tab panel opens.
        if (meta?.embla_kind === "bloch") await Plotly.redraw(plot);
      }
    } finally {
      busy = false;
    }
  }

  const observer = new ResizeObserver((entries) => {
    if (entries.some(({ target, contentRect }) => target === plot && !contentRect.width)) {
      previousWidth = 0;
    }
    schedule();
  });
  observer.observe(plot);
  if (plot.parentElement) observer.observe(plot.parentElement);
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

function configureToolbar(toolbar, narrow, width) {
  if (!toolbar) return 0;
  if (!narrow) {
    for (const property of ["display", "flex-wrap", "justify-content", "max-width"]) {
      toolbar.style.removeProperty(property);
    }
    return 0;
  }

  toolbar.style.display = "flex";
  toolbar.style.flexWrap = "wrap";
  toolbar.style.justifyContent = "flex-end";
  toolbar.style.maxWidth = `${width}px`;
  return Math.ceil(toolbar.getBoundingClientRect().height);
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
