const mounted = new WeakMap();
const fieldTraceIndices = {plane: 1, heatmap: 2};

export function mountFieldControls(Plotly, host) {
  const model = host.layout?.meta?.embla_field_model;
  if (!model || host._context?.staticPlot) return undefined;

  let controls = mounted.get(host);
  if (!controls) {
    controls = createControls(model, Plotly, host);
    mounted.set(host, controls);
  }
  if (!controls.panel.isConnected) host.parentElement.insertBefore(controls.panel, host);
  controls.attach();
  controls.syncCompact();
  renderNormal(controls);
  updateOffsetLimit(controls, model);
  if (!isInitialSlice(controls.state, model)) scheduleSlice(Plotly, host, controls);
  return controls.cleanup;
}

function createControls(model, Plotly, host) {
  const state = {
    normal: model.normal.map(Number),
    offset: Number(model.offset),
    frame: 0,
    inFlight: null,
    dirty: false,
  };
  const panel = document.createElement("form");
  panel.setAttribute("aria-label", "Electric field slice controls");
  Object.assign(panel.style, {
    display: "grid",
    gridTemplateColumns: "repeat(3, minmax(58px, .7fr)) auto minmax(150px, 2fr)",
    gap: "6px 8px",
    alignItems: "end",
    margin: "0 0 6px",
    padding: "6px 8px",
    color: "var(--askr-chart-text)",
    background: "var(--askr-chart-plot)",
    border: "1px solid var(--askr-chart-axis)",
    borderRadius: "10px",
    font: "inherit",
  });

  const normalGroup = document.createElement("fieldset");
  Object.assign(normalGroup.style, {
    display: "contents",
    gridTemplateColumns: "repeat(3, minmax(70px, 1fr))",
    gap: "8px",
    minWidth: "0",
    margin: "0",
    padding: "0",
    border: "0",
  });
  const legend = document.createElement("legend");
  legend.textContent = "Plane normal";
  legend.style.fontWeight = "600";
  Object.assign(legend.style, {position: "absolute", width: "1px", height: "1px", overflow: "hidden", clipPath: "inset(50%)"});
  normalGroup.append(legend);

  const axisNames = ["x", "y", "z"];
  const normalInputs = axisNames.map((axis, index) => {
    const label = document.createElement("label");
    label.textContent = "n" + axis;
    label.htmlFor = "embla-field-normal-" + axis + "-" + crypto.randomUUID();
    Object.assign(label.style, {display: "grid", gap: "3px", fontSize: ".88em"});
    const input = document.createElement("input");
    input.type = "number";
    input.step = "any";
    input.value = String(state.normal[index]);
    input.inputMode = "decimal";
    input.autocomplete = "off";
    input.id = label.htmlFor;
    input.setAttribute("aria-label", "Normal component " + axis);
    styleInput(input);
    label.append(input);
    normalGroup.append(label);
    return input;
  });

  const applyButton = document.createElement("button");
  applyButton.type = "submit";
  applyButton.textContent = "Apply normal";
  Object.assign(applyButton.style, {
    minHeight: "38px",
    padding: "6px 12px",
    border: "1px solid var(--askr-chart-axis)",
    borderRadius: "7px",
    color: "var(--askr-chart-text)",
    background: "var(--askr-chart-paper)",
    font: "inherit",
    cursor: "pointer",
  });

  const offsetLabel = document.createElement("label");
  Object.assign(offsetLabel.style, {display: "grid", gap: "3px", minWidth: "0"});
  const offsetTitle = document.createElement("span");
  offsetTitle.textContent = "Plane distance R";
  offsetTitle.style.fontWeight = "600";
  const offset = document.createElement("input");
  offset.type = "range";
  offset.step = ".01";
  offset.value = String(state.offset);
  offset.setAttribute("aria-label", "Plane distance R from the origin");
  Object.assign(offset.style, {width: "100%", margin: "0"});
  const offsetOutput = document.createElement("output");
  offsetOutput.style.fontVariantNumeric = "tabular-nums";
  offsetOutput.setAttribute("aria-live", "polite");
  offsetLabel.append(offsetTitle, offset, offsetOutput);

  panel.append(normalGroup, applyButton, offsetLabel);

  const status = document.createElement("span");
  status.hidden = true;
  status.setAttribute("role", "status");
  panel.append(status);
  const controls = {state, panel, normalInputs, offset, offsetOutput, status, cleanup: null};
  controls.syncCompact = () => {
    const compact = host.clientWidth < 540;
    panel.style.gridTemplateColumns = compact
      ? "repeat(3, minmax(0, 1fr))"
      : "repeat(3, minmax(58px, .7fr)) auto minmax(150px, 2fr)";
    applyButton.style.gridColumn = compact ? "1 / -1" : "auto";
    offsetLabel.style.gridColumn = compact ? "1 / -1" : "auto";
  };
  const resizeObserver = new ResizeObserver(controls.syncCompact);
  resizeObserver.observe(host);

  function submitNormal(event) {
    event.preventDefault();
    const values = normalInputs.map(input => input.valueAsNumber);
    const magnitude = Math.hypot(...values);
    if (!values.every(Number.isFinite) || magnitude < 1e-12) {
      status.textContent = "Enter a finite, nonzero normal vector.";
      status.hidden = false;
      normalInputs.find(input => !Number.isFinite(input.valueAsNumber) || input.valueAsNumber === 0)
        ?.focus();
      return;
    }
    state.normal = values.map(value => value / magnitude);
    renderNormal(controls);
    updateOffsetLimit(controls, model);
    status.textContent = "Normal set to (" +
      state.normal.map(value => value.toFixed(3)).join(", ") + ").";
    status.hidden = false;
    scheduleSlice(Plotly, host, controls);
  }

  function updateOffset() {
    state.offset = Number(offset.value);
    offsetOutput.value = formatOffset(state.offset);
    scheduleSlice(Plotly, host, controls);
  }

  controls.attach = () => {
    if (controls.active) return;
    controls.active = true;
    panel.addEventListener("submit", submitNormal);
    offset.addEventListener("input", updateOffset);
    resizeObserver.observe(host);
  };
  controls.cleanup = async () => {
    if (!controls.active) return;
    controls.active = false;
    panel.removeEventListener("submit", submitNormal);
    offset.removeEventListener("input", updateOffset);
    if (state.frame) cancelAnimationFrame(state.frame);
    state.frame = 0;
    state.dirty = false;
    resizeObserver.disconnect();
    panel.remove();
    await state.inFlight;
  };
  return controls;
}

