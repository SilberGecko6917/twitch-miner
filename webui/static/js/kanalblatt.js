// Kanaldetails als Blatt und der Punkteverlauf eines Kanals. Beides nutzt die Übersicht, das Blatt auch andere Seiten: kanalBlatt(name).
import { h, api, nf, signed, wenn } from './dom.js';
import { S, auf, geaendert, jetzt, kanalAnpassen, kanalIgnorieren } from './zustand.js';
import { REASON } from './texte.js';
import { knopf, gruppe, etikett, blatt, meldung, hinweis } from './ui.js';
import { profilbild, laden } from './formen.js';
import { herkunftsbalken, herkunftsliste, summe, verlaufslinie, alsTabelle, tabellenknopf, ereignisse, ereignislegende, EREIGNIS } from './diagramme.js';

export const ZEITWAHL = [['today', 'Heute'], ['7', '7 Tage'], ['30', '30 Tage'], ['all', 'Insgesamt']], ZEITEN = Object.fromEntries(ZEITWAHL);
export const kanalVon = (name) => S.state.streamers?.find((s) => s.name === name);
/** Hinweis, wenn etwas gar nicht erst geladen werden konnte. Klappt nur das Nachziehen nicht, bleiben die alten Zahlen still stehen. */
export const ladefehler = (was, nochmal) => hinweis(`${was} konnte nicht geladen werden.`, { ton: 'fehler', aktion: knopf('Noch mal versuchen', { art: 'text', onclick: nochmal }) });

/** Sagt bei jedem neuen Stand, ob neu geladen werden soll: nach jeder Änderung zweimal, weil Tagebuch und Verlauf ein paar Sekunden
 *  nach dem Kontostand geschrieben werden, sonst einmal pro Minute. merkmal() liefert, was sich ändern kann. */
export function takt(merkmal) {
  let alt, nochmal = false, zuletzt = 0;
  return () => {
    const m = merkmal(), t = Date.now(), neu = m !== alt;
    if (!neu && !nochmal && t - zuletzt < 60000) return false;
    alt = m; nochmal = neu; zuletzt = t; return true;
  };
}

/** Wie wenn(), aber die Tabelle bleibt beim Nachziehen an ihrer Stelle. */
export function tabelleZeigen(box, key, bauen) { const oben = box.querySelector('.dia-tabelle')?.scrollTop; if (wenn(box, key, bauen) && oben) box.querySelector('.dia-tabelle').scrollTop = oben; }

let gemerkt = {}; // zuletzt gezeigter Verlauf, damit beim Zurückkommen nichts lädt
/**
 * Punkteverlauf eines Kanals mit Zeitraum und Tabelle. Gibt { el, aktionen, kopf, setze(name), nachziehen() } zurück.
 * nachziehen() bei jedem neuen Stand aufrufen, es lädt nur bei Bedarf.
 */
