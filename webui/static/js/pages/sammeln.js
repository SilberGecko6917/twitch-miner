// Was gesammelt wird und welche Regeln über die zwei Plätze entscheiden.
import { h, same, svg, wenn } from '../dom.js';
import { S, geaendert } from '../zustand.js';
import { feld, lebendig } from '../felder.js';
import { T, SWITCH_FIELDS, CHAT_FIELD } from '../texte.js';
import { abschnitt, hinweis, icon, iconknopf, kanalpille, knopf, liste, schalter, zeile } from '../ui.js';
import { form, formflaeche, profilbild } from '../formen.js';

let neu = true;
addEventListener('hashchange', () => { neu = true; });
/** Rollt nach dem Öffnen zum Teil aus der Adresse, mit rest zu einer einzelnen Zeile (#sammeln/was/claim_drops). Nach dem Speichern nicht noch einmal. */
export function springe(teil, rest) {
  if (!neu) return;
  neu = false;
  if (teil) setTimeout(() => {
    const ziel = document.getElementById(`teil-${teil}`), el = rest && [...ziel?.querySelectorAll('[data-pfad], [data-regel]') ?? []].find((e) => e.dataset.regel === rest || e.dataset.pfad?.endsWith(rest));
    (el || ziel)?.scrollIntoView({ block: el ? 'center' : 'start' });
    if (el) { el.classList.add('gefunden'); el.querySelector('input')?.focus({ preventScroll: true }); }
  });
}

const ICONS = { follow_raid: 'groups', claim_drops: 'redeem', claim_moments: 'celebration', watch_streak: 'local_fire_department', community_goals: 'flag' };
const REGEL = { streak: 'STREAK', drops: 'DROPS', order: 'ORDER', subscribed: 'SUBSCRIBED' };
const name = (p) => T.priority[p][0];
const regelVon = (slot) => REGEL[slot.reason] ?? S.saved.priority.find((p) => p.startsWith('POINTS'));
/** Diese Regeln nehmen jeden Kanal, der live ist. Was darunter steht, kommt nie dran. */
const NIMMT_ALLES = ['ORDER', 'POINTS_ASCENDING', 'POINTS_DESCENDING'];
/** Regeln, die eine Einstellung unter „Was gesammelt wird“ brauchen */
const BRAUCHT = { STREAK: ['watch_streak', 'Watch-Streaks sichern'], DROPS: ['claim_drops', 'Drops sammeln'] };
/** Gelten die Regeln auf dem Bildschirm schon im Miner? Nur dann passen seine Plätze zu ihnen. */
const gilt = () => same(S.draft.priority, S.saved.priority) && S.state.applied_rev === S.state.saved_rev;

