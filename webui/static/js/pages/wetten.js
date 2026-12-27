// Wetten: Hauptschalter, Bilanz und die Regeln für Vorhersagen.
import { api, h, nf, signed, wenn } from '../dom.js';
import { S, geaendert } from '../zustand.js';
import { feld, lebendig } from '../felder.js';
import { T, BET_FIELDS, FILTER_FIELDS, short } from '../texte.js';
import { abschnitt, etikett, gruppe, hinweis, icon, kanalpille, knopf, leer, liste, zeile } from '../ui.js';
import { formflaeche, laden, profilbild } from '../formen.js';
import { springe } from './sammeln.js';

const bet = () => S.draft.defaults.bet, an = () => S.draft.defaults.make_predictions === true;
const zahl = (n) => nf.format(n ?? 0), bild = (n) => Boolean(S.state.streamers?.find((s) => s.name === n)?.avatar);

// --- Hauptschalter --------------------------------------------------------------
const kanaele = (passt) => S.draft.streamers.filter((s) => s.enabled && passt(s.overrides)).map((s) => s.username);
function kopf() {
  const ausnahme = (titel, text, wer) => lebendig(h('div', { class: 'zeile wett-ausnahme' }), (el) => {
    const namen = wer(); el.hidden = !namen.length;
    wenn(el, [namen.map((n) => [n, bild(n)]), titel()], () => [h('span', { class: 'mitte' }, h('span', { class: 'titel' }, titel()), h('span', { class: 'text' }, text)), h('span', { class: 'unten chips' }, namen.map((n) => kanalpille(n, { bild: bild(n), href: `#kanaele/liste/${n}` })))]);
  });
  const haupt = feld('defaults', { key: 'make_predictions', label: 'Automatisch wetten', hint: 'Der Hauptschalter für alle Kanäle ohne eigene Einstellungen. Du kannst dabei Punkte verlieren: Geht eine Wette schief, ist der Einsatz weg.', type: 'bool', icon: 'casino' });
  haupt.classList.add('wett-schalter');
  return liste([haupt,
    ausnahme(() => 'Hier wird trotzdem gewettet', 'Diese Kanäle haben Wetten in ihren eigenen Einstellungen an.', () => (an() ? [] : kanaele((o) => o.make_predictions === true))),
    ausnahme(() => 'Hier wird nicht gewettet', 'Diese Kanäle haben Wetten in ihren eigenen Einstellungen aus.', () => (an() ? kanaele((o) => o.make_predictions === false) : [])),
    ausnahme(() => 'Eigene Wettregeln', 'Bei diesen Kanälen weicht mindestens eine Regel ab.', () => kanaele((o) => Object.keys(o.bet ?? {}).length && (o.make_predictions ?? an())))]);
}

