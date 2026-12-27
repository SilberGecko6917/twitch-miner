// The little miner, our own logo. It is drawn in the colors of the panel (--logo-*, see color.js) and can blink, look around and sleep.
// An uploaded logo takes its place everywhere.
import { h, svg } from './dom.js';
import { shapePath } from './shapes.js';
import { logoColors } from './color.js';

const VIEW = '34 54 444 444';
/** The drawing: [element, attributes, color]. static/icon.svg is the same picture for the time before the script runs. */
const HEAD = [
  ['path', { d: shapePath('cookie9', 392), transform: 'translate(60 104)' }, 'face'],
  ['path', { d: 'M92 236C92 128 162 62 256 62s164 66 164 174z' }, 'helmet'], ['path', { d: 'M226 64h60v172h-60z', opacity: .16 }, 'brim'],
  ['rect', { x: 58, y: 214, width: 396, height: 46, rx: 23 }, 'brim'], ['circle', { cx: 256, cy: 156, r: 50 }, 'brim'], ['circle', { cx: 256, cy: 156, r: 35 }, 'lamp'],
];
const SMILE = ['path', { d: 'M228 420q28 24 56 0' }, 'line'];
const EYES = [['rect', { x: 150, y: 290, width: 84, height: 100, rx: 42 }, 'eye'], ['rect', { x: 278, y: 290, width: 84, height: 100, rx: 42 }, 'eye']];
const PUPILS = [['circle', { cx: 202, cy: 342, r: 23 }, 'ink'], ['circle', { cx: 330, cy: 342, r: 23 }, 'ink'], ['circle', { cx: 210, cy: 333, r: 7 }, 'eye'], ['circle', { cx: 338, cy: 333, r: 7 }, 'eye']];
const CLOSED = [['path', { d: 'M156 342q36 30 72 0' }, 'line'], ['path', { d: 'M284 342q36 30 72 0' }, 'line']];

const calm = matchMedia('(prefers-reduced-motion: reduce)'), mouse = matchMedia('(hover: hover) and (pointer: fine)');
const draw = (parts) => parts.map(([tag, props, color]) => svg(tag, { ...props, class: `logo-${color}` }));
/** image: address of an uploaded logo, otherwise the miner is drawn. size in px, CSS may set another one.
 *  mood: still (navigation, settings) | awake (blinks now and then and looks towards the mouse) | asleep (eyes closed, lamp off) */
export function logo({ image = '', size = 40, mood = 'still' } = {}) {
  const vars = { '--logo-size': `${size}px` };
  if (image) return h('img', { class: 'logo', src: image, alt: '', vars });
  const el = svg('svg', { class: `logo ${mood}`, viewBox: VIEW, 'aria-hidden': 'true', vars }, draw(HEAD),
    mood === 'asleep' ? draw(CLOSED) : svg('g', { class: 'logo-eyes' }, draw(EYES), svg('g', { class: 'logo-look' }, draw(PUPILS))), draw([SMILE]));
  if (mood === 'awake' && mouse.matches && !calm.matches) follow(el);
  return el;
}
/** The pupils follow the mouse until the logo is gone from the page. */
function follow(el) {
  let seen = false;
  const look = (e) => {
    if (el.isConnected) seen = true; else { if (seen) removeEventListener('pointermove', look); return; }
    const box = el.getBoundingClientRect(), x = e.clientX - (box.left + box.width / 2), y = e.clientY - (box.top + box.height * .65), far = Math.hypot(x, y) || 1, k = Math.min(1, far / 200);
    el.style.setProperty('--look-x', `${(k * ((x / far) * 15 - 10)).toFixed(1)}px`); el.style.setProperty('--look-y', `${(k * ((y / far) * 20 - 2)).toFixed(1)}px`); // at rest the pupils are 10 to the right of the middle
  };
  addEventListener('pointermove', look, { passive: true });
}

/** Browser tab: the uploaded logo or the miner in the given look, { color, variant }. */
export function showTabIcon(image, look) {
  const link = document.querySelector('link[rel=icon]');
  if (image) { link.href = image; return; }
  const colors = { ...logoColors(look), lamp: '#ffe38a', eye: '#fff' }, style = (color) => (color === 'line' ? `fill="none" stroke="${colors.ink}" stroke-width="15" stroke-linecap="round"` : `fill="${colors[color]}"`);
  const parts = [...HEAD, ...EYES, ...PUPILS, SMILE].map(([tag, props, color]) => `<${tag} ${Object.entries(props).map(([k, v]) => `${k}="${v}"`).join(' ')} ${style(color)}/>`).join('');
  link.href = `data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="${VIEW}">${parts}</svg>`)}`;
}
/** Before signing in only the type of /logo tells whether a logo was uploaded: those are always PNG. */
export const uploadedLogo = async () => { try { return (await fetch('/logo', { method: 'HEAD' })).headers.get('content-type')?.startsWith('image/png') ? '/logo' : ''; } catch { return ''; } };
