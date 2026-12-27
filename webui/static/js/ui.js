// Components of Material 3 Expressive. Looks: css/components.css. Pages never rebuild any of these themselves.
import { h, svg } from './dom.js';
import { percent, t } from './i18n.js';
import { ICONS } from '../vendor/icons.js';
import { iconShape } from './shapes.js';
import { avatar } from './avatar.js';

export function icon(name, { filled = false, class: cls = '' } = {}) {
  const [line, solid] = ICONS[name] ?? ICONS.help;
  return svg('svg', { viewBox: '0 -960 960 960', class: `icon ${cls}`, 'aria-hidden': 'true' }, svg('path', { d: filled ? solid ?? line : line }));
}
/** Button. kind: filled | tonal | outlined | text | danger. size: xs | s | m | l. With href it becomes a link. */
export function button(text, { icon: i, kind = 'tonal', size = 's', class: cls = '', ...rest } = {}) {
  return h(rest.href ? 'a' : 'button', { ...(rest.href ? {} : { type: 'button' }), ...rest, class: `btn btn-${kind} btn-${size} ${cls}` }, i && icon(i), h('span', {}, text));
}
/** Round button with only an icon. The text is required: tooltip and name for screen readers. pressed: true/false turns it into a toggle. */
export function iconButton(i, text, { kind = 'text', size = 's', class: cls = '', pressed, ...rest } = {}) {
  return h(rest.href ? 'a' : 'button', { ...(rest.href ? {} : { type: 'button' }), title: text, 'aria-label': text, 'aria-pressed': pressed === undefined ? undefined : String(pressed), ...rest, class: `btn icon-only btn-${kind} btn-${size} ${cls}` }, icon(i, { filled: pressed }));
}
/** Connected button group (one choice), e.g. for periods. options: [[value, text, icon?], …]. Change it from outside with .set(value). */
export function segmented(name, options, value, onpick, { class: cls = '' } = {}) {
  const el = h('div', { class: `segmented ${cls}`, role: 'radiogroup', 'aria-label': name });
  const set = (v) => { for (const b of el.children) { const on = b.dataset.value === String(v); b.setAttribute('aria-checked', String(on)); b.tabIndex = on ? 0 : -1; } };
  el.append(...options.map(([v, text, i]) => h('button', { type: 'button', role: 'radio', dataset: { value: v }, onclick: () => { set(v); onpick(v); } }, i && icon(i), h('span', {}, text))));
  el.addEventListener('keydown', (e) => {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (!step) return;
    e.preventDefault(); const all = [...el.children], target = all[(all.indexOf(document.activeElement) + step + all.length) % all.length]; target.focus(); target.click();
  });
  set(value); el.set = set;
  return el;
}
/** Filter chip (on/off) or, with onremove, a chip with a cross. */
export const chip = (text, { on, icon: i, onclick, onremove, class: cls = '', ...rest } = {}) => (onremove
  ? h('span', { class: `chip removable ${cls}`, ...rest }, i && icon(i), h('span', {}, text), h('button', { type: 'button', 'aria-label': t('common.action.removeItem', { item: text }), title: t('common.action.remove'), onclick: onremove }, icon('close')))
  : h('button', { type: 'button', class: `chip ${cls}`, 'aria-pressed': on === undefined ? undefined : String(on), onclick, ...rest }, h('span', { class: 'chip-icon' }, icon(on ? 'check' : i ?? 'check')), h('span', {}, text)));
/** Small label. tone: good | warning | error | live | primary | quiet */
export const tag = (text, tone = 'quiet', i) => h('span', { class: `tag tag-${tone}` }, i && icon(i, { filled: true }), text);

/** Channel as a pill with its avatar, with href as a link. */
export const channelPill = (name, { image = null, streak, href } = {}) => h(href ? 'a' : 'span', { class: 'channel-pill', href }, avatar(name, { image, streak }), h('span', {}, name));

