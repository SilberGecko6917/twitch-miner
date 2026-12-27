// Alerts of this browser: shows new events as notifications while the panel is open in a tab, also in the background.
// The choice belongs to the device, so it lives in pref() and not in the settings of the miner.
import { api } from './dom.js';
import { t } from './i18n.js';
import { S } from './store.js';
import { eventName, say, USEFUL_EVENTS } from './labels.js';
import { pref } from './prefs.js';

const EVERY = 10000, SINGLE = 3; // ms between two questions (browsers stretch it to a minute in the background); more events than this at once become one notification
let last = null, busy = false; // number of the last event we know, null: not asked yet

export const isOn = () => pref('browserAlerts') === 'on';
/** The chosen events, in the order of the server */
export function chosenEvents() {
  let chosen; try { chosen = JSON.parse(pref('browserAlertEvents')); } catch { /* nothing chosen yet */ }
  return S.meta.events.filter((e) => (Array.isArray(chosen) ? chosen : USEFUL_EVENTS).includes(e));
}
export const chooseEvents = (events) => pref('browserAlertEvents', JSON.stringify(events));

/** Why it cannot work here: insecure (no HTTPS), unsupported, blocked (by the user or the browser), or '' */
export function obstacle() {
  if (!isSecureContext) return 'insecure';
  if (!('Notification' in window)) return 'unsupported';
  return Notification.permission === 'denied' ? 'blocked' : '';
}

/** Throws where the browser only allows notifications from a service worker, such as Chrome on Android. */
function show(title, body, tag) {
  const note = new Notification(title, { body, tag }); // the same tag in several tabs is shown only once
  note.onclick = () => { window.focus(); location.hash = 'log'; note.close(); };
}
export const showTest = () => show(S.saved.appearance.name, t('alerts.browser.test'), 'miner-test');

/** Asks for permission and switches on. Returns '' or why it did not work, 'dismissed' if the question was closed without an answer. */
export async function switchOn() {
  const problem = obstacle(); if (problem) return problem;
  const answer = await Notification.requestPermission();
  if (answer !== 'granted') return answer === 'denied' ? 'blocked' : 'dismissed';
  try { showTest(); } catch { return 'unsupported'; }
  last = null; pref('browserAlerts', 'on'); check();
  return '';
}
export const switchOff = () => pref('browserAlerts', '');

async function check() {
  if (busy || !S.meta || !isOn() || obstacle()) return;
  busy = true;
  try {
    const rows = await api(`events?after=${last ?? 0}`), first = last === null, chosen = chosenEvents();
    if (rows.length) last = rows.at(-1).id; else last ??= 0;
    const news = first || !isOn() ? [] : rows.filter((e) => chosen.includes(e.event)); // only what happens from now on
    if (news.length > SINGLE) show(S.saved.appearance.name, t('alerts.browser.many', { count: news.length }), `miner-${news.at(-1).id}`);
    else for (const e of news) show(eventName(e.event), say(e), `miner-${e.id}`);
  } catch { /* again next time */ } finally { busy = false; }
}
/** Call once at the start. */
export function watchEvents() { setInterval(check, EVERY); check(); }