// --- Umsortieren --------------------------------------------------------------
const ruhig = matchMedia('(prefers-reduced-motion: reduce)');
const federn = (el, von) => { if (von && !ruhig.matches) el.animate([{ translate: `0 ${von}px` }, { translate: '0 0' }], { duration: 350, easing: 'cubic-bezier(.42, 1.67, .21, .9)' }); };
let aktiv, aus, ansage, zeilen = {};
/** Führt eine Änderung an den Listen aus und lässt alle Zeilen, die dabei wandern, an ihren neuen Ort gleiten. */
function wandern(tun, ausser) {
  const vorher = new Map(Object.values(zeilen).map((el) => [el, el.getBoundingClientRect().top]));
  tun();
  for (const [el, y] of vorher) if (el !== ausser) federn(el, y - el.getBoundingClientRect().top);
}
/** Übernimmt die Reihenfolge vom Bildschirm in den Entwurf. */
function uebernehmen(p) {
  S.draft.priority = [...aktiv.children].map((el) => el.dataset.regel); delete S.errors.priority;
  const i = S.draft.priority.indexOf(p);
  ansage.textContent = i < 0 ? `${name(p)} ist aus.` : `${name(p)} ist jetzt Regel ${i + 1} von ${S.draft.priority.length}.`;
  geaendert();
}
/** Der Nachbar wandert, nicht die Zeile selbst: So behält sie Fokus und Zeiger. */
const tausche = (el, by) => { const nachbar = by < 0 ? el.previousElementSibling : el.nextElementSibling; if (nachbar) wandern(() => (by < 0 ? el.after(nachbar) : el.before(nachbar)), el.classList.contains('zieht') ? el : null); return Boolean(nachbar); };
function schiebe(p, by, knopf) {
  let bewegt = false;
  for (let n = Math.abs(by); n > 0 && tausche(zeilen[p], by); n--) bewegt = true;
  if (!bewegt) return;
  uebernehmen(p);
  if (knopf?.disabled) zeilen[p].querySelector('.regel-knoepfe button:not(:disabled)')?.focus();
}
function umschalten(p, an) {
  const danach = [...aus.children].find((el) => S.meta.priorities.indexOf(el.dataset.regel) > S.meta.priorities.indexOf(p));
  wandern(() => (an ? aktiv.append(zeilen[p]) : aus.insertBefore(zeilen[p], danach ?? null)));
  uebernehmen(p);
  zeilen[p].querySelector('input').focus();
}
function ziehen(e, p) {
  if (e.button || !e.isPrimary) return;
  const griff = e.currentTarget, el = zeilen[p], oben = el.offsetTop, start = e.pageY, vorher = [...aktiv.children];
  e.preventDefault(); griff.focus(); griff.setPointerCapture(e.pointerId); el.classList.add('zieht');
  const bewegen = (ev) => {
    const soll = oben + ev.pageY - start, vor = el.previousElementSibling, nach = el.nextElementSibling;
    if (vor && soll < vor.offsetTop + vor.offsetHeight / 2) tausche(el, -1);
    else if (nach && soll + el.offsetHeight > nach.offsetTop + nach.offsetHeight / 2) tausche(el, 1);
    el.style.translate = `0 ${Math.max(-12, Math.min(aktiv.offsetHeight - el.offsetHeight + 12, soll)) - el.offsetTop}px`;
  };
  const ende = (ev) => {
    griff.removeEventListener('pointermove', bewegen); griff.removeEventListener('pointerup', ende); griff.removeEventListener('pointercancel', ende); removeEventListener('keydown', taste, true);
    const rest = parseFloat(el.style.translate.split(' ')[1]) || 0;
    el.style.translate = ''; el.classList.remove('zieht'); federn(el, rest);
    if (vorher.every((z, i) => z === aktiv.children[i])) return;
    if (ev.type === 'pointerup') uebernehmen(p); else wandern(() => aktiv.append(...vorher));
  };
  const taste = (ev) => { if (ev.key === 'Escape') { ev.preventDefault(); ende(ev); griff.focus(); } };
  griff.addEventListener('pointermove', bewegen); griff.addEventListener('pointerup', ende); griff.addEventListener('pointercancel', ende); addEventListener('keydown', taste, true);
}

