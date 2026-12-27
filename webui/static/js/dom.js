// Small helpers: build elements, talk to the server.
import { lang, t } from './i18n.js';

export const clone = (v) => structuredClone(v);
/** Same content? The order of keys does not matter (the server sorts them differently). */
export const same = (a, b) => {
  if (Object.is(a, b)) return true;
  if (!a || !b || typeof a !== 'object' || typeof b !== 'object' || Array.isArray(a) !== Array.isArray(b)) return false;
  const keys = Object.keys(a);
  return keys.length === Object.keys(b).length && keys.every((k) => Object.hasOwn(b, k) && same(a[k], b[k]));
};

/** h('div', { class: 'a', onclick: fn, dataset: { x: 1 }, vars: { '--w': '3px' } }, ...children). null and false are left out.
 *  Never set a style attribute (the CSP forbids it), use `vars` and CSS classes instead. */
export function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  assign(el, props); el.append(...flat(children));
  return el;
}
export function svg(tag, props = {}, ...children) {
  const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(props ?? {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'vars') for (const [n, w] of Object.entries(v)) el.style.setProperty(n, w);
    else el.setAttribute(k, v === true ? '' : v);
  }
  el.append(...flat(children));
  return el;
}
const flat = (list) => list.flat(9).filter((c) => c !== null && c !== undefined && c !== false);
function assign(el, props) {
  for (const [k, v] of Object.entries(props ?? {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'class') el.className = Array.isArray(v) ? v.filter(Boolean).join(' ') : v;
    else if (k === 'dataset') Object.assign(el.dataset, v);
    else if (k === 'vars') for (const [n, w] of Object.entries(v)) el.style.setProperty(n, w);
    else if (k in el && !['list', 'form', 'popovertarget'].includes(k)) el[k] = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
}
/** Replaces the content only when `key` has changed. Focus, scroll position and animations survive that way. */
export function patch(box, key, build) {
  const k = JSON.stringify(key);
  if (!box || box.dataset.key === k) return false;
  box.dataset.key = k; box.replaceChildren(...flat([build()]));
  return true;
}

/** Groups a list: { key: [entries] }, in the order the keys first appear */
export function groupBy(list, fn) { const out = Object.create(null); for (const x of list) (out[fn(x)] ??= []).push(x); return out; }

export const get = (o, path) => path.split('.').reduce((a, k) => a?.[k], o);
export function put(o, path, value) {
  const keys = path.split('.'), last = keys.pop();
  let at = o;
  for (const k of keys) at = at[k] ??= {};
  if (value === undefined) delete at[last]; else at[last] = value;
}

let signedOut = () => {};
export const onSignedOut = (fn) => { signedOut = fn; };
/** Asks the server. Error texts come back in the language of the panel. */
export async function api(path, method = 'GET', body) {
  const res = await fetch(`/api/${path}`, {
    method, headers: { 'X-Miner-UI': '1', 'X-Miner-Lang': lang(), ...(body ? { 'Content-Type': 'application/json' } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401) { signedOut(); throw Object.assign(new Error(t('common.error.signIn')), { status: 401 }); }
  if (!res.ok) throw Object.assign(new Error(data.error || t('common.error.failed')), { status: res.status, data });
  return data;
}

export function download(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  h('a', { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}
