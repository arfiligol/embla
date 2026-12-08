import assert from 'node:assert/strict';
import test from 'node:test';

import {observeFigure, preserveFigureSize} from '../outputs/embla-responsive.mjs';

test('preserves observer dimensions while keeping refreshed legend sizing', () => {
  const plot = {
    layout: {
      width: 323,
      height: 410,
      margin: {l: 59, r: 28, t: 42, b: 122},
      meta: {embla_sizing: {height: 360, toolbarTop: 16, itemWidths: [70, 90]}},
    },
  };
  const layout = {
    height: 360,
    margin: {l: 59, r: 28, t: 16, b: 122},
    meta: {embla_sizing: {height: 360, toolbarTop: 16, itemWidths: [70, 90, 110]}},
  };

  const next = preserveFigureSize(plot, layout);

  assert.deepEqual(next.width, 323);
  assert.deepEqual(next.height, 410);
  assert.deepEqual(next.margin, {l: 59, r: 28, t: 42, b: 122});
  assert.deepEqual(next.meta.embla_sizing.itemWidths, [70, 90, 110]);
  assert.deepEqual(layout.margin.t, 16);
});

test('keeps requested fixed width and applies changes to the base size', () => {
  const plot = {
    layout: {width: 800, height: 386, margin: {t: 42},
      meta: {embla_sizing: {height: 360, toolbarTop: 16}}},
  };
  const layout = {
    autosize: false, width: 600, height: 400, margin: {t: 45},
    meta: {embla_sizing: {height: 400, toolbarTop: 45}},
  };
  const next = preserveFigureSize(plot, layout);

  assert.deepEqual([next.width, next.height, next.margin.t], [600, 426, 71]);
});

test('does not add Embla dimensions to figures without sizing metadata', () => {
  const layout = {height: 360, margin: {t: 16}};

  const plot = {layout: {width: 323, height: 386, meta: {embla_sizing: {}}}};
  assert.equal(preserveFigureSize(plot, layout), layout);
});

test('reserves the same toolbar strip at each CSS scale', async () => {
  const originalResizeObserver = globalThis.ResizeObserver;
  const originalRequestAnimationFrame = globalThis.requestAnimationFrame;
  let frame;
  globalThis.requestAnimationFrame = callback => { frame = callback; return 1; };
  globalThis.ResizeObserver = class {
    observe() {}
    disconnect() {}
  };
  try {
    const baseHeight = 360;
    const baseTop = 16;
    for (const toolbarHeight of [27, 54]) {
      for (const scale of [0.67, 1, 1.33]) {
        const toolbar = {
          style: {removeProperty() {}},
          offsetHeight: toolbarHeight,
          getBoundingClientRect: () => ({height: toolbarHeight * scale}),
        };
        const parentElement = {clientWidth: 323};
        const plot = {
          parentElement,
          isConnected: true,
          getClientRects: () => [{}],
          querySelector: () => toolbar,
          on() {},
          layout: {height: baseHeight, margin: {t: baseTop},
            meta: {embla_sizing: {height: baseHeight, toolbarTop: baseTop,
              toolbarBreakpoint: 540, itemWidths: [], sideMargins: 32, rowHeight: 24}}},
        };
        const patches = [];
        const stop = observeFigure({relayout: async (_plot, patch) => patches.push(patch)}, plot);
        try {
          await frame();
          assert.deepEqual(patches, [{
            width: 323,
            height: baseHeight + toolbarHeight,
            'margin.t': baseTop + toolbarHeight,
          }]);
        } finally {
          stop();
        }
      }
    }
  } finally {
    globalThis.ResizeObserver = originalResizeObserver;
    globalThis.requestAnimationFrame = originalRequestAnimationFrame;
  }
});
