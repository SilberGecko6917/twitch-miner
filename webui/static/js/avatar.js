// Channel pictures: every channel has its own shape and color, plus a flame badge with its watch streak.
import { h, svg } from './dom.js';
import { t, dateTime } from './i18n.js';
import { ICONS } from '../vendor/icons.js';
import { shapePath, shapeOf, nameHash } from './shapes.js';

const FLAME = `${ICONS.local_fire_department[0].split('Z', 1)[0]}Z`; // only the outline, the inner flame is too small to see here
const MOST = 999;
/** Twitch counts a missed stream or has set a time at which the streak ends. */
export const inDanger = (streak) => Boolean(streak?.count && (streak.missed > 0 || streak.expires_at));
/** The streak as a sentence for tooltips: "Watch streak: 58 streams", in danger also until when. */
export function streakText(streak) {
  const count = t('common.streak.label', { count: streak.count });
  if (!inDanger(streak)) return count;
  if (streak.expires_at) return t('common.streak.until', { streak: count, until: dateTime(streak.expires_at * 1000) });
  return t('common.streak.danger', { streak: count });
}
const flame = () => svg('svg', { viewBox: '120 -900 720 860', 'aria-hidden': 'true' }, svg('path', { d: FLAME }));
const short = (count) => (count > MOST ? `${MOST}+` : count);
/** The same number for next to a name. Screen readers skip it, the badge on the avatar already says it. */
export const streakCount = (streak) => (streak?.count ? h('span', { class: `streak-count ${inDanger(streak) ? 'danger' : ''}`, title: streakText(streak), 'aria-hidden': 'true' }, flame(), short(streak.count)) : null);
/** Flame with the number of streams, null for 0 or unknown. Its size follows the avatar around it. */
export function streakBadge(streak) {
  if (!streak?.count) return null;
  const danger = inDanger(streak), text = streakText(streak);
  return h('span', { class: `streak-badge ${danger ? 'danger' : ''}`, role: 'img', title: text, 'aria-label': text },
    flame(), h('span', {}, short(streak.count)));
}

/** The address each channel shows right now. A new picture only takes its place when it is loaded, so nothing flickers. */
const shown = new Map();
function show(img, name, hash) {
  const address = hash ? `/avatar/${encodeURIComponent(name)}?v=${hash}` : null, before = shown.get(name);
  img.wanted = address;
  if (!address) { img.removeAttribute('href'); return; }
  if (!before || before === address) { shown.set(name, address); img.setAttribute('href', address); return; }
  img.setAttribute('href', before);
  const next = new Image();
  next.onload = () => { shown.set(name, address); if (img.wanted === address) img.setAttribute('href', address); };
  next.src = address;
}
let count = 0;
/** image: hash from /api/state, null shows the first letter. streak: object from /api/state for the flame badge.
 *  size: s 40, m 56, l 96, xl 144 px, CSS may set any other. Change it later with .set({ image, streak }). */
export function avatar(name, { image = null, streak = null, size = 's', shape = shapeOf(name) } = {}) {
  const id = `shape${++count}`, d = shapePath(shape), img = svg('image', { width: 100, height: 100, preserveAspectRatio: 'xMidYMid slice', 'clip-path': `url(#${id})` });
  const letter = svg('text', { x: 50, y: 52, 'text-anchor': 'middle', 'dominant-baseline': 'central' }); letter.textContent = name[0]?.toUpperCase() ?? '?';
  const el = h('span', { class: `avatar avatar-${size} hue-${nameHash(name) % 3}` },
    svg('svg', { viewBox: '0 0 100 100', 'aria-hidden': 'true' }, svg('defs', {}, svg('clipPath', { id }, svg('path', { d }))), svg('path', { d, class: 'bg' }), letter, img));
  let badge = '';
  el.set = (now) => {
    if ('image' in now) show(img, name, now.image);
    const key = JSON.stringify(now.streak ?? null);
    if (!('streak' in now) || key === badge) return;
    badge = key; el.querySelector('.streak-badge')?.remove(); el.append(streakBadge(now.streak) ?? '');
  };
  el.set({ image, streak });
  return el;
}