// --- Vorrang --------------------------------------------------------------------
function regel(p) {
  const griff = h('button', { type: 'button', class: 'griff', title: 'Ziehen oder Pfeiltasten', onpointerdown: (e) => ziehen(e, p),
    onkeydown: (e) => { const n = S.draft.priority.length, by = { ArrowUp: -1, ArrowDown: 1, Home: -n, End: n }[e.key]; if (by) { e.preventDefault(); schiebe(p, by); } } }, icon('drag_indicator'));
  const hoch = iconknopf('arrow_upward', `${name(p)} nach oben`, { onclick: () => schiebe(p, -1, hoch) }), runter = iconknopf('arrow_downward', `${name(p)} nach unten`, { onclick: () => schiebe(p, 1, runter) });
  const nr = h('b'), lage = h('span', { class: 'regel-lage' }), an = schalter(true, (v) => umschalten(p, v), { 'aria-label': `Regel „${name(p)}“ benutzen` });
  const el = h('div', { class: 'zeile regel', role: 'listitem', dataset: { regel: p } },
    h('span', { class: 'vorn' }, griff, h('span', { class: 'regel-nr', 'aria-hidden': 'true' }, svg('svg', { viewBox: '0 0 100 100' }, svg('path', { d: form('keks9') })), nr)),
    h('span', { class: 'mitte' }, h('span', { class: 'titel' }, name(p)), h('span', { class: 'text' }, T.priority[p][1])), lage, h('span', { class: 'regel-knoepfe' }, hoch, runter), h('span', { class: 'hinten' }, an));
  return lebendig(el, () => {
    const i = S.draft.priority.indexOf(p), n = S.draft.priority.length;
    an.firstChild.checked = i >= 0; el.classList.toggle('ist-aus', i < 0);
    nr.textContent = i + 1; griff.setAttribute('aria-label', `${name(p)} verschieben, Regel ${i + 1} von ${n}`); hoch.disabled = i <= 0; runter.disabled = i === n - 1;
    zeigeLage(lage, p, i);
  });
}
/** Was die Regel gerade bewirkt, soweit es der Miner verrät. */
function zeigeLage(box, p, i) {
  const alle = S.draft.priority, slots = S.state.slots ?? [], decke = alle.findIndex((q) => NIMMT_ALLES.includes(q)), [schluessel, wort] = BRAUCHT[p] ?? [];
  const hier = i >= 0 && gilt() ? slots.filter((s) => regelVon(s) === p) : [];
  const text = i < 0 ? '' : decke >= 0 && i > decke ? `Wirkt nicht: „${name(alle[decke])}“ darüber nimmt schon jeden Kanal, der live ist.`
    : schluessel && !S.draft.defaults[schluessel] ? `Wirkt erst, wenn „${wort}“ an ist.` : !gilt() || !slots.length || hier.length ? ''
      : slots.length === 2 && slots.every((s) => alle.indexOf(regelVon(s)) < i) ? 'Kommt gerade nicht dran, beide Plätze sind belegt.' : 'Gerade passt kein Kanal.';
  box.parentElement?.classList.toggle('trifft', hier.length > 0);
  wenn(box, [text, hier.map((s) => [s.name, bild(s)])], () => (hier.length ? hier.map((s) => kanalpille(s.name, { bild: bild(s) })) : text));
}
const bild = (s) => Boolean(S.state.streamers?.find((c) => c.name === s.name)?.avatar);

let plaetze;
/** Die beiden Plätze, wie der Miner sie gerade vergeben hat. */
function zeigePlaetze() {
  const laeuft = S.state.status === 'running', slots = laeuft ? S.state.slots ?? [] : [], aktuell = gilt();
  wenn(plaetze, [laeuft, aktuell, slots.map((s) => [s.name, s.reason, bild(s)])], () => {
    const text = !laeuft ? 'Sobald der Miner läuft, siehst du hier, welche Regel die beiden Plätze vergibt.' : !aktuell ? 'So war es mit den bisherigen Regeln. Nach dem Speichern wählt der Miner neu.' : 'So hat der Miner gerade gewählt.';
    return [laeuft && h('div', { class: 'plaetze' }, [0, 1].map((i) => {
      const s = slots[i];
      return s ? h('div', { class: `platz t-${i ? 'tertiaer' : 'primaer'}` }, profilbild(s.name, { bild: bild(s), groesse: 'm' }), h('span', {}, h('b', { class: 'einzeilig' }, s.name), h('span', {}, `wegen „${name(regelVon(s) ?? 'ORDER')}“`)))
        : h('div', { class: 'platz frei' }, formflaeche('keks9', icon('hourglass_top'), 'klein'), h('span', {}, h('b', {}, 'Noch frei'), h('span', {}, 'Keine Regel hat einen Kanal gefunden.')));
    })), h('p', { class: 'leise' }, text)];
  });
}

