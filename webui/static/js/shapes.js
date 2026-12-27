// The shapes of M3 Expressive as SVG paths: cookies, clovers, suns. Plus the loader and the wavy progress bar.
import { h, svg } from './dom.js';
import { t } from './i18n.js';

const POINTS = 144;
/** [lobes, depth], depth 0 = circle. All shapes have the same number of points, so any of them can morph into any other. */
export const SHAPES = {
  circle: [1, 0], cookie4: [4, .085], cookie6: [6, .055], cookie7: [7, .048], cookie9: [9, .036], cookie12: [12, .027], clover4: [4, .15], clover8: [8, .065], sunny: [10, .05], flower: [6, .1],
};
const radii = ([lobes, depth]) => Array.from({ length: POINTS }, (_, i) => 1 - depth + depth * Math.cos((i / POINTS) * Math.PI * 2 * lobes));
const outline = (r, size = 100, turn = 0) => {
  const m = size / 2;
  return `M${r.map((v, i) => { const a = (i / POINTS) * Math.PI * 2 - Math.PI / 2 + turn; return `${(m + Math.cos(a) * v * m).toFixed(2)} ${(m + Math.sin(a) * v * m).toFixed(2)}`; }).join('L')}Z`;
};
export const shapePath = (name, size = 100) => outline(radii(SHAPES[name] ?? SHAPES.circle), size);

/** Always the same shape for the same name, so that channels are easy to recognize. */
const ORDER = ['cookie9', 'clover4', 'cookie6', 'sunny', 'cookie4', 'cookie12', 'flower', 'cookie7', 'clover8'];
export const nameHash = (text) => [...text].reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7);
export const shapeOf = (name) => ORDER[nameHash(name) % ORDER.length];

/** A resting shape behind an icon, e.g. in empty views. */
export const iconShape = (shape, content, cls = '') => h('span', { class: `icon-shape ${cls}` }, svg('svg', { viewBox: '0 0 100 100', 'aria-hidden': 'true' }, svg('path', { d: shapePath(shape) })), content);

const calm = matchMedia('(prefers-reduced-motion: reduce)');
/** Loader of M3 Expressive: a shape that turns and changes into the next one. */
export function loader(text = t('common.loading'), size = 'm') {
  const shapes = ['sunny', 'cookie9', 'cookie4', 'clover4', 'cookie7', 'flower'].map((n) => radii(SHAPES[n])), path = svg('path', { d: outline(shapes[0]) });
  const el = h('div', { class: `loader loader-${size}`, role: 'progressbar', 'aria-label': text }, svg('svg', { viewBox: '0 0 100 100', 'aria-hidden': 'true' }, path));
  if (calm.matches) return el;
  const BEAT = 650, start = performance.now(), spring = (x) => 1 - Math.exp(-6 * x) * Math.cos(7 * x);
  let seen = false;
  const step = (at) => {
    if (el.isConnected) seen = true; else if (seen || at - start > 5000) return; // removed from the page
    const beat = Math.max(0, at - start) / BEAT, i = Math.floor(beat), k = spring(beat - i), a = shapes[i % shapes.length], b = shapes[(i + 1) % shapes.length];
    path.setAttribute('d', outline(a.map((v, j) => v + (b[j] - v) * k), 100, (i + k) * (Math.PI / 2) + beat * .35));
    requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
  return el;
}

/** Wavy progress bar. value: 0 to 1. Move it with .set(value) instead of building it again. */
export function wave(value, { text = t('common.progress'), moving = true } = {}) {
  const LENGTH = 40, d = `M0 7${Array.from({ length: 60 }, () => `q${LENGTH / 4} -5 ${LENGTH / 2} 0t${LENGTH / 2} 0`).join('')}`;
  const el = h('div', { class: `wave ${moving ? 'moving' : ''}`, role: 'progressbar', 'aria-label': text, 'aria-valuemin': 0, 'aria-valuemax': 100 },
    h('div', { class: 'wave-done' }, svg('svg', { class: 'wave-line', 'aria-hidden': 'true', height: 14, width: 2400 }, svg('path', { d }))), h('div', { class: 'wave-rest' }));
  el.set = (v) => { const p = Math.max(0, Math.min(1, v || 0)); el.style.setProperty('--value', p); el.setAttribute('aria-valuenow', Math.round(p * 100)); };
  el.set(value);
  return el;
}
