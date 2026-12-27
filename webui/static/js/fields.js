// Settings as list rows. Fields change S.draft and then keep themselves up to date without the page being built again.
import { h, get, put } from './dom.js';
import { num, t } from './i18n.js';
import { S, on, changed } from './store.js';
import { toggle, select, slider, segmented, icon } from './ui.js';

let count = 0;
/** Elements that follow every change. Those that are gone drop out by themselves. */
const tracked = new Set();
const syncAll = () => { for (const el of tracked) { if (el.isConnected) { el.seen = true; el.sync(); } else if (el.seen) tracked.delete(el); } };
on('draft', syncAll);
on('page', () => { for (const el of tracked) if (!el.isConnected) tracked.delete(el); }); // after changing the page also those that were never visible

/**
 * One setting as a row.
 * f: { key, label, hint, icon, type: 'bool'|'select'|'number'|'text' (default), options, unit, min, max, step, secret, placeholder, list, when: () => bool }
 * inherit: { value } for the own settings of a channel: empty means "like the default".
 * onchange(value): additional reaction to a change.
 */
export function field(base, f, { inherit, onchange } = {}) {
  const path = base ? `${base}.${f.key}` : f.key, id = `f${++count}`, value = () => get(S.draft, path);
  const set = (v) => { put(S.draft, path, v); delete S.errors[path]; onchange?.(v); changed(); };
  const aria = { id, 'aria-describedby': `${id}h` };
  let control, place = 'end', follow = () => {}, input;
  const number = (e) => (e.target.value === '' ? (inherit ? undefined : null) : Number(e.target.value));

  if (inherit && f.type === 'bool') {
    const group = segmented(f.label, [['', t(inherit.value ? 'common.field.defaultOn' : 'common.field.defaultOff')], ['true', t('common.field.on')], ['false', t('common.field.off')]], value() ?? '', (v) => set(v === '' ? undefined : v === 'true'));
    control = group; follow = () => group.set(value() ?? ''); place = 'wrap';
  } else if (f.type === 'bool') {
    control = toggle(value(), set, aria); input = control.firstChild; follow = () => { input.checked = Boolean(value()); };
  } else if (f.type === 'select') {
    const name = inherit && f.options.find((o) => o[0] === inherit.value)?.[1];
    control = select(inherit ? [['', t('common.field.defaultOption', { name })], ...f.options] : f.options, value() ?? '', (v) => set(v === '' && inherit ? undefined : v), aria);
    input = control.firstChild; follow = () => { input.value = value() ?? ''; }; place = 'wrap';
  } else if (f.type === 'number' && f.unit === '%' && !inherit) {
    control = slider(value() ?? f.min, set, { min: f.min, max: f.max, unit: '%', ...aria }); input = control.firstChild; place = 'below';
  } else {
    const secret = f.secret, stored = () => secret && value() === S.meta.secret;
    input = h('input', { ...aria, type: f.type === 'number' ? 'number' : secret ? 'password' : 'text', min: f.min, max: f.max, step: f.type === 'number' ? f.step ?? 1 : undefined, inputMode: f.type === 'number' ? 'decimal' : undefined,
      list: f.list, spellcheck: false, autocapitalize: 'off', autocomplete: secret ? 'new-password' : 'off', value: stored() ? '' : value() ?? '',
      placeholder: stored() ? t('common.field.stored') : inherit ? t('common.field.defaultValue', { value: typeof inherit.value === 'number' ? num(inherit.value) : inherit.value }) : f.placeholder ?? '',
      oninput: (e) => set(f.type === 'number' ? number(e) : secret ? e.target.value || (get(S.saved, path) === S.meta.secret ? S.meta.secret : '') : e.target.value) });
    follow = () => { if (!secret) input.value = value() ?? ''; };
    const unit = f.unit ?? '';
    control = h('span', { class: `field ${f.type === 'number' ? 'number' : 'wide'}` }, input, unit && h('span', { class: 'unit' }, unit));
    place = f.type === 'number' ? 'wrap' : 'below';
  }
  const error = h('span', { class: 'error-text', hidden: true });
  const el = h(f.type === 'bool' && !inherit ? 'label' : 'div', { class: `row setting at-${place} ${f.type === 'bool' && !inherit ? 'clickable' : ''}`, dataset: { path } },
    f.icon && h('span', { class: 'leading' }, icon(f.icon)),
    h('span', { class: 'content' }, h(f.type === 'bool' || !input ? 'span' : 'label', { class: 'title', htmlFor: input && f.type !== 'bool' ? id : undefined }, f.label), h('span', { class: 'text', id: `${id}h` }, f.hint, error)),
    h('span', { class: place === 'below' ? 'below' : 'trailing' }, control));
  el.sync = () => {
    el.hidden = f.when ? !f.when() : false;
    const problem = S.errors[path];
    error.hidden = !problem; error.textContent = problem ?? ''; input?.setAttribute('aria-invalid', String(Boolean(problem)));
    if (document.activeElement !== input || f.type === 'bool') follow();
  };
  tracked.add(el); el.sync();
  return el;
}
/** Any element that runs fn(el) with every change to the draft, e.g. for worked examples. */
export function track(el, fn) { el.sync = () => fn(el); tracked.add(el); fn(el); return el; }