function renderNormal(controls) {
  controls.normalInputs.forEach((input, axis) => {
    input.value = String(Number(controls.state.normal[axis].toFixed(5)));
  });
}

function updateOffsetLimit(controls, model) {
  const [nx, ny, nz] = controls.state.normal;
  const limit = model.domain * (Math.abs(nx) + Math.abs(ny) + Math.abs(nz)) * .97;
  controls.offset.min = String(-limit);
  controls.offset.max = String(limit);
  controls.state.offset = Math.max(-limit, Math.min(limit, controls.state.offset));
  controls.offset.value = String(controls.state.offset);
  controls.offsetOutput.value = formatOffset(controls.state.offset);
}

function scheduleSlice(Plotly, host, controls) {
  controls.state.dirty = true;
  if (controls.state.inFlight) return;
  if (controls.state.frame) return;
  controls.state.frame = requestAnimationFrame(() => {
    controls.state.frame = 0;
    controls.state.dirty = false;
    const update = updateSlice(Plotly, host, controls.state).catch(error => {
      console.error("Could not update the field slice.", error);
    }).finally(() => {
      controls.state.inFlight = null;
      if (controls.state.dirty) scheduleSlice(Plotly, host, controls);
    });
    controls.state.inFlight = update;
  });
}

async function updateSlice(Plotly, host, state) {
  const model = host.layout.meta.embla_field_model;
  const plane = samplePlane(state.normal, state.offset, model);
  await Plotly.update(host, {
    x: [plane.x, plane.coordinates],
    y: [plane.y, plane.coordinates],
    z: [plane.z, plane.values],
    intensity: [plane.flatValues, null],
  }, {
    "xaxis.range": [-plane.extent, plane.extent],
    "yaxis.range": [-plane.extent, plane.extent],
    "xaxis.title.text": "u (plane coordinate)",
    "yaxis.title.text": "v (plane coordinate)",
    "scene.uirevision": "embla-field-camera",
  }, [fieldTraceIndices.plane, fieldTraceIndices.heatmap]);
}

