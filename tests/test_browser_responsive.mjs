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

test('keeps the authored width and grows a Plotly.py pixel-height wrapper', async () => {
  const originalResizeObserver = globalThis.ResizeObserver;
  const originalRequestAnimationFrame = globalThis.requestAnimationFrame;
  let frame;
  let resize;
  globalThis.requestAnimationFrame = callback => { frame = callback; return 1; };
  globalThis.ResizeObserver = class {
    constructor(callback) { resize = callback; }
    observe() {}
    disconnect() {}
  };

  try {
    const wrapper = {style: {height: '440px'}};
    const toolbar = {style: {removeProperty() {}}, offsetHeight: 26};
    const container = {clientWidth: 323};
    const plot = {
      parentElement: wrapper,
      style: {height: '100%'},
      isConnected: true,
      getClientRects: () => [{}],
      querySelector: () => toolbar,
      on() {},
      layout: {width: 800, autosize: false, height: 440, margin: {t: 16},
        meta: {embla_sizing: {height: 440, toolbarTop: 16,
          toolbarBreakpoint: 540, itemWidths: [], sideMargins: 32, rowHeight: 24}}},
    };
    const Plotly = {async relayout(target, patch) {
      delete target.layout.autosize;
      Object.assign(target.layout, patch);
      target.layout.margin.t = patch['margin.t'];
    }};
    const stop = observeFigure(Plotly, plot, container);
    try {
      await frame();
      assert.equal(wrapper.style.height, '466px');
      resize([]);
      await frame();
      assert.equal(plot.layout.width, 800);
      container.clientWidth = 600;
      resize([]);
      await frame();
      assert.equal(wrapper.style.height, '440px');
    } finally {
      stop();
    }
  } finally {
    globalThis.ResizeObserver = originalResizeObserver;
    globalThis.requestAnimationFrame = originalRequestAnimationFrame;
  }
});

test('table height uses wrapped header geometry and ignores tall body cells', async () => {
  const originalResizeObserver = globalThis.ResizeObserver;
  const originalRequestAnimationFrame = globalThis.requestAnimationFrame;
  let frame;
  globalThis.requestAnimationFrame = callback => { frame = callback; return 1; };
  globalThis.ResizeObserver = class {
    observe() {}
    disconnect() {}
  };
  try {
    for (const actualHeaderHeight of [36, 63.4]) {
      const container = {clientWidth: 323};
      const toolbar = {style: {removeProperty() {}}, offsetHeight: 26};
      const header = {getBBox: () => ({height: actualHeaderHeight})};
      const body = {getBBox: () => ({height: 80})};
      const plot = {
        parentElement: container,
        style: {height: '148px'},
        data: [{type: 'table', header: {height: 36}, cells: {height: 80}}],
        isConnected: true,
        getClientRects: () => [{}],
        querySelector(selector) {
          if (selector === '.modebar') return toolbar;
          if (selector === ".table-control-view .column-block[id='header'] .cell-rect") return header;
          return body;
        },
        on() {},
        layout: {height: 148, margin: {t: 16},
          meta: {embla_sizing: {height: 148, toolbarTop: 16, toolbarBreakpoint: 540,
            itemWidths: [], sideMargins: 32, rowHeight: 24}}},
      };
      const stop = observeFigure({async relayout(target, patch) { target.layout.height = patch.height; }}, plot);
      try {
        await frame();
        assert.equal(plot.style.height, `${148 + 26 + Math.ceil(actualHeaderHeight - 36)}px`);
      } finally {
        stop();
      }
    }
  } finally {
    globalThis.ResizeObserver = originalResizeObserver;
    globalThis.requestAnimationFrame = originalRequestAnimationFrame;
  }
});
