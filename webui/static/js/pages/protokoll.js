// Protokoll: laufende Ereignisse als Zeitstrahl, neueste oben. Läuft live mit, ohne dass die Leseposition springt.
import { h, api, nf, datum, stempel, download, wenn } from '../dom.js';
import { S } from '../zustand.js';
import { icon, knopf, iconknopf, chip, suchfeld, leer, hinweis } from '../ui.js';
import { formflaeche, profilbild, laden } from '../formen.js';
import { LOG_KINDS, say } from '../texte.js';

const HALTEN = 3000, SCHRITT = 80, PAUSE = 30 * 60; // Einträge im Speicher; je Nachladen; so lange darf in einer Zusammenfassung nichts kommen
/** Alles bleibt beim Verlassen der Seite erhalten, danach kommt nur Neues dazu. bis: letzter angezeigter Eintrag. */
const P = { zeilen: [], letzte: 0, bis: 0, art: 'main', suche: '', offen: new Set(), menge: SCHRITT, geladen: false, fehler: false, laeuft: false };

// --- Einträge verstehen ---------------------------------------------------------
const kanalVon = (e) => /username=(\w+),/.exec(e.msg)?.[1] ?? /(?:^|: |→ |for |from )(\w+) \([\d.]+[kMB]? points\)/.exec(e.msg)?.[1] ?? (e.event === 'CHAT_MENTION' ? / at #?(\S+) wrote: /.exec(e.msg)?.[1] : null) ?? null;
/** Ereignis → [Farbe, Icon, Form]. Eine Form bekommen nur die Höhepunkte, alles andere bleibt ein kleiner Kreis. */
const ARTEN = {
  GAIN_FOR_WATCH: ['watch', 'visibility'], GAIN_FOR_CLAIM: ['claim', 'toll'], BONUS_CLAIM: ['claim', 'toll'], MOMENT_CLAIM: ['claim', 'auto_awesome', 'blume'],
  GAIN_FOR_WATCH_STREAK: ['streak', 'local_fire_department', 'sonne'], GAIN_FOR_RAID: ['raid', 'groups'], JOIN_RAID: ['raid', 'groups'],
  BET_WIN: ['gut', 'emoji_events', 'keks9'], BET_LOSE: ['bets', 'casino'], BET_REFUND: ['bets', 'undo'], BET_FAILED: ['fehler', 'casino'],
  DROP_CLAIM: ['drop', 'redeem', 'klee4'], DROP_STATUS: ['drop', 'redeem'], CHAT_MENTION: ['chat', 'alternate_email', 'keks4'], STREAMER_ONLINE: ['live', 'sensors'], STREAMER_OFFLINE: ['leise', 'tv_off'],
};
const artVon = (e) => ARTEN[e.event] ?? (/ERROR|CRITICAL/.test(e.level) ? ['fehler', 'error'] : e.level === 'WARNING' ? ['warnung', 'warning'] : /^BET/.test(e.event) || /Reason: (PREDICTION|REFUND)\.$/.test(e.msg) ? ['bets', 'casino']
  : /^Start session/.test(e.msg) ? ['gut', 'play_arrow'] : /IRC Chat/.test(e.msg) ? ['leise', 'chat'] : /einstellungen/i.test(e.msg) ? ['leise', 'tune'] : ['leise', 'info']);
/** Diese Zeilen erklären die Zeile davor (Einsatz, Grund, Drop-Fortschritt) und stehen deshalb bei ihr. */
const FORTSETZUNG = /^(Place \S+ channel points on|Bet won't be placed|Skip settings|Campaign: |Drop: |\|)/;
const SAMMELN = { GAIN_FOR_WATCH: 'Zuschauen', GAIN_FOR_CLAIM: 'Bonus', BONUS_CLAIM: 'Bonus' };
const gross = (t) => t.charAt(0).toUpperCase() + t.slice(1);
function verstehen(e) {
  const kanal = kanalVon(e); let ganz; try { ganz = say(e); } catch { ganz = e.msg; }
  ganz = ganz.replace(/: (.+) \(\1\)$/, ': $1'); // Drop und Belohnung heißen oft gleich
  return { id: e.id, t: e.t, e, kanal, ganz, text: gross(kanal && ganz.startsWith(kanal) ? ganz.slice(kanal.length).replace(/^:? /, '') : ganz),
    punkte: Number(/^\+(\d+) /.exec(e.msg)?.[1] ?? 0), sammeln: SAMMELN[e.event], tag: new Date(e.t * 1000).toDateString(), suche: `${ganz}\n${e.msg}`.toLowerCase() };
}
const passend = (alle = true) => {
  const q = P.suche.trim().toLowerCase(), art = LOG_KINDS[P.art][1];
  return P.zeilen.filter((z) => (alle || z.id <= P.bis) && art(z.e) && (!q || z.suche.includes(q)));
};
let gruppen, gruppenVon;
/** Was gerade zu zeigen ist, zusammengefasst. Merkt sich das Ergebnis, denn beim Nachladen ändert es sich nicht. */
function auszug() {
  const von = [P.letzte, P.bis, P.art, P.suche].join('|');
  if (von !== gruppenVon) { gruppenVon = von; const zeilen = passend(false); gruppen = gruppieren(zeilen); gruppen.anzahl = zeilen.length; gruppen.erster = zeilen[0]?.t; }
  return gruppen;
}
/** Fasst zusammen, neueste zuerst: gleiche Punkte desselben Kanals und Zeilen, die zusammengehören. */
function gruppieren(zeilen) {
  const gruppen = [], sammelt = new Map(); let davor;
  for (const z of zeilen) {
    let g;
    if (z.sammeln) {
      const key = `${z.kanal}|${z.sammeln}`; g = sammelt.get(key);
      if (!g || g.tag !== z.tag || z.t - g.t > PAUSE) { g = { id: z.id, z, tag: z.tag, zeilen: [], unten: [], von: z.t }; sammelt.set(key, g); gruppen.push(g); }
    } else if (davor && !davor.z.sammeln && FORTSETZUNG.test(z.e.msg) && z.t - davor.t < 5 && z.e.event?.slice(0, 4) === davor.z.e.event?.slice(0, 4)) {
      g = davor; g.unten.push(z.text);
    } else if (davor?.z.kanal === z.kanal && /^Skip betting/.test(z.e.msg) && /^Going to complete/.test(davor.z.e.msg)) {
      g = davor; g.z = z; // „wird entschieden“ und gleich darauf „übersprungen“ ist ein Vorgang
    } else {
      if (z.kanal) for (const s of ['Zuschauen', 'Bonus']) sammelt.delete(`${z.kanal}|${s}`); // was dazwischen passiert, trennt
      g = { id: z.id, z, tag: z.tag, zeilen: [], unten: [], von: z.t }; gruppen.push(g);
    }
    g.zeilen.push(z); g.t = z.t; davor = g;
  }
  return gruppen.sort((a, b) => b.t - a.t || b.id - a.id);
}

// --- Zeitstrahl zeichnen ----------------------------------------------------------
const uhr = (t, o = { hour: '2-digit', minute: '2-digit' }) => new Date(t * 1000).toLocaleTimeString('de-DE', o);
const tagName = (t) => {
  const d = new Date(t * 1000), vor = Math.round((new Date().setHours(0, 0, 0, 0) - new Date(d).setHours(0, 0, 0, 0)) / 86400000);
  return vor === 0 ? 'Heute' : vor === 1 ? 'Gestern' : datum(d, { weekday: 'long', day: 'numeric', month: 'long' });
};
let gesichter, gesichterVon;
function hatBild(name) {
  if (gesichterVon !== S.state.streamers) { gesichterVon = S.state.streamers; gesichter = new Set((gesichterVon ?? []).filter((s) => s.avatar).map((s) => s.name)); }
  return gesichter.has(name);
}
/** Ändert sich das, wird die Zeile neu gebaut. */
const standVon = (g) => `${g.zeilen.length}|${g.z.kanal ? hatBild(g.z.kanal) : ''}|${P.offen.has(g.id) && P.suche === g.z.kanal}`;
function eintrag(g) {
  const { z, zeilen } = g, treffer = zeilen.filter((x) => x.punkte), summe = treffer.reduce((a, x) => a + x.punkte, 0), viele = z.sammeln && treffer.length > 1;
  const kopf = viele ? `${treffer.length}× ${z.sammeln}, +${nf.format(summe)} Punkte` : (z.sammeln && treffer[0] || z).text;
  const [farbe, i, gestalt] = artVon(z.e), box = h('div', { class: 'mehr-dazu' });
  const el = h('details', { class: `eintrag f-${farbe}`, dataset: { id: g.id, stand: standVon(g) }, open: P.offen.has(g.id) },
    h('summary', {}, h('time', { dateTime: new Date(g.t * 1000).toISOString() }, uhr(g.t)), h('span', { class: `punkt ${gestalt ? 'gross' : ''}` }, gestalt ? formflaeche(gestalt, icon(i, { voll: true })) : icon(i, { voll: true })),
      h('span', { class: 'was' }, h('span', { class: 'kopfzeile' }, kopf), viele && h('span', { class: 'leise seit' }, `seit ${uhr(g.von)}`), g.unten.map((text) => h('span', { class: 'leise' }, text))),
      h('span', { class: 'wer' }, z.kanal && [profilbild(z.kanal, { bild: hatBild(z.kanal) }), h('span', { class: 'einzeilig' }, z.kanal), viele && h('span', { class: 'seit' }, `seit ${uhr(g.von)}`)]), icon('expand_more', { klasse: 'pfeil' })), box);
  const fuellen = () => {
    if (!box.firstChild) box.append(h('p', { class: 'leise' }, zeilen.length > 1 ? 'So steht es im Original:' : `So steht es im Original (${{ INFO: 'normale Meldung', WARNING: 'Warnung', ERROR: 'Fehler', CRITICAL: 'Fehler' }[z.e.level] ?? z.e.level}):`),
      h('ol', {}, [...zeilen].reverse().map((x) => h('li', {}, h('time', {}, uhr(x.t, { timeStyle: 'medium' })), h('span', {}, x.e.msg)))),
      z.kanal && P.suche !== z.kanal && knopf(`Nur ${z.kanal} zeigen`, { icon: 'filter_list', onclick: () => { UI.feld.value = P.suche = z.kanal; neuAnfangen(); } }));
  };
  if (el.open) fuellen();
  el.addEventListener('toggle', () => { if (el.open) { fuellen(); P.offen.add(g.id); } else P.offen.delete(g.id); });
  return el;
}
/** Bringt box auf genau diese Kinder, ohne Vorhandene anzufassen. */
function ordnen(box, kinder) {
  kinder.forEach((el, i) => { if (box.children[i] !== el) box.insertBefore(el, box.children[i] ?? null); });
  while (box.children.length > kinder.length) box.lastChild.remove();
}
let UI = {}, waechter;
function zeichnen(neu = false) {
  if (!P.geladen) return wenn(UI.strahl, P.fehler, () => (P.fehler ? hinweis('Das Protokoll ist gerade nicht erreichbar. Ich versuche es gleich noch einmal.', { ton: 'warnung' }) : h('div', { class: 'leer' }, laden('Protokoll wird geladen'))));
  if (UI.strahl.dataset.key) { delete UI.strahl.dataset.key; UI.strahl.replaceChildren(); }
  const gruppen = auszug(), tage = new Map(), da = new Map([...UI.strahl.querySelectorAll('.eintrag')].map((el) => [Number(el.dataset.id), el]));
  const fokus = document.activeElement?.closest?.('.eintrag')?.dataset.id;
  for (const g of gruppen.slice(0, P.menge)) {
    let el = da.get(g.id);
    if (el?.dataset.stand !== standVon(g)) { el = eintrag(g); if (neu) el.classList.add('neu'); }
    if (!tage.has(g.tag)) tage.set(g.tag, []);
    tage.get(g.tag).push([g, el]);
  }
  ordnen(UI.strahl, [...tage].map(([tag, liste]) => {
    const el = [...UI.strahl.children].find((s) => s.dataset.tag === tag) ?? h('section', { class: 'tag', dataset: { tag } }, h('h2'), h('div', { class: 'tag-liste' }));
    el.firstChild.textContent = tagName(liste[0][0].t); ordnen(el.lastChild, liste.map((x) => x[1])); return el;
  }));
  if (fokus && !document.activeElement?.closest?.('.eintrag')) UI.strahl.querySelector(`[data-id="${fokus}"] > summary`)?.focus({ preventScroll: true });
  const alles = gruppen.length <= P.menge;
  wenn(UI.ende, [alles, gruppen.length > 0, P.art, P.suche, P.zeilen.length > 0], () => (!alles ? laden('Ältere werden geladen', 's') : gruppen.length ? h('p', { class: 'leise' }, `Weiter reicht das Panel nicht zurück.${S.saved.logger.save ? ' Ältere Einträge stehen auf dem Server im Ordner logs.' : ''}`)
    : P.zeilen.length ? leer('search', 'Nichts gefunden', P.suche ? `Zu „${P.suche}“ gibt es unter „${LOG_KINDS[P.art][0]}“ keinen Eintrag.` : `Unter „${LOG_KINDS[P.art][0]}“ ist noch nichts passiert.`, knopf('Alles zeigen', { onclick: () => { P.art = 'all'; UI.feld.value = P.suche = ''; neuAnfangen(); } }))
      : leer('receipt_long', 'Noch ist nichts passiert', 'Sobald der Miner läuft, steht hier jedes Ereignis: Punkte, Drops, Wetten und wer live geht.')));
  waechter.unobserve(UI.ende); waechter.observe(UI.ende); // meldet sich auch, wenn das Ende sichtbar geblieben ist
  const { anzahl, erster } = gruppen;
  UI.zahl.textContent = anzahl ? `${nf.format(anzahl)} ${anzahl === 1 ? 'Eintrag' : 'Einträge'} seit ${{ Heute: 'heute', Gestern: 'gestern' }[tagName(erster)] ?? datum(erster * 1000)}, ${uhr(erster)}` : 'Keine Einträge';
  UI.sichern.disabled = !anzahl;
}
/** Nach einer Änderung an Filter oder Suche: von oben beginnen und alles Wartende mitnehmen. */
function neuAnfangen() {
  P.bis = P.letzte; P.menge = SCHRITT; for (const [k, c] of UI.chips) c.setAttribute('aria-pressed', String(k === P.art));
  zeichnen(); wartende();
  if (UI.anfang.getBoundingClientRect().top < 0) scrollTo(0, 0);
}
const liest = () => UI.anfang.getBoundingClientRect().top < 0 || (getSelection()?.type === 'Range' && UI.strahl.contains(getSelection().anchorNode));
function wartende() {
  const n = P.letzte > P.bis ? passend().filter((z) => z.id > P.bis).length : 0;
  UI.neue.hidden = !n; UI.neue.lastChild.textContent = `${nf.format(n)} ${n === 1 ? 'neuer' : 'neue'}`; UI.neue.setAttribute('aria-label', `${n} neue Einträge anzeigen`);
}
function weiter() { // Neues zeigen, außer es wird gerade weiter unten gelesen
  if (P.letzte > P.bis && !liest()) { const erste = !P.bis; P.bis = P.letzte; zeichnen(!erste); }
  wartende();
}
async function holen() {
  if (P.laeuft) return;
  P.laeuft = true;
  try {
    const neu = (await api(`events?after=${P.letzte}`)).filter((e) => e.id > P.letzte).map(verstehen), vorher = P.geladen;
    P.geladen = true; P.fehler = false;
    if (neu.length) { P.zeilen = [...P.zeilen, ...neu].slice(-HALTEN); P.letzte = neu.at(-1).id; }
    if (!UI.strahl?.isConnected) return;
    if (!vorher) { P.bis = P.letzte; zeichnen(); } else if (neu.length) weiter();
  } catch (e) { if (e.status !== 401 && !P.geladen) { P.fehler = true; if (UI.strahl?.isConnected) zeichnen(); } } finally { P.laeuft = false; }
}
const sichern = () => download(`twitch-protokoll-${stempel()}.txt`, passend().map(({ e }) => `${new Date(e.t * 1000).toLocaleString('de-DE', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit' })}  ${e.level}  ${e.msg}`).join('\n'), 'text/plain');

export default {
  titel: 'Protokoll', icon: 'receipt_long', intro: 'Was der Miner gerade tut.',
  bauen: ({ teil }) => {
    if (LOG_KINDS[teil]) P.art = teil; // z. B. #protokoll/drops
    P.bis = P.letzte; P.menge = SCHRITT;
    let warten;
    const suche = suchfeld('Im Protokoll suchen', P.suche, (v) => { P.suche = v; clearTimeout(warten); warten = setTimeout(neuAnfangen, 120); });
    const chips = Object.entries(LOG_KINDS).map(([k, [name]]) => [k, chip(name, { an: k === P.art, onclick: () => { P.art = k; neuAnfangen(); } })]);
    const neue = knopf('', { icon: 'arrow_upward', art: 'voll', klasse: 'neue', hidden: true, onclick: () => { P.bis = P.letzte; zeichnen(true); wartende(); scrollTo({ top: 0, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }); } });
    UI = { feld: suche.querySelector('input'), chips, neue, zahl: h('p', { class: 'leise' }), sichern: iconknopf('download', 'Als Datei speichern, mit Originaltext', { art: 'tonal', onclick: sichern }), anfang: h('div', { class: 'anfang' }), strahl: h('div', { class: 'strahl' }), ende: h('div', { class: 'strahl-ende' }) };
    waechter?.disconnect();
    waechter = new IntersectionObserver((treffer) => { for (const t of treffer) {
      if (!t.isIntersecting || !UI.strahl.isConnected) continue;
      if (t.target === UI.anfang) weiter(); else if (P.geladen && auszug().length > P.menge) { P.menge += SCHRITT; zeichnen(); }
    } }, { rootMargin: '0px 0px 1200px 0px' });
    waechter.observe(UI.anfang); zeichnen();
    return h('div', { class: 'protokoll' }, h('div', { class: 'werkzeug' }, h('div', { class: 'suchzeile' }, suche, UI.sichern), h('div', { class: 'chips', role: 'group', 'aria-label': 'Art der Ereignisse' }, chips.map((c) => c[1])), UI.zahl),
      h('div', { class: 'verlauf' }, UI.anfang, h('div', { class: 'neue-halter' }, neue), UI.strahl, UI.ende));
  },
  stand: holen,
};