function isInitialSlice(state, model) {
  return Math.abs(state.offset - Number(model.offset)) < 1e-12 &&
    state.normal.every((value, index) => Math.abs(value - Number(model.normal[index])) < 1e-12);
}

function samplePlane(normal, offset, model) {
  const center = normal.map(component => component * offset);
  const references = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
  references.sort((left, right) =>
    Math.abs(dot(left, normal)) - Math.abs(dot(right, normal)));
  const u = normalize(cross(normal, references[0]));
  const v = cross(normal, u);
  const extent = planeExtent(center, u, v, model.domain);
  const coordinates = Array.from(
    {length: model.planeSamples},
    (_, index) => extent * (2 * index / (model.planeSamples - 1) - 1),
  );
  const x = [];
  const y = [];
  const z = [];
  const flatValues = [];
  const values = [];

  for (const vCoordinate of coordinates) {
    const row = [];
    for (const uCoordinate of coordinates) {
      const point = center.map((value, axis) =>
        value + u[axis] * uCoordinate + v[axis] * vCoordinate);
      const field = dipoleMagnitude(point, model);
      x.push(point[0]);
      y.push(point[1]);
      z.push(point[2]);
      flatValues.push(field);
      row.push(field);
    }
    values.push(row);
  }
  return {x, y, z, flatValues, values, coordinates, extent};
}

function planeExtent(center, u, v, domain) {
  let extent = Infinity;
  for (let axis = 0; axis < 3; axis += 1) {
    const width = Math.abs(u[axis]) + Math.abs(v[axis]);
    if (width < 1e-12) continue;
    extent = Math.min(extent, (domain - Math.abs(center[axis])) / width);
  }
  return Math.max(0, extent);
}

function dipoleMagnitude(point, model) {
  const [x, y, z] = point;
  const radiusSquared = x * x + y * y + z * z + model.softening ** 2;
  const magnitude = Math.hypot(3 * x * z, 3 * y * z, 2 * z * z - x * x - y * y);
  return Math.round(magnitude / radiusSquared ** 2.5 / model.analyticPeak * 1e6) / 1e6;
}

function normalize(vector) {
  const magnitude = Math.hypot(...vector);
  return vector.map(component => component / magnitude);
}

function cross(left, right) {
  return [
    left[1] * right[2] - left[2] * right[1],
    left[2] * right[0] - left[0] * right[2],
    left[0] * right[1] - left[1] * right[0],
  ];
}

function dot(left, right) {
  return left.reduce((sum, value, index) => sum + value * right[index], 0);
}

function formatOffset(value) {
  return "R = " + value.toFixed(2);
}

function styleInput(input) {
  Object.assign(input.style, {
    boxSizing: "border-box",
    width: "100%",
    minWidth: "0",
    minHeight: "38px",
    padding: "6px 8px",
    color: "var(--askr-chart-text)",
    background: "var(--askr-chart-paper)",
    border: "1px solid var(--askr-chart-axis)",
    borderRadius: "6px",
    font: "inherit",
  });
}
