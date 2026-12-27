// Meldungen: sechs Dienste. Links die Liste, rechts Zugang, Test und Ereignisse des gewählten.
import { h, api, nf, wenn } from '../dom.js';
import { S, geaendert } from '../zustand.js';
import { icon, knopf, chip, gruppe, abschnitt, liste, zeile, hinweis, etikett, karte } from '../ui.js';
import { feld, lebendig } from '../felder.js';
import { formflaeche } from '../formen.js';
import { T, SERVICES, USEFUL } from '../texte.js';
import { bereiche, ereignisgruppen } from './system.js';

const link = (href, text) => h('a', { href, target: '_blank', rel: 'noreferrer' }, text);
const code = (text) => h('code', {}, text);
/** Icon, ein Satz für die Liste und der Weg zu den Zugangsdaten. */
const DIENSTE = {
  telegram: ['send', 'Nachricht von deinem eigenen Bot', () => [
    ['Schreib in Telegram ', link('https://t.me/BotFather', '@BotFather'), ' an, sende ', code('/newbot'), ' und folge den Fragen. Am Ende bekommst du das Bot-Token.'],
    ['Öffne deinen neuen Bot und schick ihm irgendeine Nachricht. Vorher darf er dir nicht schreiben.'],
    ['Schreib ', link('https://t.me/userinfobot', '@userinfobot'), ' an. Er antwortet mit deiner Chat-ID. Für einen Kanal fügst du den Bot dort hinzu und trägst ', code('@kanalname'), ' ein.']]],
  discord: ['chat', 'In einen Kanal auf deinem Server', () => [
    ['Öffne in Discord die Servereinstellungen und dort „Integrationen“, dann „Webhooks“. Du brauchst dafür einen eigenen Server oder das Recht „Webhooks verwalten“.'],
    ['Leg einen neuen Webhook an und wähle den Kanal, in dem die Nachrichten stehen sollen.'],
    ['Klick auf „Webhook-URL kopieren“ und füge sie hier ein.']]],
  pushover: ['notifications', 'Push aufs Handy über die Pushover-App', () => [
    ['Leg auf ', link('https://pushover.net/', 'pushover.net'), ' ein Konto an und installiere die App auf dem Handy. Nach dem Probemonat kostet sie einmalig etwas.'],
    ['Der User Key steht nach der Anmeldung auf der Startseite.'],
    ['Leg unter ', link('https://pushover.net/apps/build', 'pushover.net/apps/build'), ' eine Anwendung an. Dort steht danach das API-Token.']]],
  gotify: ['campaign', 'Push über deinen eigenen Gotify-Server', () => [
    ['Öffne deinen Gotify-Server, geh auf „Apps“ und leg eine neue Anwendung an.'],
    ['Kopiere ihr Token und setz die Adresse so zusammen: ', code('https://dein-server/message?token=DEIN_TOKEN')]]],
  matrix: ['groups', 'In einen Matrix-Raum', () => [
    ['Leg für den Miner am besten ein eigenes Matrix-Konto an, lade es in den Raum ein und nimm die Einladung mit ihm an.'],
    ['Der Server ist der Teil hinter dem Doppelpunkt im Benutzernamen, zum Beispiel ', code('matrix.org'), '.'],
    ['Die Raum-ID beginnt mit einem Ausrufezeichen. In Element steht sie in den Raumeinstellungen unter „Erweitert“.']]],
  webhook: ['webhook', 'Für eigene Skripte und Automationen', () => [
    ['Der Miner ruft deine Adresse bei jedem Ereignis auf und hängt Ereignis und Text an: ', code('?event_name=DROP_CLAIM&message=…')],
    ['Home Assistant, n8n und ähnliche Programme geben dir so eine Adresse, wenn du dort einen Webhook als Auslöser anlegst.']]],
};
const an = (key) => S.draft.notifications[key].enabled;
const zugangFehlt = (key) => SERVICES.find((s) => s[0] === key)[2].some((f) => f.secret && !S.draft.notifications[key][f.key]);

/** Eingeschaltete zuerst. Zählt, was gespeichert ist: Beim Umschalten soll die Liste nicht umspringen. */
const eintraege = () => [...SERVICES].sort((a, b) => S.saved.notifications[b[0]].enabled - S.saved.notifications[a[0]].enabled).map(([key, titel]) => ({
  key, titel, text: DIENSTE[key][1], icon: DIENSTE[key][0],
  lebt: (z) => {
    const { enabled, events } = S.draft.notifications[key]; z.classList.toggle('an', enabled);
    z.querySelector('.text').textContent = enabled ? events.length === 1 ? 'Meldet 1 Ereignis' : `Meldet ${events.length || 'keine'} Ereignisse` : DIENSTE[key][1];
    const marken = z.querySelector('.marken'); let m = marken.querySelector('.e-gut');
    if (enabled && !m && !marken.children.length) marken.append(etikett('An', 'gut')); else if (!enabled) m?.remove();
  },
}));

