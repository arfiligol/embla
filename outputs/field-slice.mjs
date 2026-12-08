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
  controls.syncCameraCanvas();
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
    cameraDirty: false,
    camera: null,
    drag: null,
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
  controls.syncCameraCanvas = () => host.querySelectorAll(".gl-container canvas").forEach(canvas => {
    canvas.tabIndex = 0;
    canvas.setAttribute("aria-label", "3D electric field. Drag to rotate; use the mouse wheel to zoom. Focus and use arrow keys to rotate, plus or minus to zoom.");
  });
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

  function isSceneCanvas(target) {
    return target instanceof Element && target.matches(".gl-container canvas");
  }

  function suppressSceneEvent(event) {
    event.preventDefault();
    event.stopImmediatePropagation();
  }

  function setCameraFromPointer(event) {
    if (!state.drag || event.pointerId !== state.drag.pointerId) return;
    suppressSceneEvent(event);
    state.camera = orbitCamera(state.drag.camera, event.clientX - state.drag.x,
      event.clientY - state.drag.y);
    scheduleCamera(Plotly, host, controls);
  }

  function beginCameraDrag(event) {
    if (!isSceneCanvas(event.target) || event.button !== 0) return;
    suppressSceneEvent(event);
    const canvas = event.target;
    state.camera = readCamera(host);
    state.drag = {
      pointerId: event.pointerId,
      x: event.clientX,
      y: event.clientY,
      camera: state.camera,
    };
    canvas.focus({preventScroll: true});
    canvas.setPointerCapture?.(event.pointerId);
  }

  function endCameraDrag(event) {
    if (!state.drag || event.pointerId !== state.drag.pointerId) return;
    suppressSceneEvent(event);
    state.drag = null;
  }

  function zoomCamera(event) {
    if (!isSceneCanvas(event.target)) return;
    suppressSceneEvent(event);
    state.camera = zoomCameraBy(state.camera ?? readCamera(host), event.deltaY);
    scheduleCamera(Plotly, host, controls);
  }

  function keyCamera(event) {
    if (!isSceneCanvas(event.target)) return;
    const camera = state.camera ?? readCamera(host);
    const step = event.shiftKey ? .04 : .1;
    const updates = {
      ArrowLeft: () => orbitCamera(camera, -step / .01, 0),
      ArrowRight: () => orbitCamera(camera, step / .01, 0),
      ArrowUp: () => orbitCamera(camera, 0, -step / .01),
      ArrowDown: () => orbitCamera(camera, 0, step / .01),
      "+": () => zoomCameraBy(camera, -80),
      "=": () => zoomCameraBy(camera, -80),
      "-": () => zoomCameraBy(camera, 80),
    };
    if (!updates[event.key]) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    state.camera = updates[event.key]();
    scheduleCamera(Plotly, host, controls);
  }

  controls.attach = () => {
    if (controls.active) return;
    controls.active = true;
    panel.addEventListener("submit", submitNormal);
    offset.addEventListener("input", updateOffset);
    host.addEventListener("pointerdown", beginCameraDrag, true);
    host.addEventListener("pointermove", setCameraFromPointer, true);
    host.addEventListener("pointerup", endCameraDrag, true);
    host.addEventListener("pointercancel", endCameraDrag, true);
    host.addEventListener("wheel", zoomCamera, {capture: true, passive: false});
    host.addEventListener("keydown", keyCamera, true);
    resizeObserver.observe(host);
  };
  controls.cleanup = async () => {
    if (!controls.active) return;
    controls.active = false;
    panel.removeEventListener("submit", submitNormal);
    offset.removeEventListener("input", updateOffset);
    host.removeEventListener("pointerdown", beginCameraDrag, true);
    host.removeEventListener("pointermove", setCameraFromPointer, true);
    host.removeEventListener("pointerup", endCameraDrag, true);
    host.removeEventListener("pointercancel", endCameraDrag, true);
    host.removeEventListener("wheel", zoomCamera, true);
    host.removeEventListener("keydown", keyCamera, true);
    state.drag = null;
    if (state.frame) cancelAnimationFrame(state.frame);
    state.frame = 0;
    state.dirty = false;
    state.cameraDirty = false;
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
  scheduleUpdate(Plotly, host, controls);
}

function scheduleCamera(Plotly, host, controls) {
  controls.state.cameraDirty = true;
  scheduleUpdate(Plotly, host, controls);
}

function scheduleUpdate(Plotly, host, controls) {
  if (controls.state.inFlight) return;
  if (controls.state.frame) return;
  controls.state.frame = requestAnimationFrame(() => {
    controls.state.frame = 0;
    const state = controls.state;
    const updateSliceData = state.dirty;
    const updateCameraData = state.cameraDirty;
    state.dirty = false;
    state.cameraDirty = false;
    const update = (updateSliceData
      ? updateSlice(Plotly, host, state)
      : updateCameraData
        ? Plotly.relayout(host, {"scene.camera": state.camera})
        : Promise.resolve()).catch(error => {
      console.error("Could not update the field slice.", error);
    }).finally(() => {
      state.inFlight = null;
      if (state.dirty || state.cameraDirty) scheduleUpdate(Plotly, host, controls);
    });
    state.inFlight = update;
  });
}