function hinweise() {
  const d = S.draft, alle = d.priority, knapp = (text, fn) => knopf(text, { art: 'text', onclick: fn }), regelAn = (p) => knapp('Regel einschalten', () => umschalten(p, true)), an = (k) => knapp('Einschalten', () => { d.defaults[k] = true; geaendert(); });
  return [
    (S.errors.priority || !alle.length) && ['fehler', S.errors.priority ?? 'Mindestens eine Regel muss an sein, sonst schaut der Miner nichts.', !alle.length && regelAn('ORDER')],
    alle.length && !alle.some((p) => NIMMT_ALLES.includes(p)) && ['warnung', 'Ohne „Reihenfolge“ oder eine Punkte-Regel schaut der Miner nichts, wenn gerade keine der gewählten Regeln passt.', knapp('„Reihenfolge“ dazu', () => umschalten('ORDER', true))],
    d.defaults.watch_streak && !alle.includes('STREAK') && ['warnung', '„Watch-Streaks sichern“ ist an, wirkt aber erst mit der Regel „Watch-Streaks“.', regelAn('STREAK')],
    !d.defaults.watch_streak && alle.includes('STREAK') && ['warnung', 'Die Regel „Watch-Streaks“ wirkt nur, wenn „Watch-Streaks sichern“ an ist.', an('watch_streak')],
    !d.defaults.claim_drops && alle.includes('DROPS') && ['warnung', 'Die Regel „Drops“ wirkt nur, wenn „Drops sammeln“ an ist.', an('claim_drops')],
    d.defaults.claim_drops && !alle.includes('DROPS') && ['info', '„Drops sammeln“ ist an, aber ohne die Regel „Drops“ bekommen Kanäle mit laufender Aktion keinen Vorrang.', regelAn('DROPS')],
  ].filter(Boolean);
}
function vorrang() {
  zeilen = Object.fromEntries(S.meta.priorities.map((p) => [p, regel(p)]));
  aktiv = liste(S.draft.priority.map((p) => zeilen[p]), { klasse: 'regeln', role: 'list', 'aria-label': 'Regeln, wichtigste zuerst' });
  aus = liste(S.meta.priorities.filter((p) => !S.draft.priority.includes(p)).map((p) => zeilen[p]), { klasse: 'regeln', role: 'list', 'aria-label': 'Nicht benutzte Regeln' });
  ansage = h('span', { class: 'unsichtbar', role: 'status' }); plaetze = h('div', { class: 'plaetze-box' });
  return abschnitt('Wer Vorrang hat', 'Twitch zählt höchstens zwei Kanäle gleichzeitig. Der Miner geht die Regeln von oben nach unten durch, bis beide Plätze vergeben sind.', [
    lebendig(plaetze, zeigePlaetze), aktiv, ansage,
    lebendig(h('div', { class: 'regel-hinweise' }), (el) => { const alle = hinweise(); el.hidden = !alle.length; wenn(el, alle.map((a) => a[1]), () => alle.map(([ton, text, aktion]) => hinweis(text, { ton, aktion }))); }),
    lebendig(h('h3', { class: 'regel-aus' }, 'Nicht benutzt'), (el) => { el.hidden = S.draft.priority.length === S.meta.priorities.length; }), aus,
  ], { id: 'teil-vorrang' });
}

// --- Was gesammelt wird ---------------------------------------------------------
const was = () => abschnitt('Was gesammelt wird', 'Gilt für alle Kanäle ohne eigene Einstellungen.', liste([
  ...SWITCH_FIELDS.filter((f) => f.key !== 'make_predictions').map((f) => feld('defaults', { ...f, icon: ICONS[f.key] })),
  feld('', { key: 'claim_drops_startup', label: 'Offene Drops beim Start einlösen', hint: 'Prüft bei jedem Start das Inventar.', type: 'bool', icon: 'history' }),
  feld('defaults', { ...CHAT_FIELD(), icon: 'chat' }),
  zeile('Automatisch wetten', S.saved.defaults.make_predictions ? 'Ist an. Einsatz und Regeln stehen unter „Wetten“.' : 'Ist aus. Einschalten kannst du es unter „Wetten“.', { href: '#wetten', vorn: icon('casino'), hinten: icon('chevron_right') }),
]), { id: 'teil-was' });

export default {
  titel: 'Sammeln', icon: 'tune', intro: 'Was eingesammelt wird und wer Vorrang hat.',
  bauen: ({ teil, rest }) => { springe(teil, rest); return h('div', { class: 'sammeln-seite' }, vorrang(), was()); },
  stand() { zeigePlaetze(); for (const [p, el] of Object.entries(zeilen)) zeigeLage(el.querySelector('.regel-lage'), p, S.draft.priority.indexOf(p)); },
};