export function kanalVerlauf(name, { tage = '7', tabelle = false, onwahl } = {}) {
  const linie = verlaufslinie(), kopf = h('p', { class: 'leise' }), box = h('div', { class: 'dia-box' });
  let daten = null, gezeigt = '', offen = 0, fehler = false;
  const faellig = takt(() => `${name}/${kanalVon(name)?.points}`);
  const zeichnen = () => {
    if (!name) return void wenn(box, 'niemand', () => h('div', { class: 'dia-leer' }, h('p', { class: 'leise' }, 'Sobald Kanäle geladen sind, siehst du hier ihren Verlauf.')));
    if (fehler) { kopf.textContent = ''; return void wenn(box, 'fehler', () => h('div', { class: 'dia-leer' }, ladefehler('Der Verlauf', () => { fehler = false; daten = null; gezeigt = ''; zeichnen(); holen(); }))); }
    if (!daten) return void wenn(box, 'laedt', () => h('div', { class: 'dia-leer' }, laden('Verlauf wird geladen')));
    const { points, marks } = daten, wort = { 1: 'in 24 Stunden', 7: 'in 7 Tagen', 30: 'in 30 Tagen', 365: 'in einem Jahr' }[tage];
    kopf.textContent = points.length > 1 ? `${signed(points.at(-1).y - points[0].y)} ${wort}` : '';
    if (points.length < 2) return void wenn(box, 'leer', () => h('div', { class: 'dia-leer' }, h('p', { class: 'leise' }, 'Für diesen Zeitraum gibt es noch zu wenige Messwerte.')));
    if (tabelle) return void tabelleZeigen(box, ['tabelle', points, marks], () => {
      const alle = [...points.map((p) => [p.x, REASON[p.z] ?? p.z ?? '', nf.format(p.y)]), ...marks.filter((m) => ['win', 'lose', 'bet'].includes(m.kind)).map((m) => [m.x, `${EREIGNIS[m.kind][2]}: ${m.text}`, ''])].sort((a, b) => b[0] - a[0]);
      return alsTabelle(['Zeit', 'Grund', 'Punkte'], alle.slice(0, 500).map(([x, ...rest]) => [new Date(x).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' }), ...rest]), 2);
    });
    wenn(box, ['linie', [...new Set(marks.map((m) => m.kind))]], () => [linie, marks.length > 0 && ereignislegende(marks)]);
    linie.setze({ points, marks, bis: jetzt() * 1000 });
  };
  const holen = async () => {
    const nr = ++offen, frisch = `${name}/${tage}` !== gezeigt; box.classList.toggle('dia-wartet', frisch && Boolean(daten));
    try {
      const d = await api(`history/${encodeURIComponent(name)}?days=${tage}`); if (nr !== offen) return;
      daten = Array.isArray(d) ? { points: d, marks: [] } : { points: d.points, marks: ereignisse(d.marks ?? []) }; gezeigt = `${name}/${tage}`; gemerkt = { gezeigt, daten }; fehler = false; zeichnen();
    } catch { if (nr === offen) { fehler = gezeigt !== `${name}/${tage}`; zeichnen(); } } finally { if (nr === offen) box.classList.remove('dia-wartet'); }
  };
  const beginnen = () => { if (name) faellig(); if (!daten && gemerkt.gezeigt === `${name}/${tage}`) ({ gezeigt, daten } = gemerkt); if (!daten || gezeigt === `${name}/${tage}`) zeichnen(); if (name) holen(); };
  const setze = (neu) => { if (neu === name) return; name = neu; beginnen(); };
  beginnen();
  return {
    el: box, kopf, setze,
    aktionen: [gruppe('Zeitraum des Verlaufs', [['1', '24 Std'], ['7', '7 Tage'], ['30', '30 Tage'], ['365', '1 Jahr']], tage, (v) => { tage = v; onwahl?.({ tage, tabelle }); holen(); }), tabellenknopf(tabelle, (an) => { tabelle = an; onwahl?.({ tage, tabelle }); zeichnen(); })],
    nachziehen() { if (name && faellig()) holen(); },
  };
}

/** Öffnet die Details eines Kanals. */
export function kanalBlatt(name) {
  let zeit = 'today', punkte = null, geladen = '', fehler = false; // geladen: Zeitraum, zu dem punkte gehört
  const faellig = takt(() => kanalVon(name)?.points);
  const bild = h('div', { class: 'kb-bild' }), wer = h('div', { class: 'kb-wer' }), konto = h('p', { class: 'kb-konto' }), aktionen = h('div', { class: 'kb-aktionen' }), summenfeld = h('p', { class: 'kb-summe' }), hin = h('div'), problem = h('div');
  const balken = herkunftsbalken(), aufstellung = herkunftsliste({ anzahl: true }), verlauf = kanalVerlauf(name);
  const holen = async () => {
    const z = zeit;
    try { const d = await api(`points/${z}`); if (z !== zeit) return; punkte = d.rows[name] ?? {}; geladen = z; fehler = false; zeigePunkte(); } catch { if (z !== zeit) return; fehler = geladen !== z; if (fehler) punkte = null; zeigePunkte(); }
  };
  const zeigePunkte = () => {
    wenn(problem, [fehler], () => fehler && ladefehler('Die Herkunft der Punkte', () => { fehler = false; zeigePunkte(); holen(); }));
    balken.setze(punkte); balken.hidden = fehler; aufstellung.setze(punkte); const n = summe(punkte);
    summenfeld.replaceChildren(h('b', {}, punkte ? signed(n) : '–'), h('span', { class: 'leise' }, zeit === 'today' ? ' Punkte heute' : zeit === 'all' ? ' Punkte insgesamt' : ` Punkte in ${zeit} Tagen`));
  };
  const zeigen = () => {
    const s = kanalVon(name), platz = S.state.status === 'running' && S.state.slots?.some((p) => p.name === name), laedt = S.state.status === 'loading' && s && !s.online && !s.points;
    wenn(bild, [Boolean(s?.avatar)], () => profilbild(name, { bild: s?.avatar, groesse: 'l' }));
    wenn(wer, [s?.online, s?.title, s?.game, s?.viewers, platz, laedt, !s], () => [
      h('div', { class: 'chips' }, s?.online ? etikett('Live', 'live', 'sensors') : etikett(!s ? 'Unbekannt' : laedt ? 'Lädt noch' : 'Offline'), platz && etikett('Wird gerade geschaut', 'primaer', 'visibility')),
      s?.online && s.title && h('p', {}, s.title), s?.online && h('p', { class: 'leise' }, [s.game, s.viewers != null && `${nf.format(s.viewers)} Zuschauer`].filter(Boolean).join(' · ')),
      !s && h('p', { class: 'leise' }, 'Der Miner kennt diesen Kanal gerade nicht.')]);
    konto.replaceChildren(h('b', {}, s && !laedt ? nf.format(s.points) : '–'), h('span', { class: 'leise' }, ' Punkte auf dem Konto'));
    const weg = S.draft.blacklist.includes(name);
    wenn(aktionen, [weg], () => [
      knopf('Auf Twitch öffnen', { icon: 'open_in_new', href: `https://www.twitch.tv/${encodeURIComponent(name)}`, target: '_blank', rel: 'noreferrer' }),
      knopf('Anpassen', { icon: 'tune', title: 'Eigene Regeln nur für diesen Kanal', onclick: () => { schliessen(); kanalAnpassen(name); } }),
      weg ? knopf('Nicht mehr ignorieren', { icon: 'undo', art: 'umriss', onclick: () => { zurueckholen(name); schliessen(); hinweisSpeichern(`${name} wird wieder beachtet`); } })
        : knopf('Ignorieren', { icon: 'block', art: 'umriss', title: 'Diesen Kanal nicht mehr schauen', onclick: () => { kanalIgnorieren(name); schliessen(); hinweisSpeichern(`${name} wird nicht mehr geschaut`); } })]);
    wenn(hin, [weg], () => weg && hinweis('Dieser Kanal wird ignoriert.', { ton: 'info' }));
    if (faellig()) holen(); verlauf.nachziehen();
  };
  const { box, schliessen } = blatt(name, () => [
    h('div', { class: 'kb-kopf' }, bild, wer), hin, konto, aktionen,
    h('section', { class: 'kb-teil' }, h('h3', {}, 'Herkunft der Punkte'), gruppe('Zeitraum der Punkte', ZEITWAHL, zeit, (v) => { zeit = v; holen(); }, { klasse: 'voll' }), summenfeld, problem, balken, aufstellung),
    h('section', { class: 'kb-teil' }, h('div', { class: 'kb-zeile' }, h('h3', {}, 'Punkteverlauf'), verlauf.kopf), h('div', { class: 'kb-zeile' }, verlauf.aktionen), verlauf.el),
  ], { klasse: 'kanalblatt', onclose: () => ab.forEach((fn) => fn()) });
  const ab = [auf('stand', zeigen), auf('entwurf', zeigen)];
  zeigePunkte(); zeigen();
  return box;
}
const hinweisSpeichern = (text) => meldung(`${text}, sobald du speicherst.`);
/** Nimmt einen Kanal von der Ignorierliste. War er vorher ein Favorit, kommt er mit seinen Regeln an dieselbe Stelle zurück. */
export function zurueckholen(name) {
  S.draft.blacklist = S.draft.blacklist.filter((n) => n !== name);
  const i = S.saved.streamers.findIndex((s) => s.username === name);
  if (i >= 0 && !S.draft.streamers.some((s) => s.username === name)) S.draft.streamers.splice(i, 0, structuredClone(S.saved.streamers[i]));
  geaendert();
}
