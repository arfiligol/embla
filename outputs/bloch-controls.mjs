const mounted = new WeakMap();

const animationOptions = {
  frame: {duration: 75, redraw: true},
  transition: {duration: 0},
  fromcurrent: true,
};

/**
 * Attach native Plotly Bloch controls to an already rendered managed graph.
 * Layout controls use execute=false so the caller can preserve their events
 * across Plotly.react when the site's light/dark appearance changes.
 */
export async function mountBlochControls(Plotly, host, frames) {
  const previous = mounted.get(host);
  if (previous) await previous();

  let disposed = false;
  let pauseRequested = false;

  const reportFailure = error => {
    if (!disposed && !pauseRequested) console.error(error);
  };
  const play = () => {
    pauseRequested = false;
    Plotly.animate(host, null, animationOptions).catch(reportFailure);
  };
  const pause = () => {
    pauseRequested = true;
    Plotly.animate(host, [null], {
      mode: "immediate",
      frame: {duration: 0, redraw: false},
    }).catch(() => {});
  };
  const seek = event => {
    if (!event?.interaction) return;
    const name = event?.step?.args?.[0]?.[0];
    if (name === undefined) return;
    pauseRequested = true;
    Plotly.animate(host, [String(name)], {
      mode: "immediate",
      frame: {duration: 0, redraw: true},
      transition: {duration: 0},
    }).catch(() => {});
  };
  const click = event => {
    const label = event?.button?.label;
    if (label === "▶ Play") play();
    if (label === "Ⅱ Pause") pause();
  };

  await Plotly.addFrames(host, frames);
  host.on("plotly_buttonclicked", click);
  host.on("plotly_sliderchange", seek);

  const dispose = async () => {
    if (disposed) return;
    disposed = true;
    host.removeListener("plotly_buttonclicked", click);
    host.removeListener("plotly_sliderchange", seek);
    if (host.isConnected) {
      await Plotly.animate(host, [null], {mode: "immediate", frame: {duration: 0, redraw: false}})
        .catch(() => {});
    }
    if (mounted.get(host) === dispose) mounted.delete(host);
  };
  mounted.set(host, dispose);
  return dispose;
}
