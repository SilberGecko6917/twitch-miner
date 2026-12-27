// Kleine Helfer: Elemente bauen, mit dem Server reden, Zahlen und Zeiten schreiben.
export const nf = new Intl.NumberFormat('de-DE');
const kurz = new Intl.NumberFormat('de-DE', { notation: 'compact', maximumFractionDigits: 1 });
export const kompakt = (n) => kurz.format(n);
export const signed = (n) => (n > 0 ? '+' : n < 0 ? '−' : '') + nf.format(Math.abs(n));
export const clone = (v) => structuredClone(v);
/** Gleicher Inhalt? Die Reihenfolge der Schlüssel spielt keine Rolle (der Server sortiert sie anders). */
export const same = (a, b) => {
  if (Object.is(a, b)) return true;
  if (!a || !b || typeof a !== 'object' || typeof b !== 'object' || Array.isArray(a) !== Array.isArray(b)) return false;
  const k = Object.keys(a);
  return k.length === Object.keys(b).length && k.every((x) => Object.hasOwn(b, x) && same(a[x], b[x]));
};

/** h('div', { class: 'a', onclick: fn, dataset: { x: 1 }, vars: { '--w': '3px' } }, ...Kinder). null/false werden ausgelassen.
 *  Nie ein style-Attribut setzen (die CSP verbietet es), dafür gibt es `vars` und CSS-Klassen. */
export function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  setze(el, props); el.append(...glatt(children));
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
  el.append(...glatt(children));
  return el;
}
const glatt = (list) => list.flat(9).filter((c) => c !== null && c !== undefined && c !== false);
function setze(el, props) {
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
/** Ersetzt den Inhalt nur, wenn sich `key` geändert hat. So bleiben Fokus, Scrollposition und Animationen erhalten. */
export function wenn(box, key, bauen) {
  const k = JSON.stringify(key);
  if (!box || box.dataset.key === k) return false;
  box.dataset.key = k; box.replaceChildren(...glatt([bauen()]));
  return true;
}

/** Gruppiert eine Liste: { Schlüssel: [Einträge] }, in der Reihenfolge des ersten Auftretens */
export function gruppiert(list, fn) { const out = Object.create(null); for (const x of list) (out[fn(x)] ??= []).push(x); return out; }

export const get = (o, path) => path.split('.').reduce((a, k) => a?.[k], o);
export function put(o, path, value) {
  const keys = path.split('.'), last = keys.pop();
  let at = o;
  for (const k of keys) at = at[k] ??= {};
  if (value === undefined) delete at[last]; else at[last] = value;
}

let abgemeldet = () => {};
export const beiAbmeldung = (fn) => { abgemeldet = fn; };
export async function api(path, method = 'GET', body) {
  const res = await fetch(`/api/${path}`, {
    method, headers: { 'X-Miner-UI': '1', ...(body ? { 'Content-Type': 'application/json' } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401) { abgemeldet(); throw Object.assign(new Error('Bitte anmelden.'), { status: 401 }); }
  if (!res.ok) throw Object.assign(new Error(data.error || 'Das hat nicht geklappt.'), { status: res.status, data });
  return data;
}

/** 93784 → „1 T 2 Std“ */
export const dauer = (sekunden) => {
  const m = Math.max(0, Math.floor(sekunden / 60)), hr = Math.floor(m / 60), d = Math.floor(hr / 24);
  return d ? `${d} T ${hr % 24} Std` : hr ? `${hr} Std ${m % 60} Min` : `${m} Min`;
};
/** Unix-Sekunden → „gerade eben“, „vor 5 Min“, „gestern“, „24.12.“ */
export function vorZeit(t, jetzt = Date.now() / 1000) {
  const s = jetzt - t;
  if (s < 60) return 'gerade eben';
  if (s < 3600) return `vor ${Math.floor(s / 60)} Min`;
  if (s < 86400) return `vor ${Math.floor(s / 3600)} Std`;
  if (s < 172800) return 'gestern';
  return s < 7 * 86400 ? `vor ${Math.floor(s / 86400)} Tagen` : new Date(t * 1000).toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' });
}
export const datum = (d, o = { day: '2-digit', month: '2-digit' }) => new Date(d).toLocaleDateString('de-DE', o);
export const stempel = () => new Date().toLocaleDateString('sv-SE');
export function download(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  h('a', { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}