async function updateSlice(Plotly, host, state) {
  const model = host.layout.meta.embla_field_model;
  const plane = samplePlane(state.normal, state.offset, model);
  const camera = state.camera ?? readCamera(host);
  await Plotly.update(host, {
    x: [plane.x, plane.uCoordinates],
    y: [plane.y, plane.vCoordinates],
    z: [plane.z, plane.values],
    i: [plane.i, null],
    j: [plane.j, null],
    k: [plane.k, null],
    intensity: [plane.flatValues, null],
  }, {
    "xaxis.range": plane.uRange,
    "yaxis.range": plane.vRange,
    "xaxis.title.text": "u (plane coordinate)",
    "yaxis.title.text": "v (plane coordinate)",
    "scene.uirevision": "embla-field-camera",
    "scene.camera": camera,
  }, [fieldTraceIndices.plane, fieldTraceIndices.heatmap]);
}

function readCamera(host) {
  const camera = host._fullLayout?.scene?._scene?.getCamera?.();
  return camera ? structuredClone(camera) : structuredClone(host.layout.scene.camera);
}

function orbitCamera(camera, deltaX, deltaY) {
  const center = camera.center ?? {x: 0, y: 0, z: 0};
  const dx = camera.eye.x - center.x;
  const dy = camera.eye.y - center.y;
  const dz = camera.eye.z - center.z;
  const radius = Math.hypot(dx, dy, dz);
  const azimuth = Math.atan2(dy, dx) - deltaX * .01;
  const elevation = Math.max(-1.52, Math.min(1.52, Math.asin(dz / radius) + deltaY * .01));
  return {
    ...camera,
    eye: {
      x: center.x + radius * Math.cos(elevation) * Math.cos(azimuth),
      y: center.y + radius * Math.cos(elevation) * Math.sin(azimuth),
      z: center.z + radius * Math.sin(elevation),
    },
  };
}

function zoomCameraBy(camera, deltaY) {
  const center = camera.center ?? {x: 0, y: 0, z: 0};
  const dx = camera.eye.x - center.x;
  const dy = camera.eye.y - center.y;
  const dz = camera.eye.z - center.z;
  const radius = Math.hypot(dx, dy, dz);
  const nextRadius = Math.max(.35, Math.min(30, radius * Math.exp(deltaY * .001)));
  const scale = nextRadius / radius;
  return {...camera, eye: {
    x: center.x + dx * scale,
    y: center.y + dy * scale,
    z: center.z + dz * scale,
  }};
}

function isInitialSlice(state, model) {
  return Math.abs(state.offset - Number(model.offset)) < 1e-12 &&
    state.normal.every((value, index) => Math.abs(value - Number(model.normal[index])) < 1e-12);
}

function samplePlane(normal, offset, model) {
  const center = normal.map(component => component * offset);
  const references = [[0, 1, 0], [1, 0, 0], [0, 0, 1]];
  references.sort((left, right) =>
    Math.abs(dot(left, normal)) - Math.abs(dot(right, normal)));
  const u = normalize(cross(references[0], normal));
  const v = cross(normal, u);
  const boundary = sliceBoundary(normal, offset, model.domain);
  const uRange = projectedRange(boundary, u);
  const vRange = projectedRange(boundary, v);
  const count = model.planeSamples;
  const uCoordinates = sampleRange(uRange, count);
  const vCoordinates = sampleRange(vRange, count);
  const x = [];
  const y = [];
  const z = [];
  const flatValues = [];
  const values = [];

  for (const vCoordinate of vCoordinates) {
    const row = [];
    for (const uCoordinate of uCoordinates) {
      const point = center.map((value, axis) =>
        value + u[axis] * uCoordinate + v[axis] * vCoordinate);
      const inside = point.every(value => Math.abs(value) <= model.domain + 1e-10);
      const field = inside ? dipoleMagnitude(point, model) : null;
      x.push(point[0]);
      y.push(point[1]);
      z.push(point[2]);
      flatValues.push(field);
      row.push(field);
    }
    values.push(row);
  }
  return {
    x, y, z, flatValues, values, uCoordinates, vCoordinates, uRange, vRange,
    ...sliceTriangles(flatValues, count),
  };
}

function sliceBoundary(normal, offset, domain) {
  const corners = [-domain, domain].flatMap(x =>
    [-domain, domain].flatMap(y => [-domain, domain].map(z => [x, y, z])));
  const distances = corners.map(point => dot(point, normal) - offset);
  const intersections = corners.filter((_, index) => Math.abs(distances[index]) < 1e-10);
  for (const [index, mask] of [4, 2, 1].entries()) {
    for (let start = 0; start < corners.length; start += 1) {
      if (start & mask) continue;
      const end = start | mask;
      if (distances[start] * distances[end] >= 0) continue;
      const fraction = distances[start] / (distances[start] - distances[end]);
      const point = [...corners[start]];
      point[index] += 2 * domain * fraction;
      intersections.push(point);
    }
  }
  return intersections;
}

function projectedRange(points, axis) {
  const coordinates = points.map(point => dot(point, axis));
  return [Math.min(...coordinates), Math.max(...coordinates)];
}

function sampleRange([lower, upper], count) {
  return Array.from({length: count}, (_, index) =>
    lower + (upper - lower) * index / (count - 1));
}

function sliceTriangles(values, count) {
  const i = [];
  const j = [];
  const k = [];
  for (let row = 0; row < count - 1; row += 1) {
    for (let col = 0; col < count - 1; col += 1) {
      const a = row * count + col;
      const b = a + 1;
      const c = a + count;
      const d = c + 1;
      for (const [first, second, third] of [[a, b, d], [a, d, c]]) {
        if (values[first] === null || values[second] === null || values[third] === null) continue;
        i.push(first);
        j.push(second);
        k.push(third);
      }
    }
  }
  return {i, j, k};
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