function dienst(key) {
  const [, name, felder] = SERVICES.find((s) => s[0] === key), base = `notifications.${key}`, werte = () => S.draft.notifications[key];
  const ergebnis = h('span', { role: 'status' }, 'Geht auch schon vor dem Speichern.');
  const test = knopf('Test senden', { icon: 'send', onclick: async () => {
    const text = test.lastChild; test.disabled = true; text.textContent = 'Wird gesendet';
    try { await api(`notify/${key}/test`, 'POST', werte()); ergebnis.textContent = `Gesendet. Schau nach, ob die Nachricht bei ${name} angekommen ist.`; ergebnis.className = ''; } catch (e) {
      ergebnis.textContent = e.message; ergebnis.className = 'fehlertext';
      if (e.data?.fields) { S.errors = { ...S.errors, ...e.data.fields }; geaendert(); document.querySelector('.bereich [aria-invalid=true]')?.focus(); }
    }
    test.disabled = false; text.textContent = 'Test senden';
  } });
  const anleitung = h('details', { class: 'anleitung', open: zugangFehlt(key) }, h('summary', {}, icon('help'), h('span', {}, `So richtest du ${name} ein`), icon('expand_more', { klasse: 'pfeil' })), h('ol', {}, DIENSTE[key][2]().map((schritt) => h('li', {}, h('span', {}, schritt)))));

  // Ereignisse
  const setze = (events) => { werte().events = S.meta.events.filter((e) => events.includes(e)); delete S.errors[`${base}.events`]; geaendert(); };
  const chips = ereignisgruppen().map(([titel, i, farbe, events]) => zeile(titel, null, { klasse: `ereignisse f-${farbe}`, vorn: icon(i, { voll: true }), unten: h('span', { class: 'chips', role: 'group', 'aria-label': titel },
    events.map((e) => lebendig(chip(T.event[e] ?? e, { an: false, onclick: () => setze(werte().events.includes(e) ? werte().events.filter((x) => x !== e) : [...werte().events, e]) }), (c) => c.setAttribute('aria-pressed', String(werte().events.includes(e)))))) }));
  const zahl = h('span', {}), flut = h('div', { class: 'flut' }), VORLAGEN = { wichtig: USEFUL, alle: S.meta.events, keine: [] };
  const vorlage = lebendig(gruppe('Schnellauswahl', [['wichtig', 'Nur Wichtiges'], ['alle', 'Alle'], ['keine', 'Keine']], '', (v) => setze(VORLAGEN[v])), (g) => {
    const { events } = werte(), passt = Object.keys(VORLAGEN).find((k) => VORLAGEN[k].length === events.length && VORLAGEN[k].every((e) => events.includes(e)));
    g.setze(passt ?? ''); if (!passt) g.firstChild.tabIndex = 0; // eigene Auswahl: nichts markiert, aber mit der Tastatur erreichbar
  });
  const ereignisse = lebendig(abschnitt('Ereignisse', zahl, [liste(chips), flut], { aktionen: vorlage }), () => {
    const { events } = werte(), total = S.state.total ?? S.state.streamers?.length ?? 0;
    zahl.textContent = events.length ? `Bei ${events.length} von ${S.meta.events.length} Ereignissen kommt eine Nachricht.` : 'Ohne Auswahl kommt keine Nachricht.';
    const live = events.some((e) => /^STREAMER_/.test(e)), punkte = events.some((e) => /_WATCH$|BONUS|_CLAIM$/.test(e) && !/DROP|MOMENT/.test(e));
    wenn(flut, total > 50 && [live, punkte], () => (total > 50 && (live || punkte) ? hinweis(live
      ? `Bei ${nf.format(total)} Kanälen kommen „Kanal geht live“ und „Kanal geht offline“ sehr oft, bei jedem Neustart außerdem einmal für jeden Kanal.`
      : 'Punkte und Boni fallen alle paar Minuten an. Das ergibt sehr viele Nachrichten.', { ton: 'warnung' }) : []));
  });
  const vorab = lebendig(h('p', { class: 'leise vorab' }, 'Schalte den Dienst ein, dann kannst du die Zugangsdaten eintragen und testen.'), (el) => { el.hidden = an(key); });
  const rest = lebendig(h('div', { class: 'stapel' }, abschnitt('Zugang', null, liste([...felder.map((f) => feld(base, f)), zeile('Zugang prüfen', ergebnis, { klasse: 'a-umbruch', hinten: test })])), ereignisse), (el) => { el.hidden = !an(key); });
  return [h('div', { class: 'stapel eng' }, liste(feld(base, { key: 'enabled', label: `Über ${name} melden`, hint: DIENSTE[key][1], type: 'bool' }), { klasse: 'hauptschalter' }), anleitung, vorab), rest];
}

/** Solange kein Dienst an ist: womit man am besten anfängt. */
const empfehlung = () => karte([formflaeche('sonne', icon('notifications', { voll: true })), h('div', {}, h('h2', {}, 'Noch bekommst du keine Meldungen'), h('p', {}, 'Am schnellsten eingerichtet sind Discord und Telegram, beides dauert keine fünf Minuten.')),
  h('div', { class: 'chips' }, knopf('Discord', { art: 'voll', icon: 'chat', href: '#meldungen/discord' }), knopf('Telegram', { icon: 'send', href: '#meldungen/telegram' }))], { ton: 'tertiaer', klasse: 'empfehlung' });

export default {
  titel: 'Meldungen', icon: 'notifications', intro: 'Nachrichten aufs Handy oder in den Chat.',
  bauen: ({ teil }) => bereiche('meldungen', eintraege(), teil, dienst, { oben: !SERVICES.some(([key]) => an(key)) && empfehlung() }),
};
