// Languages: texts, plurals, numbers, dates. The texts live in locales/<language>/<area>.js, a key names area and entry: 'channels.add.button'.
import de from './locales/de/index.js';
import en from './locales/en/index.js';
import { pref } from './prefs.js';

const LOCALES = { de, en };
export const LANGUAGES = Object.keys(LOCALES);
let current, region; // 'de' and the exact tag for numbers and dates, e.g. 'de-AT'

/** Switches to a setting: 'auto' (language of the browser), 'de' or 'en'. Returns true if the language really changed. */
export function setLang(setting = 'auto') {
  const wanted = navigator.languages?.length ? navigator.languages : [navigator.language ?? 'en'], before = current;
  current = LOCALES[setting] ? setting : /^de\b/i.test(wanted[0]) ? 'de' : 'en';
  region = wanted.find((l) => l.toLowerCase().startsWith(current)) ?? { de: 'de-DE', en: 'en-GB' }[current];
  formats.clear(); document.documentElement.lang = current; pref('lang', LOCALES[setting] ? setting : '');
  return current !== before;
}
export const lang = () => current;
/** Tag for toLocaleString() and Intl. */
export const locale = () => region;

// --- Texts --------------------------------------------------------------------
const missing = new Set();
const find = (texts, key) => key.split('.').reduce((o, k) => o?.[k], texts);
function message(key) {
  const text = find(LOCALES[current], key);
  if (text !== undefined) return text;
  if (!missing.has(key)) { missing.add(key); console.warn(`Text is missing in "${current}": ${key}`); }
  return find(en, key) ?? key;
}
/** The text cut into pieces: strings and the values put in for {name}. Numbers are written the way the language does it. */
function pieces(key, params) {
  let text = message(key);
  if (typeof text === 'object') text = (params.count === 0 && text.zero) || (text[format('plural', () => new Intl.PluralRules(region)).select(params.count)] ?? text.other ?? key);
  return text.split(/\{(\w+)\}/).map((part, i) => { if (!(i % 2)) return part; const v = params[part] ?? `{${part}}`; return typeof v === 'number' ? num(v) : v; }).filter((p) => p !== '');
}
/** t('drops.title') or t('channels.count', { count: 3 }). Plurals are objects ({ one, other }, optionally zero) and look at `count`. */
export const t = (key, params = {}) => pieces(key, params).join('');
/** Like t(), but the values may be elements, e.g. a link in the middle of a sentence. Returns a list for h(). */
export const rich = (key, params = {}) => pieces(key, params);
/** Does this text exist? For names that Twitch or the miner may extend at any time. */
export const has = (key) => (find(LOCALES[current], key) ?? find(en, key)) !== undefined;

// --- Numbers ------------------------------------------------------------------
const formats = new Map();
function format(name, make) { if (!formats.has(name)) formats.set(name, make()); return formats.get(name); }
/** 1234.5 → 1.234,5 */
export const num = (n) => format('num', () => new Intl.NumberFormat(region)).format(n).replace('-', '−');
/** 20 → 20 % or 20%, as the language writes it */
export const percent = (n) => format('percent', () => new Intl.NumberFormat(region, { style: 'percent', maximumFractionDigits: 1 })).format(n / 100);
/** 5 → +5, -5 → −5 */
export const signed = (n) => (n > 0 ? '+' : n < 0 ? '−' : '') + num(Math.abs(n));
/** Rounded amount as the miner writes it: -1.23k → −1,23 Tsd. */
export const short = (text) => {
  const [, sign, digits, unit] = text.match(/^([+-]?)([\d.]+)([kMB]?)$/) ?? [];
  if (digits === undefined) return text;
  const n = digits.replace('.', format('point', () => new Intl.NumberFormat(region).formatToParts(1.5).find((p) => p.type === 'decimal').value));
  return `${sign.replace('-', '−')}${unit ? t(`common.short.${unit}`, { n }) : n}`;
};
export const listOf = (names) => format('list', () => new Intl.ListFormat(region)).format(names);

// --- Times --------------------------------------------------------------------
/** 93784 → 1 T 2 Std */
export function duration(seconds) {
  const m = Math.max(0, Math.floor(seconds / 60)), hours = Math.floor(m / 60), days = Math.floor(hours / 24);
  return days ? t('common.duration.days', { days, hours: hours % 24 }) : hours ? t('common.duration.hours', { hours, minutes: m % 60 }) : t('common.duration.minutes', { minutes: m });
}
/** Length of a drop: 45 Min, 2 Std, 1 Std 30 Min */
export const minutesText = (n) => (n >= 60 && n < 1440 && n % 60 === 0 ? t('common.duration.whole', { hours: n / 60 }) : duration(n * 60));
/** Unix seconds → gerade eben, vor 5 Min, gestern, 24.12.2026 */
export function ago(at, now = Date.now() / 1000) {
  const s = now - at;
  if (s < 60) return t('common.ago.now');
  if (s < 3600) return t('common.ago.minutes', { count: Math.floor(s / 60) });
  if (s < 86400) return t('common.ago.hours', { count: Math.floor(s / 3600) });
  if (s < 172800) return t('common.ago.yesterday');
  return s < 7 * 86400 ? t('common.ago.days', { count: Math.floor(s / 86400) }) : date(at * 1000, { day: '2-digit', month: '2-digit', year: 'numeric' });
}
export const date = (d, options = { day: '2-digit', month: '2-digit' }) => new Date(d).toLocaleDateString(region, options);
export const time = (d, options = { hour: '2-digit', minute: '2-digit' }) => new Date(d).toLocaleTimeString(region, options);
export const dateTime = (d, options = { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) => new Date(d).toLocaleString(region, options);
/** 2026-12-24 in local time, for file names and as a key for days */
export const dayKey = (d = new Date()) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

setLang(pref('lang') || 'auto'); // the language of the last visit until the server has answered