// --- Strategie ------------------------------------------------------------------
const STRATEGIEN = [
  ['SMART', 'auto_awesome', 'Folgt der Mehrheit. Liegen die Antworten nah beieinander, zählt die höhere Quote.'],
  ['MOST_VOTED', 'groups', 'Setzt auf die Antwort, für die sich die meisten Leute entscheiden.'],
  ['PERCENTAGE', 'percent', 'Setzt auf die Antwort, auf der die meisten Punkte liegen. Trifft öfter, bringt weniger.'],
  ['HIGH_ODDS', 'trending_up', 'Setzt auf die Antwort, die am meisten auszahlt. Trifft seltener, bringt dann mehr.'],
  ['SMART_MONEY', 'paid', 'Setzt dorthin, wo ein Einzelner am meisten gesetzt hat.'],
];
/** Eine erfundene Vorhersage, an der man sieht, wie jede Strategie wählt. Die Werte sind so gewählt, dass sie sich unterscheiden. */
const BEISPIEL = { antworten: ['Ja', 'Nein'], zeilen: { leute: ['Teilnehmer', '62 %', '38 %'], punkte: ['Gesetzte Punkte', '330.000', '170.000'], quote: ['Quote', '1,52', '2,94'], hoechster: ['Höchster Einsatz', '12.000', '50.000'] }, abstand: 24 };
function wahl(b) {
  const nr = Number(b.strategy.match(/^NUMBER_(\d)$/)?.[1]), { abstand } = BEISPIEL, gap = b.percentage_gap ?? 0;
  if (nr) return nr <= 2 ? [nr - 1, null, `Antwort ${nr}, egal was die anderen tun.`] : [0, null, `Antwort ${nr} gibt es hier nicht, dann wird Antwort 1 genommen.`];
  return {
    SMART: abstand < gap ? [1, 'quote', `62 zu 38 Prozent sind ${abstand} Punkte Abstand, weniger als deine ${gap}. Also zählt die höhere Quote.`] : [0, 'leute', `62 zu 38 Prozent sind ${abstand} Punkte Abstand, mindestens deine ${gap}. Also zählt die Mehrheit.`],
    MOST_VOTED: [0, 'leute', 'Hier machen die meisten Leute mit.'], PERCENTAGE: [0, 'punkte', 'Hier liegen die meisten Punkte. Das gilt als die wahrscheinlichste Antwort.'],
    HIGH_ODDS: [1, 'quote', 'Hier gibt es für jeden gesetzten Punkt am meisten zurück.'], SMART_MONEY: [1, 'hoechster', 'Hier hat ein Einzelner 50.000 Punkte gesetzt.'],
  }[b.strategy] ?? [0, null, ''];
}
function beispielwette() {
  const spalte = (i, inhalt, props = {}, tag = 'td') => h(tag, { dataset: { spalte: i }, ...props }, inhalt), grund = h('p', { 'aria-live': 'polite' });
  const el = h('div', { class: 'karte wett-beispiel' }, h('table', {}, h('caption', {}, 'Ein Beispiel: „Schaffen wir den Endgegner?“'),
    h('thead', {}, h('tr', {}, h('td'), BEISPIEL.antworten.map((a, i) => spalte(i, [icon('check'), h('span', {}, a)], { scope: 'col' }, 'th')))),
    h('tbody', {}, Object.entries(BEISPIEL.zeilen).map(([k, [text, ...werte]]) => h('tr', { dataset: { k } }, h('th', { scope: 'row' }, text), werte.map((w, i) => spalte(i, h('span', {}, w))))))), grund);
  return lebendig(el, () => {
    const [index, k, text] = wahl(bet()); grund.replaceChildren(h('b', {}, `Gesetzt würde auf „${BEISPIEL.antworten[index]}“. `), text);
    for (const zelle of el.querySelectorAll('[data-spalte]')) { zelle.classList.toggle('gewaehlt', zelle.dataset.spalte === String(index)); zelle.classList.toggle('zaehlt', zelle.dataset.spalte === String(index) && zelle.parentElement.dataset.k === k); }
  });
}
function strategie(f) {
  const setze = (v) => { bet().strategy = v; geaendert(); }, nummer = () => /^NUMBER_/.test(bet().strategy), moeglich = (k) => S.meta.strategies.includes(k);
  const wert = (k, i, titel, text) => zeile(titel, text, { vorn: icon(i), hinten: icon('check', { klasse: 'wett-haken' }), role: 'radio', dataset: { wert: k }, onclick: () => (k === 'NUMBER' ? nummer() || setze('NUMBER_1') : setze(k)) });
  const box = liste([...STRATEGIEN.filter(([k]) => moeglich(k)).map(([k, i, text]) => wert(k, i, T.strategy[k], text)),
    moeglich('NUMBER_1') && wert('NUMBER', 'format_list_numbered', 'Immer dieselbe Antwort', 'Setzt stur auf die Antwort mit einer festen Nummer, von 1 bis 8.')].filter(Boolean),
  { klasse: 'wett-strategien', role: 'radiogroup', 'aria-label': 'Strategie', onkeydown: (e) => {
    const by = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key]; if (!by) return;
    e.preventDefault(); const alle = [...box.children], ziel = alle[(alle.indexOf(document.activeElement) + by + alle.length) % alle.length]; ziel.focus(); ziel.click();
  } });
  lebendig(box, () => { for (const el of box.children) { const ja = el.dataset.wert === (nummer() ? 'NUMBER' : bet().strategy); el.classList.toggle('gewaehlt', ja); el.setAttribute('aria-checked', String(ja)); el.tabIndex = ja ? 0 : -1; } });
  const antwort = gruppe('Nummer der Antwort', [1, 2, 3, 4, 5, 6, 7, 8].map((n) => [`NUMBER_${n}`, String(n)]), bet().strategy, setze, { klasse: 'voll' });
  const welche = h('div', { class: 'zeile' }, h('span', { class: 'mitte' }, h('span', { class: 'titel' }, 'Welche Antwort'), h('span', { class: 'text' }, 'Gibt es sie bei einer Vorhersage nicht, wird Antwort 1 genommen.')), h('span', { class: 'unten' }, antwort));
  return teil('einsatz', 'Strategie', 'Worauf der Miner setzt, wenn ein Kanal eine Vorhersage startet.', [box,
    lebendig(liste([lebendig(welche, (el) => { el.hidden = !nummer(); antwort.setze(bet().strategy); }), feld('defaults.bet', { ...f.percentage_gap, wenn: () => bet().strategy === 'SMART' })]), (el) => { el.hidden = !nummer() && bet().strategy !== 'SMART'; }),
    beispielwette()]);
}