/** Switch (the word itself is reserved in JavaScript). */
export function toggle(on, onchange, props = {}) {
  const el = h('input', { type: 'checkbox', role: 'switch', checked: Boolean(on), onchange: (e) => onchange(e.target.checked), ...props });
  return h('span', { class: 'switch' }, el, h('span', { class: 'track', 'aria-hidden': 'true' }, h('span', { class: 'thumb' }, icon('check'))));
}
/** Drop-down. options: [[value, text], …] */
export function select(options, value, onpick, props = {}) {
  const el = h('select', { ...props, onchange: (e) => onpick(e.target.value) }, options.map(([v, text]) => h('option', { value: v }, text)));
  el.value = value ?? '';
  return h('span', { class: 'select' }, el, icon('expand_more'));
}
/** Slider of M3 Expressive with its number next to it. */
export function slider(value, onchange, { min = 0, max = 100, step = 1, unit = '', ...props } = {}) {
  const out = h('output', { class: 'slider-value' }), el = h('input', { type: 'range', min, max, step, value, ...props });
  const show = () => { el.style.setProperty('--value', (el.value - min) / (max - min)); out.textContent = unit === '%' ? percent(el.value) : `${el.value}${unit ? ` ${unit}` : ''}`; };
  el.addEventListener('input', () => { show(); onchange(Number(el.value)); }); show();
  return h('span', { class: 'slider' }, el, out);
}
export const searchField = (text, value, oninput) => h('label', { class: 'search' }, icon('search'), h('input', { type: 'search', placeholder: text, 'aria-label': text, value, spellcheck: false, autocapitalize: 'off', oninput: (e) => oninput(e.target.value) }));

/** Section: heading, explanation and content. actions sit to the right of the heading. */
export const section = (title, text, content, { actions, class: cls = '', id } = {}) => h('section', { class: `section ${cls}`, id },
  (title || actions) && h('header', {}, h('div', { class: 'head' }, title && h('h2', {}, title), text && h('p', {}, text)), actions && h('div', { class: 'actions' }, actions)), content);
/** Card. tone: '' | high | primary | secondary | tertiary | outlined */
export const card = (content, { tone = '', class: cls = '', ...rest } = {}) => h('div', { class: `card ${tone && `tone-${tone}`} ${cls}`, ...rest }, content);
/** Connected list like in the Android settings: rows with a 2px seam, round outside, square inside. */
export const list = (rows, { class: cls = '', ...rest } = {}) => h('div', { class: `list ${cls}`, ...rest }, rows);
/** Row of a list. leading/trailing: elements; below: an element in full width underneath. With onclick/href the whole row can be clicked. */
export function row(title, text, { leading, trailing, below, class: cls = '', ...rest } = {}) {
  const clickable = rest.onclick || rest.href;
  return h(rest.href ? 'a' : clickable ? 'button' : 'div', { ...(clickable && !rest.href ? { type: 'button' } : {}), ...rest, class: `row ${clickable ? 'clickable' : ''} ${cls}` },
    leading && h('span', { class: 'leading' }, leading), h('span', { class: 'content' }, h('span', { class: 'title' }, title), text && h('span', { class: 'text' }, text)), trailing && h('span', { class: 'trailing' }, trailing), below && h('span', { class: 'below' }, below));
}
/** Notice. tone: info | warning | error | good */
export const notice = (text, { tone = 'info', action } = {}) => h('div', { class: `notice notice-${tone}`, role: tone === 'error' ? 'alert' : undefined }, icon({ info: 'info', warning: 'warning', error: 'error', good: 'check' }[tone], { filled: true }), h('div', {}, text), action);
/** Empty view: a shape with an icon, one sentence about what will appear here, optionally a button. */
export const empty = (i, title, text, action, shape = 'cookie9') => h('div', { class: 'empty' }, iconShape(shape, icon(i, { filled: true })), h('h3', {}, title), text && h('p', {}, text), action);

