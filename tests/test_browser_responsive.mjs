import assert from 'node:assert/strict';
import test from 'node:test';

import {observeFigure, preserveFigureSize} from '../outputs/embla-responsive.mjs';

test('preserves observer dimensions while keeping refreshed legend sizing', () => {
  const plot = {
    layout: {
      width: 323,
      height: 410,
      legend: {orientation: 'h', yref: 'container'},
      margin: {l: 59, r: 28, t: 42, b: 122},
      meta: {embla_sizing: {height: 360, toolbarTop: 16, itemWidths: [70, 90],
        sideMargins: 87, rowHeight: 24}},
    },
  };
  const layout = {
    height: 360,
    legend: {orientation: 'h', yref: 'container'},
    margin: {l: 59, r: 28, t: 16, b: 122},
    meta: {embla_sizing: {height: 360, toolbarTop: 16, itemWidths: [70, 90, 110],
      sideMargins: 87, rowHeight: 24}},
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

test('reserves wrapped horizontal legend rows and keeps the measured ink gap', async () => {
  const originalResizeObserver = globalThis.ResizeObserver;
  const originalRequestAnimationFrame = globalThis.requestAnimationFrame;
  let frame;
  let afterplot;
  let gap = 10;
  globalThis.requestAnimationFrame = callback => { frame = callback; return 1; };
  globalThis.ResizeObserver = class { observe() {} disconnect() {} };
  try {
    const toolbar = {
      style: {removeProperty() {}}, offsetHeight: 27,
      getClientRects: () => [{}],
      getBoundingClientRect: () => ({left: 0, top: 0, right: 30, bottom: 27, width: 30, height: 27}),
    };
    const text = {
      getClientRects: () => [{}],
      getBoundingClientRect: () => ({top: 100 + gap, bottom: 116 + gap}),
    };
    const legend = {getClientRects: () => [{}], querySelectorAll: () => [text]};
    const axisInk = [{getClientRects: () => [{}], getBoundingClientRect: () => ({top: 80, bottom: 100})}];
    const container = {clientWidth: 300};
    const plot = {
      parentElement: container,
      get offsetHeight() { return plot.layout.height; },
      getBoundingClientRect: () => ({height: plot.layout.height}),
      isConnected: true, getClientRects: () => [{}],
      querySelector: selector => selector === '.legend' ? legend : toolbar,
      querySelectorAll: selector => selector.includes('.xaxislayer-above') ? axisInk : [],
      on(_event, callback) { afterplot = callback; }, removeListener() {},
      _fullLayout: {_size: {b: 110}},
      layout: {width: 300, height: 260, margin: {t: 16, b: 84},
        legend: {orientation: 'h', yref: 'container'},
        meta: {embla_sizing: {height: 260, toolbarTop: 16, toolbarBreakpoint: 540,
          itemWidths: [110, 110, 110], sideMargins: 32, rowHeight: 24,
          legendGap: 18, marginBottom: 84}}},
    };
    const patches = [];
    const stop = observeFigure({async relayout(target, patch) {
      patches.push(patch);
      Object.assign(target.layout, patch);
      if (patch['margin.t'] !== undefined) target.layout.margin.t = patch['margin.t'];
      if (patch['margin.b'] !== undefined) target.layout.margin.b = patch['margin.b'];
      gap = 18;
      afterplot();
    }}, plot, container);
    try {
      await frame();
      await frame();
      assert.equal(plot.layout.height, 311);
      assert.equal(plot.layout.margin.t, 43);
      assert.equal(plot.layout.margin.b, 118);
      assert.equal(patches.length, 1, 'the observer settles after one corrected relayout');
    } finally {
      stop();
    }
  } finally {
    globalThis.ResizeObserver = originalResizeObserver;
    globalThis.requestAnimationFrame = originalRequestAnimationFrame;
  }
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

test('reserves a toolbar row only when it meets figure content', async () => {
  const originalResizeObserver = globalThis.ResizeObserver;
  const originalRequestAnimationFrame = globalThis.requestAnimationFrame;
  let frame;
  globalThis.requestAnimationFrame = callback => { frame = callback; return 1; };
  globalThis.ResizeObserver = class {
    observe() {}
    disconnect() {}
  };
  try {
    const toolbarBounds = {left: 100, top: 16, right: 292, bottom: 43,
      width: 192, height: 27};
    const cases = [
      {
        name: 'untitled plot area',
        content: [{left: 0, top: 30, right: 600, bottom: 300}],
        reserve: true,
      },
      {
        name: 'title beside toolbar',
        content: [
          {left: 12, top: 20, right: 84, bottom: 49},
          {left: 40, top: 65, right: 560, bottom: 300},
        ],
        reserve: false,
      },
      {
        name: 'long title',
        content: [
          {left: 90, top: 20, right: 360, bottom: 49},
          {left: 40, top: 65, right: 560, bottom: 300},
        ],
        reserve: true,
      },
      {
        name: 'legend beside plot',
        content: [
          {left: 20, top: 65, right: 80, bottom: 300},
          {left: 250, top: 20, right: 380, bottom: 92},
        ],
        reserve: true,
      },
      {
        name: 'three-dimensional scene',
        content: [{left: 70, top: 20, right: 400, bottom: 300}],
        reserve: true,
      },
    ];

    for (const {name, content, reserve} of cases) {
      for (const scale of [0.67, 1, 1.33]) {
        const rectAtScale = (bounds, previousRow = 0) => ({
          left: bounds.left * scale,
          top: (bounds.top + previousRow) * scale,
          right: bounds.right * scale,
          bottom: (bounds.bottom + previousRow) * scale,
          width: bounds.width ? bounds.width * scale : (bounds.right - bounds.left) * scale,
          height: bounds.height ? bounds.height * scale : (bounds.bottom - bounds.top) * scale,
        });
        const toolbar = {
          style: {removeProperty() {}},
          offsetHeight: 27,
          getClientRects: () => [toolbarBounds],
          getBoundingClientRect: () => rectAtScale(toolbarBounds),
        };
        const elements = content.map(bounds => ({
          getClientRects: () => [bounds],
          getBoundingClientRect: () => rectAtScale(bounds,
            Math.max(0, plot.layout.margin.t - 16)),
        }));
        const container = {clientWidth: 1280};
        const plot = {
          parentElement: container,
          get offsetHeight() { return plot.layout.height; },
          getBoundingClientRect: () => ({height: plot.layout.height * scale}),
          isConnected: true,
          getClientRects: () => [{}],
          querySelector: () => toolbar,
          querySelectorAll: () => elements,
          on() {},
          layout: {height: 360, margin: {t: 16},
            meta: {embla_sizing: {height: 360, toolbarTop: 16,
              toolbarBreakpoint: 540, itemWidths: [], sideMargins: 32, rowHeight: 24}}},
        };
        const stop = observeFigure({async relayout(target, patch) {
          Object.assign(target.layout, patch);
          if (patch['margin.t'] !== undefined) {
            target.layout.margin.t = patch['margin.t'];
          }
        }}, plot, container);
        try {
          for (let frameCount = 0; frameCount < 3; frameCount += 1) {
            await frame();
          }
          assert.equal(plot.layout.height, 360 + (reserve ? 27 : 0), `${name} at ${scale}x`);
          assert.equal(plot.layout.margin.t, 16 + (reserve ? 27 : 0), `${name} at ${scale}x`);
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

test('responsive base height does not replace the settled toolbar-adjusted height', async () => {
  const originalResizeObserver = globalThis.ResizeObserver;
  const originalRequestAnimationFrame = globalThis.requestAnimationFrame;
  let frame;
  globalThis.requestAnimationFrame = callback => { frame = callback; return 1; };
  globalThis.ResizeObserver = class {
    observe() {}
    disconnect() {}
  };
  try {
    const toolbar = {style: {removeProperty() {}}, offsetHeight: 27};
    const plot = {
      parentElement: {clientWidth: 375},
      isConnected: true,
      getClientRects: () => [{}],
      querySelector: () => toolbar,
      on() {},
      layout: {width: 375, height: 987, margin: {t: 43},
        meta: {
          embla_responsive: {breakpoint: 560, narrow: {height: 960}, wide: {height: 600}},
          embla_sizing: {height: 600, toolbarTop: 16, toolbarBreakpoint: 540,
            itemWidths: [], sideMargins: 32, rowHeight: 24},
        }},
    };
    const stop = observeFigure({relayout: async () => assert.fail('Settled plot relaid out')}, plot);
    try { await frame(); } finally { stop(); }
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

test('uses tick bounds when native automargin keeps the bottom legend too far away', async () => {
  const originalResizeObserver = globalThis.ResizeObserver;
  const originalRequestAnimationFrame = globalThis.requestAnimationFrame;
  let frame;
  globalThis.requestAnimationFrame = callback => { frame = callback; return 1; };
  globalThis.ResizeObserver = class {
    observe() {}
    disconnect() {}
  };
  try {
    let tickBottom = 250;
    let afterplot;
    const tick = {
      getClientRects: () => [{}],
      getBoundingClientRect: () => ({bottom: tickBottom}),
      getAttribute: () => 'x2tick',
    };
    const upperTick = {
      getClientRects: () => [{}],
      getBoundingClientRect: () => ({bottom: 180}),
      getAttribute: () => 'xtick',
    };
    const legendText = {
      getClientRects: () => [{}],
      getBoundingClientRect: () => ({top: 299}),
    };
    const legend = {
      getClientRects: () => [{}],
      querySelectorAll: () => [legendText],
    };
    const layout = {
      width: 630, height: 360, margin: {t: 16, b: 83},
      xaxis: {automargin: true}, xaxis2: {automargin: true},
      legend: {orientation: 'h', yref: 'container'},
      meta: {embla_sizing: {height: 360, toolbarTop: 16, toolbarBreakpoint: 540,
        itemWidths: [80], sideMargins: 32, rowHeight: 24, legendGap: 18, marginBottom: 83}},
    };
    const plot = {
      parentElement: {clientWidth: 630},
      isConnected: true,
      getClientRects: () => [{}],
      querySelector: selector => selector === '.legend' ? legend : null,
      querySelectorAll: selector => selector.includes('.xaxislayer-above') ? [upperTick, tick] : [],
      on(_event, callback) { afterplot = callback; },
      layout,
      _fullLayout: {_size: {b: 98}},
    };
    const patches = [];
    const stop = observeFigure({async relayout(target, patch) {
      patches.push(patch);
      target.layout.margin.b = patch['margin.b'];
      target.layout.xaxis.automargin = patch['xaxis.automargin'];
      target.layout.xaxis2.automargin = patch['xaxis2.automargin'];
      target._fullLayout._size.b = patch['margin.b'];
      tickBottom = 281;
    }}, plot);
    try {
      await frame();
      await frame();
      assert.deepEqual(patches, [{
        'margin.b': 67,
        'xaxis.automargin': 'left+right+top',
        'xaxis2.automargin': 'left+right+top',
      }]);

      const updated = {...layout, margin: {...layout.margin, b: 83},
        xaxis: {automargin: true}, xaxis2: {automargin: true}};
      assert.equal(preserveFigureSize(plot, updated).xaxis.automargin, 'left+right+top');
      assert.equal(preserveFigureSize(plot, updated).xaxis2.automargin, 'left+right+top');
      assert.equal(updated.xaxis2.automargin, true);
      const custom = {...updated, margin: {...updated.margin, b: 110}};
      assert.equal(preserveFigureSize(plot, custom).margin.b, 110);
      const titled = {...updated, xaxis2: {automargin: true, title: {text: 'Time'}}};
      assert.deepEqual(preserveFigureSize(plot, titled).xaxis2, titled.xaxis2);
      const manual = {...updated, xaxis2: {automargin: false}};
      assert.equal(preserveFigureSize(plot, manual).xaxis2.automargin, false);

      plot.layout = preserveFigureSize(plot, custom);
      plot._fullLayout._size.b = 110;
      tickBottom = 240;
      const next = preserveFigureSize(plot, updated);
      assert.equal(next.margin.b, 83, 'a caller margin is not reused as an observer correction');
      afterplot();
      await frame();
      assert.equal(plot.layout.margin.b, 110, 'live redraw respects an explicit bottom margin');
      assert.equal(patches.length, 1);
    } finally {
      stop();
    }
  } finally {
    globalThis.ResizeObserver = originalResizeObserver;
    globalThis.requestAnimationFrame = originalRequestAnimationFrame;
  }
});