// --- Einsatz und Zeitpunkt --------------------------------------------------------
/** Was bei diesem Guthaben gesetzt würde: [Punkte, Grund]. Rechnet wie der Miner. */
function einsatzBei(n, b) {
  const mindest = b.minimum_points ?? 0, roh = Math.floor(n * ((b.percentage ?? 0) / 100)), hoechstens = b.max_points ?? 0, punkte = Math.min(roh, hoechstens);
  if (n <= mindest) return [0, `Dein Mindestguthaben ist ${zahl(mindest)}.`];
  if (punkte < 10) return [0, 'Unter 10 Punkten nimmt Twitch keine Wette an.'];
  return [punkte, roh > hoechstens ? `${zahl(b.percentage)} % wären ${zahl(roh)}, dein höchster Einsatz begrenzt das.` : `${zahl(b.percentage)} % des Guthabens`];
}
const rechnung = () => h('div', { class: 'karte wett-rechnung' }, h('h3', {}, 'So viel würde gesetzt'), h('ul', {}, [1e4, 1e5, 1e6].map((n) => {
  const punkte = h('b'), grund = h('span', { class: 'leise' }), balken = h('span', { class: 'wett-anteil', 'aria-hidden': 'true' }, h('i'));
  return lebendig(h('li', {}, h('span', {}, `Bei ${zahl(n)} Punkten`), punkte, balken, grund), (el) => {
    const [p, text] = einsatzBei(n, bet());
    punkte.replaceChildren(...(p ? [bet().stealth_mode ? h('small', {}, 'höchstens ') : '', zahl(p)] : ['keine Wette'])); grund.textContent = text; el.classList.toggle('keine', !p); balken.style.setProperty('--anteil', p / n);
  });
})), lebendig(h('p', { class: 'leise' }, 'Unauffällig heißt: Hat niemand mehr gesetzt, bleibt der Miner ein paar Punkte unter dem höchsten Einsatz auf dieselbe Antwort.'), (el) => { el.hidden = !bet().stealth_mode; }));

