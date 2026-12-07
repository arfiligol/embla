import assert from 'node:assert/strict';
import test from 'node:test';

import {preserveFigureSize} from '../outputs/embla-responsive.mjs';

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