// --- Windows ------------------------------------------------------------------
/** Opens a window. A click next to it closes it, but only if it started there too: not while selecting text and not on its own padding. */
function open(box) {
  const outside = (e) => { const r = box.getBoundingClientRect(); return e.target === box && (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom); };
  let started = false;
  box.addEventListener('pointerdown', (e) => { started = outside(e); });
  box.addEventListener('click', (e) => { if (started && outside(e) && box.dispatchEvent(new Event('cancel', { cancelable: true }))) box.close(); started = false; });
  box.addEventListener('close', () => box.remove());
  document.body.append(box); box.showModal();
  return box;
}
/** Asks a question. Resolves to true or false. */
export const ask = (title, text, yes, { danger = false, icon: i } = {}) => new Promise((ok) => {
  const box = h('dialog', { class: 'dialog', 'aria-label': title }, i && icon(i, { class: 'dialog-icon' }), h('h2', {}, title), h('p', {}, text),
    h('div', { class: 'dialog-actions' }, button(t('common.action.cancel'), { kind: 'text', onclick: () => box.close('') }), button(yes, { kind: danger ? 'danger' : 'filled', onclick: () => box.close('yes') })));
  box.addEventListener('close', () => ok(box.returnValue === 'yes'));
  open(box);
});
/** Window with inputs. If `send` throws, it stays open and shows the error. */
export function formDialog(title, text, fields, action, send, { danger = false } = {}) {
  const error = h('p', { class: 'error-text', role: 'alert' }), submit = h('button', { class: `btn btn-${danger ? 'danger' : 'filled'} btn-s` }, h('span', {}, action));
  const box = h('dialog', { class: 'dialog', 'aria-label': title }, h('form', { onsubmit: async (e) => {
    e.preventDefault(); error.textContent = ''; submit.disabled = true;
    try { await send(e.target.elements); box.close(); } catch (err) { error.textContent = err.message; } finally { submit.disabled = false; }
  } }, h('h2', {}, title), text && h('p', {}, text), fields, error, h('div', { class: 'dialog-actions' }, button(t('common.action.cancel'), { kind: 'text', onclick: () => box.close() }), submit)));
  return open(box);
}
export const passwordField = (name, text, autocomplete = 'current-password') => h('label', { class: 'field wide' }, h('span', {}, text), h('input', { name, type: 'password', autocomplete, required: true, minLength: autocomplete === 'new-password' ? 10 : 0 }));
/** Sheet from the bottom (phone) or from the right (from 840px). build(close) returns the content. Returns { box, close }. */
export function sheet(title, build, { class: cls = '', onclose } = {}) {
  const close = () => { if (!box.open || box.classList.contains('closing')) return; box.classList.add('closing'); setTimeout(() => box.close(), 200); };
  const box = h('dialog', { class: `sheet ${cls}`, 'aria-label': title, oncancel: (e) => { e.preventDefault(); close(); } },
    h('div', { class: 'sheet-head' }, h('h2', {}, title), iconButton('close', t('common.action.close'), { onclick: close })), h('div', { class: 'sheet-body' }, build(close)));
  if (onclose) box.addEventListener('close', onclose);
  open(box);
  return { box, close };
}
/** Menu at a button. entries: [{ text, icon, onclick, danger, href } | null (divider), …] */
export function menu(anchor, entries) {
  const box = h('div', { class: 'menu', popover: 'auto', role: 'menu' }, entries.map((e) => (e ? h(e.href ? 'a' : 'button', { ...(e.href ? { href: e.href, target: '_blank', rel: 'noreferrer' } : { type: 'button' }), role: 'menuitem', class: e.danger ? 'danger' : '', onclick: () => { close(); e.onclick?.(); } }, e.icon && icon(e.icon), h('span', {}, e.text)) : h('hr'))));
  // Browsers without popover (before Safari 17): the same list as an ordinary element that closes itself
  const plain = !box.showPopover, outside = (e) => { if (!box.contains(e.target)) gone(); };
  const gone = () => { box.remove(); anchor.setAttribute('aria-expanded', 'false'); removeEventListener('pointerdown', outside, true); };
  const close = () => (plain ? gone() : box.hidePopover());
  (plain && anchor.closest('dialog') || document.body).append(box); box.addEventListener('toggle', (e) => { if (e.newState === 'closed') gone(); });
  box.addEventListener('keydown', (e) => {
    if (plain && e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); gone(); return anchor.focus(); }
    const by = { ArrowDown: 1, ArrowUp: -1 }[e.key]; if (!by) return;
    e.preventDefault(); const all = [...box.querySelectorAll('[role=menuitem]')]; all[(all.indexOf(document.activeElement) + by + all.length) % all.length].focus();
  });
  if (plain) { box.classList.add('open'); addEventListener('pointerdown', outside, true); } else box.showPopover();
  anchor.setAttribute('aria-expanded', 'true');
  const a = anchor.getBoundingClientRect(), b = box.getBoundingClientRect(), below = a.bottom + 4 + b.height < innerHeight;
  box.style.left = `${Math.max(8, Math.min(a.right - b.width, innerWidth - b.width - 8))}px`; box.style.top = `${below ? a.bottom + 4 : Math.max(8, a.top - b.height - 4)}px`;
  box.querySelector('[role=menuitem]')?.focus();
}
let timer;
/** Short message at the bottom. action: { text, onclick }, ms: how long it stays, for longer texts */
export function toast(text, action, ms = action ? 8000 : 4500) {
  const el = document.getElementById('toast');
  el.replaceChildren(h('span', {}, text), ...(action ? [button(action.text, { kind: 'text', onclick: () => { el.classList.remove('shown'); action.onclick(); } })] : []));
  el.classList.add('shown'); clearTimeout(timer); timer = setTimeout(() => el.classList.remove('shown'), ms);
}