let gemerkt = 6; // Sekunden, falls jemand kurz auf „Anteil der Laufzeit“ und zurück stellt
function zeitpunkt(f) {
  const modus = () => bet().delay_mode, minuten = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  let bisher = modus();
  const wechsel = (v) => { const b = bet(); if (v === 'PERCENTAGE' && b.delay > 1) { gemerkt = b.delay; b.delay = 0.5; } else if (bisher === 'PERCENTAGE' && v !== bisher && b.delay <= 1) b.delay = gemerkt; bisher = v; };
  const TEXT = { FROM_END: ['Vorlauf', 'So lange vor Schluss wird gesetzt.', 'Sekunden'], FROM_START: ['Wartezeit', 'So lange nach Beginn wird gesetzt.', 'Sekunden'], PERCENTAGE: ['Anteil', 'Von 0 bis 1. Bei 0,5 wird nach der Hälfte der Zeit gesetzt.', 'der Zeit'] };
  const warten = feld('defaults.bet', { ...f.delay, unit: 'Sekunden' }), [titel, text, einheit] = ['.titel', '.text', '.einheit'].map((k) => warten.querySelector(k));
  lebendig(titel, () => { const [a, b, c] = TEXT[modus()] ?? TEXT.FROM_END; titel.textContent = a; text.firstChild.data = b; einheit.textContent = c; });
  return teil('zeitpunkt', 'Zeitpunkt', 'Wann der Miner innerhalb der Laufzeit setzt.', [
    liste([feld('defaults.bet', f.delay_mode, { onchange: wechsel }), warten]),
    lebendig(h('p', { class: 'wett-notiz' }), (el) => {
      const d = bet().delay ?? 0, nach = { FROM_START: Math.min(d, 120), FROM_END: Math.max(120 - d, 0), PERCENTAGE: 120 * Math.min(d, 1) }[modus()];
      el.textContent = `Läuft eine Vorhersage 2 Minuten, wird nach ${minuten(nach)} Minuten gesetzt.`;
    })]);
}

// --- Filter -----------------------------------------------------------------------
const GEGENTEIL = { LTE: (n) => `mehr als ${n}`, LT: (n) => `${n} oder mehr`, GTE: (n) => `weniger als ${n}`, GT: (n) => `${n} oder weniger` };
const FOLGE = {
  total_users: (n) => `Machen ${n} Leute mit`, total_points: (n) => `Liegen insgesamt ${n} Punkte im Topf`, percentage_users: (n) => `Setzen ${n} % der Leute auf dieselbe Antwort`, odds_percentage: (n) => `Liegt die Gewinnchance der Antwort bei ${n} %`,
  odds: (n) => `Liegt die Quote der Antwort bei ${n}`, top_points: (n) => `Beträgt der höchste Einsatz eines Einzelnen auf die Antwort ${n} Punkte`, decision_users: (n) => `Setzen ${n} Leute auf dieselbe Antwort`, decision_points: (n) => `Liegen ${n} Punkte auf der Antwort`,
};
function filter() {
  const f = () => bet().filter, pfad = 'defaults.bet.filter';
  return teil('filter', 'Filter', 'Lässt Vorhersagen aus, die dir zu groß, zu klein oder zu riskant sind.', liste([
    feld(pfad, { key: 'enabled', label: 'Filter verwenden', hint: 'Ohne Filter wird bei jeder Vorhersage gewettet.', type: 'bool', icon: 'filter_list' }),
    lebendig(h('div', { class: 'zeile wett-satz' }, h('div', { class: 'wett-lueckentext' }, h('span', {}, 'Nur wetten, wenn'), FILTER_FIELDS().map((x) => feld(pfad, x)), h('span', {}, 'ist.')),
      lebendig(h('p', { class: 'leise' }), (el) => { const { by, where, value } = f(); el.textContent = !(value >= 0) || value === null ? 'Trage einen Grenzwert ab 0 ein.' : `${FOLGE[by]?.(GEGENTEIL[where]?.(zahl(value))) ?? 'Passt es nicht'}, setzt der Miner nichts.`; }),
      lebendig(h('p', { class: 'fehlertext', role: 'alert' }), (el) => { el.textContent = S.errors[`${pfad}.value`] ?? ''; })), (el) => { el.hidden = !f().enabled; }),
  ]));
}

// --- Bilanz -----------------------------------------------------------------------
const AUSGANG = { WIN: ['check', 'gewonnen'], LOSE: ['close', 'verloren'], REFUND: ['undo', 'erstattet'] };
let daten = null, geholt = 0, fehler = '', bilanz, verlauf, ansicht = 'einzeln', mehr = 0;
async function lade() {
  geholt = Date.now();
  try { daten = await api('bets'); fehler = ''; } catch (e) { fehler = e.message; }
  zeichne();
}
const wannGenau = (t) => new Date(t * 1000).toLocaleString('de-DE', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
/** Gerundete Angabe des Miners („-4.07k“) als Zahl */
const grob = (text) => { const [, z, e] = text.replace('+', '').match(/^(-?[\d.]+)([kMB]?)/) ?? [0, 0, '']; return Number(z) * ({ k: 1e3, M: 1e6, B: 1e9 }[e] ?? 1); };
const gewinn = (r) => (r.result === 'REFUND' ? '±0' : short(r.gain));
const farbe = (n) => (n > 0 ? 'plus' : n < 0 ? 'minus' : '');
const nochmal = () => knopf('Noch mal versuchen', { art: 'text', onclick: lade });

function zeichne() {
  if (!bilanz) return;
  const d = daten, n = (k) => d?.counts[k] ?? 0;
  wenn(bilanz, [d && [d.since, d.net, d.counts], fehler], () => {
    if (!d) return fehler ? hinweis('Die Bilanz konnte nicht geladen werden.', { ton: 'fehler', aktion: nochmal() }) : h('div', { class: 'wett-warten' }, laden('Bilanz wird geladen'));
    if (!d.since) return hinweis('Die Aufzeichnung beginnt gerade. Hier steht bald, was Wetten dir bringt.');
    const gespielt = n('WIN') + n('LOSE'), teile = [['WIN', 'gewonnen'], ['LOSE', 'verloren'], ['REFUND', 'erstattet']].filter(([k]) => n(k));
    return liste([
      h('div', { class: 'zeile wett-kopf' }, h('p', { class: `wett-summe ${farbe(d.net)}` }, h('b', {}, signed(d.net)), ' Punkte'), h('p', {}, `${d.net > 0 ? 'Gewinn' : d.net < 0 ? 'Verlust' : 'Weder Gewinn noch Verlust'} aus allen Wetten seit dem ${new Date(d.since * 1000).toLocaleDateString('de-DE', { day: 'numeric', month: 'long', year: 'numeric' })}`),
        gespielt > 0 && h('div', { class: 'wett-quote' }, h('p', {}, h('b', {}, `${Math.round((n('WIN') / gespielt) * 100)} % gewonnen`), `${zahl(n('WIN'))} von ${zahl(gespielt)}`),
          h('div', { class: 'wett-balken', role: 'img', 'aria-label': teile.map(([k, t]) => `${zahl(n(k))} ${t}`).join(', ') }, teile.map(([k]) => h('i', { class: `b-${k}`, vars: { '--n': n(k) } }))),
          h('ul', { class: 'wett-legende' }, teile.map(([k, t]) => h('li', { class: `b-${k}` }, `${zahl(n(k))} ${t}`))))),
      zeile('Übersprungen', 'Dein Filter oder das Mindestguthaben hat es verhindert.', { hinten: h('b', { class: 'wett-zahl' }, zahl(n('SKIPPED'))) }),
      zeile('Fehlgeschlagen', 'Twitch hat die Wette abgelehnt oder die Zeit war um.', { hinten: h('b', { class: 'wett-zahl' }, zahl(n('FAILED'))) })]);
  });
  const rows = d?.rows ?? [];
  verlauf.hidden = !d?.since;
  wenn(verlauf.querySelector('.wett-verlauf'), [rows[0]?.t, rows.length, ansicht, mehr], () => (!rows.length
    ? leer('casino', 'Noch keine Wette abgeschlossen', 'Ergebnisse erscheinen hier von selbst.') : ansicht === 'einzeln' ? einzeln(rows) : nachKanal(rows)));
}
/** Die ersten Zeilen, darunter ein Knopf für mehr. Auf dem Handy weniger, damit es bis zu den Regeln nicht so weit ist. */
function gekuerzt(alle) {
  const n = (innerWidth < 600 ? 4 : innerWidth < 1240 ? 8 : 14) + mehr, rest = alle.length - n;
  return [liste(alle.slice(0, n).map((bauen) => bauen())), rest > 0 && knopf(`Weitere ${Math.min(20, rest)} zeigen`, { klasse: 'wett-mehr', icon: 'expand_more', onclick: () => {
    mehr += 20; zeichne(); const erste = verlauf.querySelectorAll('.wett-verlauf .zeile')[n]; if (erste) { erste.tabIndex = -1; erste.focus(); }
  } })];
}
const einzeln = (rows) => gekuerzt(rows.map((r) => () => zeile(r.title, `Auf „${r.pick}“ gesetzt, ${r.streamer}, ${wannGenau(r.t)}`, {
  klasse: `wette w-${r.result}`, vorn: formflaeche('keks9', icon(AUSGANG[r.result][0]), 'wett-ausgang'), hinten: h('span', { class: `wett-gewinn ${farbe(grob(r.gain))}` }, h('b', {}, gewinn(r)), h('span', {}, AUSGANG[r.result][1])) })));
/** Größte Gewinne und Verluste zuerst */
function nachKanal(rows) {
  const k = {};
  for (const r of rows) { const z = (k[r.streamer] ??= { summe: 0, WIN: 0, LOSE: 0, REFUND: 0 }); z.summe += grob(r.gain); z[r.result] += 1; }
  const alle = Object.entries(k).sort((a, b) => Math.abs(b[1].summe) - Math.abs(a[1].summe)), max = Math.abs(alle[0][1].summe) || 1;
  return [h('p', { class: 'leise' }, `Aus den letzten ${zahl(rows.length)} Wetten, mit gerundeten Beträgen. Die größten Ausschläge zuerst.`),
    gekuerzt(alle.map(([n, z]) => () => zeile(n, `${z.WIN} von ${z.WIN + z.LOSE} gewonnen${z.REFUND ? `, ${z.REFUND} erstattet` : ''}`, { klasse: 'wett-kanal', vorn: profilbild(n, { bild: bild(n) }),
      hinten: [h('span', { class: `wett-waage ${farbe(z.summe)}`, 'aria-hidden': 'true', vars: { '--anteil': Math.abs(z.summe) / max } }, h('i')), h('span', { class: `wett-gewinn ${farbe(z.summe)}` }, h('b', {}, signed(Math.round(z.summe))))] })))];
}

// --- Seite ------------------------------------------------------------------------
/** Abschnitt mit Regeln. Ist Wetten aus, steht das dabei. */
const teil = (id, titel, text, inhalt) => abschnitt(titel, text, inhalt, { id: `teil-${id}`, aktionen: lebendig(etikett('Ohne Wirkung'), (el) => { el.hidden = an(); }) });

export default {
  titel: 'Wetten', icon: 'casino', intro: 'Regeln für Vorhersagen mit Kanalpunkten.',
  bauen({ teil: ziel, rest }) {
    const f = Object.fromEntries(BET_FIELDS().map((x) => [x.key, x]));
    mehr = 0; bilanz = h('div'); verlauf = abschnitt('Letzte Wetten', '', h('div', { class: 'wett-verlauf' }), { aktionen: gruppe('Ansicht', [['einzeln', 'Einzeln'], ['kanal', 'Nach Kanal']], ansicht, (v) => { ansicht = v; mehr = 0; zeichne(); }) });
    const regeln = h('div', { class: 'stapel wett-regeln' },
      lebendig(h('div', {}), (el) => {
        const trotzdem = kanaele((o) => o.make_predictions === true); el.hidden = an();
        wenn(el, trotzdem, () => hinweis(['Wetten ist aus. Die Regeln kannst du trotzdem schon einstellen, sie gelten erst nach dem Einschalten.', trotzdem.length > 0 && ` Ausnahme: ${new Intl.ListFormat('de').format(trotzdem)} ${trotzdem.length > 1 ? 'wetten' : 'wettet'} trotzdem, nach diesen Regeln oder den eigenen des Kanals.`]));
      }),
      strategie(f),
      teil('hoehe', 'Einsatz', 'Wie viel der Miner pro Wette setzt.', [liste([f.percentage, f.max_points, f.minimum_points, f.stealth_mode].map((x) => feld('defaults.bet', x))), rechnung()]),
      zeitpunkt(f), filter());
    lebendig(regeln, (el) => el.classList.toggle('ruht', !an()));
    springe(ziel, rest);
    return [kopf(), h('div', { class: 'wett-seite' }, h('div', { class: 'stapel' }, abschnitt('Bilanz', '', bilanz, { id: 'teil-bilanz' }), verlauf), regeln)];
  },
  stand() { zeichne(); if (Date.now() - geholt > 60000) lade(); },
};
