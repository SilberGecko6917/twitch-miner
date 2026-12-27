// Übersicht: die zwei Plätze, die heutigen Punkte, Verlauf und Kanalliste.
import { h, api, nf, signed, dauer, vorZeit, wenn, download, stempel, same } from '../dom.js';
import { S, dropStand, fertigGeladen, geschaut, jetzt } from '../zustand.js';
import { SOURCES } from '../texte.js';
import { icon, knopf, iconknopf, gruppe, chip, etikett, auswahl, suchfeld, abschnitt, karte, menue } from '../ui.js';
import { profilbild, formflaeche, form, formVon, laden, welle } from '../formen.js';
import { speicher } from '../farbe.js';
import { herkunftsbalken, herkunftsliste, summe, tagebalken, alsTabelle, tabellenknopf } from '../diagramme.js';
import { ZEITEN, ZEITWAHL, kanalBlatt, kanalVerlauf, kanalVon, ladefehler, takt, tabelleZeigen } from '../kanalblatt.js';
import { steuern } from '../app.js';

const BONUS = 15 * 60, STUECK = 60; // Sekunden zwischen zwei Boni; so viele Kanäle kommen auf einmal in die Liste
/** Was du auf der Seite eingestellt hast und was zuletzt geladen wurde. Bleibt beim Wechseln der Seite erhalten. */
const A = { tage: '14', tageTabelle: false, verlauf: { tage: '7', tabelle: false }, kanal: '', zeit: speicher('zeitraum') in ZEITEN ? speicher('zeitraum') : 'today', suche: '', sicht: 'alle', nach: 'live', ab: true, anzahl: STUECK };
const D = { tage: null, punkte: null }; // spanne und zeit sagen, wozu die Daten gehören; tageFehler und punkteFehler, dass es für die Auswahl keine gibt
let el = {};

// --- Die zwei Plätze ------------------------------------------------------------
const GRUND = {
  streak: ['Streak offen', 'local_fire_department', 'weil hier noch ein Streak-Bonus offen ist'], drops: ['Drop läuft', 'redeem', 'weil hier eine Drop-Kampagne läuft'],
  order: ['Reihenfolge', 'format_list_numbered', 'weil der Kanal in der Reihenfolge vorne steht'], points: ['Punktestand', 'savings', 'wegen des Punktestands'], subscribed: ['Abo', 'star', 'weil dein Abo hier mehr Punkte bringt'],
};
const RUHE = {
  loading: ['', 'Gleich geht es los', 'Sobald alle Kanäle geladen sind, siehst du hier, wer die zwei Plätze bekommt.'], starting: ['', 'Der Miner startet', 'Gleich werden die Kanäle geladen.'], stopping: ['', 'Der Miner wird beendet', 'Das dauert ein paar Sekunden.'],
  login: ['key', 'Wartet auf deine Anmeldung', 'Sobald du den Code bei Twitch eingegeben hast, belegt der Miner hier seine zwei Plätze.'], error: ['error', 'Gerade wird nichts geschaut', 'Der Miner startet, sobald die Einstellungen stimmen.'],
  paused: ['pause', 'Gestoppt', 'Kein Kanal wird geschaut, es kommen keine Punkte dazu.'], offline: ['cloud_off', 'Keine Verbindung zum Miner', ''],
  niemand: ['tv_off', 'Gerade ist niemand live', 'Beide Plätze sind frei. Sobald ein Kanal startet, erscheint er hier.'], wahl: ['', 'Der Miner wählt gerade aus', ''],
  abgelehnt: ['key', 'Gerade wird nichts geschaut', 'Der Miner wartet, bis du dich neu bei Twitch anmeldest.'],
  neu: ['live_tv', 'Hier stehen bald deine zwei Kanäle', 'Twitch zählt höchstens zwei Streams gleichzeitig. Hier siehst du, wer die beiden Plätze hat, warum, und was es bringt.'],
};
const ruhigeBewegung = matchMedia('(prefers-reduced-motion: reduce)');
/** Verwandelt die Form eines Profilbilds in die des nächsten Kanals. */
function verwandeln(bild, von, nach) {
  if (ruhigeBewegung.matches || von === nach) return;
  const zahlen = (g) => form(g).match(/[\d.]+/g).map(Number), a = zahlen(von), b = zahlen(nach), pfade = bild.querySelectorAll('path'), start = performance.now();
  const schritt = (t) => {
    const k = Math.min(1, Math.max(0, t - start) / 650), f = k === 1 ? 1 : 1 - Math.exp(-6 * k) * Math.cos(7 * k), p = [];
    for (let i = 0; i < a.length; i += 2) p.push(`${(a[i] + (b[i] - a[i]) * f).toFixed(2)} ${(a[i + 1] + (b[i + 1] - a[i + 1]) * f).toFixed(2)}`);
    for (const x of pfade) x.setAttribute('d', `M${p.join('L')}Z`);
    if (k < 1 && bild.isConnected) requestAnimationFrame(schritt);
  };
  requestAnimationFrame(schritt);
}
/** Eine Karte. setze(platz | null) tauscht nur, was sich geändert hat; tick() läuft jede Sekunde. */
function platzkarte() {
  const box = h('article', { class: 'ue-platz' });
  let platz, name, teile = {}, bonus = null;
  const besetzt = () => {
    const bild = h('div', { class: 'ue-platz-bild' }), zeit = h('span'), bonustext = h('span', { class: 'ue-platz-bonus' }), balken = welle(0, { text: 'Zeit bis zum nächsten Bonus' }), dropwelle = welle(0, { text: 'Fortschritt beim Drop', bewegt: false });
    teile = { bild, titel: h('p', { class: 'einzeilig' }), spiel: h('p', { class: 'einzeilig ue-platz-spiel' }), grund: h('div', { class: 'ue-platz-grund' }), drop: h('div', { class: 'ue-platz-drop' }), dropwelle, dropzahl: h('span'), zeit, bonustext, balken };
    return [h('div', { class: 'ue-platz-kopf' }, bild, h('div', { class: 'ue-platz-text' }, h('h2', {}, h('button', { type: 'button', class: 'ue-platz-name', title: `Details zu ${name}`, onclick: () => kanalBlatt(name) }, name)), teile.titel, teile.spiel, teile.grund)),
      h('div', { class: 'ue-platz-fuss' }, teile.drop, h('div', { class: 'ue-platz-zeile' }, h('span', {}, zeit, h('span', { class: 'ue-wort' }, ' geschaut')), bonustext), balken)];
  };
  box.setze = (neu) => {
    const vorher = name, erstes = platz === undefined; platz = neu; name = neu?.name;
    if (erstes || name !== vorher) {
      box.classList.toggle('ue-frei', !neu); bonus = null; box.replaceChildren(...(neu ? besetzt() : [frei()]));
      if (!erstes) { box.classList.remove('ue-wechselt'); void box.offsetWidth; box.classList.add('ue-wechselt'); }
    }
    if (!neu) return void (box.querySelector('.ue-leer p').textContent = freitext());
    const avatar = Boolean(kanalVon(name)?.avatar);
    if (wenn(teile.bild, avatar, () => profilbild(name, { bild: avatar, groesse: 'xl' })) && vorher && name !== vorher) verwandeln(teile.bild.firstChild, formVon(vorher), formVon(name));
    teile.titel.textContent = neu.title || 'Ohne Titel'; teile.titel.title = neu.title ?? '';
    teile.spiel.textContent = [neu.game, neu.viewers != null && `${nf.format(neu.viewers)} Zuschauer`].filter(Boolean).join(' · ');
    wenn(teile.grund, neu.reason, () => { const [text, i, weil] = GRUND[neu.reason] ?? ['Wird geschaut', 'visibility', '']; const e = etikett(text, 'leise', i); e.title = `Wird geschaut, ${weil}`; return e; });
    if (neu.next_bonus_at) bonus = neu.next_bonus_at; else if (bonus && jetzt() - bonus > 300) bonus = null; // fällig heißt: gerade wird er eingesammelt
    box.tick();
  };
  box.tick = () => {
    if (!platz) return;
    const minuten = geschaut(platz), rest = bonus ? bonus - jetzt() : null, schreibe = (e, t) => { if (e.textContent !== t) e.textContent = t; };
    schreibe(teile.zeit, dauer(minuten * 60));
    const bis = rest === null ? [minuten < 15 ? 'Erster Bonus folgt' : 'Bonus alle 15 Min'] : rest <= 0 ? ['Bonus ist fällig'] : rest > 60 ? ['Bonus in ', Math.ceil(rest / 60), ' Min'] : ['Bonus in ', Math.ceil(rest), ' Sek'];
    wenn(teile.bonustext, bis, () => bis.map((x) => (typeof x === 'number' ? h('span', { class: 'ziffern' }, x) : x)));
    teile.balken.setze(rest === null ? (minuten < 15 ? minuten / 15 : 0) : 1 - rest / BONUS);
    const d = platz.drop, stand = d && dropStand(d, platz); teile.drop.hidden = !d;
    if (!d) return;
    wenn(teile.drop, [d.name, d.campaign, d.required, stand?.geschaetzt], () => [icon('redeem', { voll: true }), h('div', { class: 'ue-platz-zeile' }, h('b', { class: 'einzeilig', title: d.campaign }, d.name), teile.dropzahl), stand ? teile.dropwelle : h('p', { class: 'klein' }, 'Twitch zeigt den Fortschritt nicht')]);
    schreibe(teile.dropzahl, stand?.text ?? `${nf.format(d.required)} Min nötig`); if (stand) teile.dropwelle.setze(stand.anteil);
    teile.dropzahl.title = stand?.geschaetzt ? 'Twitch zeigt den genauen Fortschritt nicht. Geschätzt aus der Zeit in diesem Stream.' : '';
  };
  return box;
}
const frei = () => h('div', { class: 'ue-leer' }, formflaeche('klee4', icon('live_tv')), h('div', {}, h('h2', {}, 'Platz frei'), h('p')));
/** Kanäle, die live sind und gerade nicht geschaut werden. */
const wartend = () => { const an = new Set((S.state.slots ?? []).map((s) => s.name)); return (S.state.streamers ?? []).filter((s) => s.online && !an.has(s.name)).length; };
/** Warum der Platz frei ist. Wartet noch jemand, ist er nur für einen Moment leer. */
const freitext = () => { const n = wartend(); return n ? `${n > 1 ? `${nf.format(n)} weitere Kanäle sind` : 'Ein weiterer Kanal ist'} live. Der Miner wählt gleich aus.` : 'Gerade ist kein weiterer Kanal live. Der nächste, der startet, rückt hier nach.'; };
let belegung = [null, null];
function zeigePlaetze() {
  const st = S.state, box = el.plaetze, lage = !S.saved.username ? 'neu' : st.login_problem && st.status === 'running' && !st.slots?.length ? 'abgelehnt' : st.status !== 'running' || st.slots?.length ? st.status : wartend() ? 'wahl' : 'niemand';
  if (lage !== 'running') {
    belegung = [null, null]; box.classList.add('ue-ruht');
    const [i, titel, text] = RUHE[lage] ?? RUHE.offline, seit = lage === 'offline' && st.heartbeat ? `Zuletzt gemeldet: ${vorZeit(st.heartbeat, jetzt())}. Was er gerade schaut, ist unbekannt.` : lage === 'wahl' ? `${nf.format(wartend())} ${wartend() > 1 ? 'Kanäle sind' : 'Kanal ist'} live. Gleich siehst du hier, wer die zwei Plätze bekommt.` : text;
    wenn(box, [lage, seit], () => h('div', { class: 'ue-ruhe' }, i ? formflaeche(lage === 'neu' ? 'sonne' : 'keks9', icon(i, { voll: true })) : laden(titel, 'l'), h('div', {}, h('h2', {}, titel), h('p', {}, seit), lage === 'paused' && knopf('Miner starten', { icon: 'play_arrow', art: 'voll', groesse: 'm', onclick: () => steuern('start', 'Der Miner startet.') }))));
    return;
  }
  // Jeder Kanal behält seine Karte, solange er geschaut wird. So bewegt sich nur die, die wechselt.
  const da = (st.slots ?? []).slice(0, 2), namen = da.map((s) => s.name);
  belegung = belegung.map((n) => (namen.includes(n) ? n : null));
  for (const n of namen) if (!belegung.includes(n)) belegung[belegung.indexOf(null)] = n;
  if (box.dataset.key !== 'laeuft') { box.dataset.key = 'laeuft'; box.classList.remove('ue-ruht'); box.replaceChildren(platzkarte(), platzkarte()); }
  [...box.children].forEach((k, i) => k.setze(da.find((s) => s.name === belegung[i]) ?? null));
}

// --- Heute ------------------------------------------------------------------------
const heute = () => { const von = {}; const tag = D.tage?.days[D.tage.today]; for (const [k] of SOURCES) if (tag?.[k]) von[k] = tag[k]; return D.tage && von; };
/** Zählt eine große Zahl zum neuen Wert hoch. */
function zaehle(ziel, wert) {
  const alt = ziel.wert; ziel.wert = wert;
  if (alt === wert) return;
  if (alt === undefined || ruhigeBewegung.matches) { ziel.textContent = signed(wert); return; }
  const start = performance.now(), schritt = (t) => { if (ziel.wert !== wert) return; const k = Math.min(1, Math.max(0, t - start) / 600); ziel.textContent = signed(Math.round(alt + (wert - alt) * (1 - (1 - k) ** 3))); if (k < 1) requestAnimationFrame(schritt); };
  requestAnimationFrame(schritt);
}
function zeigeHeute() {
  el.verlaeufe.hidden = el.kanaele.hidden = !S.state.streamers?.length && !Object.keys(D.tage?.days ?? {}).length; // ganz neu: noch gibt es nichts zu zeigen
  const von = heute(), st = S.state, liste = st.streamers ?? [], fertig = fertigGeladen(), live = liste.filter((s) => s.online).length;
  if (von) { zaehle(el.zahl, summe(von)); el.balken.setze(von); el.aufstellung.setze(von); el.nichts.hidden = Object.keys(von).length > 0; } else el.zahl.textContent = '–';
  wenn(el.fakten, [st.status, liste.reduce((a, s) => a + s.points, 0), live, fertig, st.uptime_since && Math.floor((jetzt() - st.uptime_since) / 60)], () => {
    const fakt = (name, wert, title) => h('div', { title }, h('dt', {}, name), h('dd', {}, wert));
    return [fakt('Punkte gesamt', fertig ? nf.format(liste.reduce((a, s) => a + s.points, 0)) : '–', 'Kontostände aller Kanäle zusammen'),
      fakt('Kanäle live', fertig && st.status !== 'offline' ? [nf.format(live), h('small', {}, ` von ${nf.format(fertig)}`)] : '–'),
      fakt('Läuft seit', st.uptime_since && ['running', 'loading'].includes(st.status) ? dauer(jetzt() - st.uptime_since) : '–', 'Zeit ohne längere Pause. Neustarts und Updates zählen nicht als Pause.')];
  });
}

// --- Punkte pro Tag -----------------------------------------------------------------
async function holeTage() {
  const n = A.tage; el.tage.classList.toggle('dia-wartet', Boolean(D.tage) && D.spanne !== n);
  try { const d = await api(`daily?days=${n}`); if (n !== A.tage) return; if (D.spanne === n && !D.tageFehler && same(d, D.tage)) return; Object.assign(D, { tage: d, spanne: n, tageFehler: false }); zeigeHeute(); zeigeTage(); } catch { if (n === A.tage) { D.tageFehler = D.spanne !== n; zeigeTage(); } } finally { if (n === A.tage) el.tage.classList.remove('dia-wartet'); }
}
function zeigeTage() {
  if (D.tageFehler) { el.tagesumme.textContent = ''; return void wenn(el.tage, 'fehler', () => h('div', { class: 'dia-leer' }, ladefehler('Das Diagramm', () => { D.tageFehler = false; wenn(el.tage, 'laedt', () => h('div', { class: 'dia-leer' }, laden('Punkte werden geladen'))); holeTage(); }))); }
  if (!D.tage) return void wenn(el.tage, 'laedt', () => h('div', { class: 'dia-leer' }, laden('Punkte werden geladen')));
  const ende = D.tage.today && new Date(`${D.tage.today}T12:00`), n = Number(D.spanne);
  const tage = ende ? Array.from({ length: n }, (_, i) => { const d = new Date(ende); d.setDate(d.getDate() - (n - 1 - i)); const von = D.tage.days[d.toLocaleDateString('sv-SE')]; return { d, von: von ?? {}, bekannt: Boolean(von) }; }) : [];
  const bekannt = tage.filter((t) => t.bekannt), arten = SOURCES.filter(([k]) => bekannt.some((t) => t.von[k]?.[0])), ganz = bekannt.reduce((a, t) => a + summe(t.von), 0);
  el.tagesumme.textContent = arten.length ? `${signed(ganz)} ${bekannt.length > 1 ? `an ${bekannt.length} Tagen, im Schnitt ${signed(Math.round(ganz / bekannt.length))}` : 'am ersten Tag'}` : '';
  if (!arten.length) return void wenn(el.tage, 'leer', () => h('div', { class: 'dia-leer' }, h('p', { class: 'leise' }, 'Hier wächst mit den ersten Punkten ein Balken pro Tag.')));
  if (A.tageTabelle) return void tabelleZeigen(el.tage, ['tabelle', D.tage, n], () => alsTabelle(['Tag', 'Summe', ...arten.map(([, name]) => name)], [...bekannt].reverse().map((t) => [t.d.toLocaleDateString('de-DE'), signed(summe(t.von)), ...arten.map(([k]) => signed(t.von[k]?.[0] ?? 0))]), 1));
  wenn(el.tage, ['balken', arten.map(([k]) => k)], () => [el.tagebild, h('ul', { class: 'dia-legende' }, arten.map(([k, name, erklaerung]) => h('li', { title: erklaerung }, h('i', { class: `dia-farbe q-${k}` }), name)))]);
  el.tagebild.setze({ tage, arten: arten.map(([k]) => k) });
}
/** Der Kanal im Verlauf: der gewählte, sonst der erste, der geschaut wird, sonst der mit den meisten Punkten. */
function zeigeVerlauf() {
  const fertig = (S.state.streamers ?? []).slice(0, fertigGeladen()), plaetze = (S.state.slots ?? []).map((s) => s.name);
  if (!fertig.length) return;
  if (!A.kanal || !fertig.some((s) => s.name === A.kanal)) A.kanal = plaetze[0] ?? [...fertig].sort((a, b) => b.points - a.points)[0].name;
  if (el.kanalwahl.dataset.kanal !== A.kanal || !el.kanalwahl.contains(document.activeElement)) wenn(el.kanalwahl, [A.kanal, plaetze, fertig.map((s) => s.name), Boolean(kanalVon(A.kanal)?.avatar)], () => {
    const rest = fertig.map((s) => s.name).filter((n) => !plaetze.includes(n)).sort((a, b) => a.localeCompare(b));
    return [profilbild(A.kanal, { bild: kanalVon(A.kanal)?.avatar }), auswahl([...plaetze.filter((n) => fertig.some((s) => s.name === n)), ...rest].map((n) => [n, n]), A.kanal, (n) => { A.kanal = n; zeigeVerlauf(); el.kanalwahl.querySelector('select')?.focus(); }, { 'aria-label': 'Kanal für den Verlauf' }), iconknopf('info', 'Details zum Kanal', { onclick: () => kanalBlatt(A.kanal) })];
  });
  el.kanalwahl.dataset.kanal = A.kanal; el.verlauf.setze(A.kanal);
}

// --- Kanalliste ---------------------------------------------------------------------
const SICHTEN = { alle: ['Alle', () => true], live: ['Live', (s) => s.online], offline: ['Offline', (s) => s.fertig && !s.online], laedt: ['Lädt noch', (s) => !s.fertig] };
const SORTEN = () => ({ live: 'Live zuerst', name: 'Name', points: 'Kontostand', sum: `Punkte ${ZEITEN[A.zeit] === 'Heute' ? 'heute' : ZEITEN[A.zeit].toLowerCase()}`, ...Object.fromEntries(SOURCES.map(([k, name]) => [k, name])) });
const zeilen = new Map(); // Kanal → fertige Zeile. Nur geänderte werden neu gefüllt, das Profilbild bleibt stehen.
let gefunden = [], art = '';
async function holePunkte() {
  const z = A.zeit; el.liste.classList.toggle('dia-wartet', Boolean(D.punkte) && D.zeit !== z);
  try { const d = await api(`points/${z}`); if (z !== A.zeit) return; Object.assign(D, { punkte: d, zeit: z, punkteFehler: false }); zeigeListe(); } catch { if (z === A.zeit) { D.punkteFehler = D.zeit !== z; zeigeListe(); } } finally { if (z === A.zeit) el.liste.classList.remove('dia-wartet'); }
}
/** Erster Klick: größte zuerst, zweiter: umgekehrt, dritter: wieder Live zuerst. */
function sortiere(k) {
  const zuerst = k !== 'name';
  if (A.nach !== k) Object.assign(A, { nach: k, ab: zuerst }); else if (A.ab === zuerst && k !== 'live') A.ab = !zuerst; else Object.assign(A, { nach: 'live', ab: true });
  zeigeListe();
}
const menge = (n, mal) => (n || mal ? [h('span', { class: n < 0 ? 'negativ' : '' }, signed(n)), mal > 0 && h('small', {}, `${nf.format(mal)}×`)] : h('span', { class: 'kl-null' }, '0'));
const wo = (s) => (S.draft.blacklist.includes(s.name) ? 'Wird ignoriert' : s.online ? [s.game, s.viewers != null && `${nf.format(s.viewers)} Zuschauer`].filter(Boolean).join(' · ') || 'Live' : s.fertig ? 'Offline' : 'Lädt noch');
/** Tabelle, breite Tabelle mit Streamtitel oder Liste, je nach Platz. */
const passend = () => { const b = el.liste.parentElement.clientWidth; return b >= 1240 ? 'weit' : b >= 960 ? 'tabelle' : 'liste'; };
function zeigeListe() {
  const roh = S.state.streamers ?? [], fertig = fertigGeladen(), dran = new Set((S.state.slots ?? []).map((s) => s.name)), punkte = D.punkteFehler ? null : D.punkte;
  wenn(el.problem, [D.punkteFehler], () => D.punkteFehler && ladefehler('Die Herkunft der Punkte', () => { D.punkteFehler = false; holePunkte(); }));
  const alle = roh.map((s, i) => { const von = punkte?.rows[s.name] ?? {}, z = { ...s, von, bekannt: Boolean(punkte), fertig: i < fertig, dran: dran.has(s.name), sum: 0 }; for (const [k] of SOURCES) { z[k] = von[k]?.[0] ?? 0; z.sum += z[k]; } return z; });
  const zahl = (k) => alle.filter(SICHTEN[k][1]).length;
  if (A.sicht === 'laedt' && !zahl('laedt')) A.sicht = 'alle';
  for (const [k, c] of Object.entries(el.sichten)) { const n = zahl(k), t = `${SICHTEN[k][0]} ${nf.format(n)}`; c.hidden = k === 'laedt' && !n; c.setAttribute('aria-pressed', String(A.sicht === k)); if (c.lastChild.textContent !== t) c.lastChild.textContent = t; }
  const q = A.suche.trim().toLowerCase(), live = (a, b) => b.online - a.online || b.fertig - a.fertig || b.sum - a.sum || b.points - a.points;
  const nach = A.nach === 'live' ? live : A.nach === 'name' ? (a, b) => b.name.localeCompare(a.name) : (a, b) => b[A.nach] - a[A.nach] || live(a, b);
  gefunden = alle.filter((s) => SICHTEN[A.sicht][1](s) && s.name.includes(q)).sort(A.ab ? nach : (a, b) => nach(b, a));
  el.seit.textContent = punkte?.since && A.zeit !== 'today' ? `Punkte und Herkunft, aufgezeichnet seit ${new Date(punkte.since).toLocaleDateString('de-DE')}.` : 'Punkte und Herkunft je Kanal.';
  el.csv.disabled = !gefunden.length || !punkte; el.sortieren.title = `Sortieren: ${SORTEN()[A.nach]}`;
  el.leer.hidden = gefunden.length > 0; el.liste.hidden = !gefunden.length;
  if (!gefunden.length) { el.leer.textContent = roh.length ? 'Kein Kanal passt zu dieser Auswahl.' : 'Sobald der Miner Kanäle geladen hat, erscheinen sie hier.'; el.mehr.hidden = true; return; }

  const neu = passend();
  if (neu !== art || !el.koerper?.isConnected) { art = neu; zeilen.clear(); el.liste.className = `kl als-${art}`; el.liste.replaceChildren(...(art === 'liste' ? listeBauen() : tabelleBauen())); el.sortieren.hidden = art !== 'liste'; }
  const ganz = (k) => gefunden.reduce((a, s) => a + s[k], 0), mal = (k) => gefunden.reduce((a, s) => a + (s.von[k]?.[1] ?? 0), 0), anzahl = `${nf.format(gefunden.length)} ${gefunden.length === 1 ? 'Kanal' : 'Kanäle'}`;
  wenn(el.summen, [art, A.zeit, anzahl, Boolean(punkte), ganz('points'), ganz('sum'), SOURCES.map(([k]) => [ganz(k), mal(k)])], () => (art === 'liste'
    ? [h('span', { class: 'mitte' }, h('span', { class: 'titel' }, anzahl)), h('span', { class: 'hinten' }, h('span', { class: 'kl-werte' }, h('b', {}, `${punkte ? signed(ganz('sum')) : '–'} ${{ today: 'heute', all: 'insgesamt' }[A.zeit] ?? `in ${A.zeit} Tagen`}`), h('span', { class: 'leise' }, `${nf.format(ganz('points'))} auf dem Konto`)))]
    : [h('th', { scope: 'row' }, anzahl), art === 'weit' && h('td'), h('td', {}, nf.format(ganz('points'))), h('td', {}, punkte ? menge(ganz('sum')) : '–'), SOURCES.map(([k]) => h('td', {}, punkte ? menge(ganz(k), mal(k)) : '–'))]));
  if (el.kopf) for (const th of el.kopf.children) { const k = th.dataset.nach, an = k === A.nach; if (!k) continue; if (an) th.setAttribute('aria-sort', A.ab ? 'descending' : 'ascending'); else th.removeAttribute('aria-sort'); th.classList.toggle('auf', an && !A.ab); if (k === 'sum') th.querySelector('span').textContent = ZEITEN[A.zeit]; }

  const fokus = document.activeElement, reihen = gefunden.slice(0, A.anzahl).map(zeileFuer);
  reihen.forEach((r, i) => { if (el.koerper.children[i] !== r) el.koerper.insertBefore(r, el.koerper.children[i] ?? null); });
  while (el.koerper.children.length > reihen.length) el.koerper.lastChild.remove();
  if (fokus !== document.activeElement && fokus?.isConnected && el.koerper.contains(fokus)) fokus.focus({ preventScroll: true });
  const rest = gefunden.length - reihen.length; el.mehr.hidden = rest <= 0; el.mehr.lastChild.textContent = `Weitere ${nf.format(Math.min(STUECK, rest))} von ${nf.format(rest)} zeigen`;
}
function tabelleBauen() {
  const th = (k, name, title) => h('th', { scope: 'col', title, dataset: k ? { nach: k } : {} }, k ? h('button', { type: 'button', onclick: () => sortiere(k) }, icon('arrow_downward'), h('span', {}, name)) : name);
  el.kopf = h('tr', { class: 'kl-kopf' }, th('name', 'Kanal'), art === 'weit' && th('', 'Stream'), th('points', 'Kontostand', 'Aktueller Kontostand'), th('sum', ZEITEN[A.zeit], 'Alle Quellen zusammen'), SOURCES.map(([k, name, title]) => th(k, name, title)));
  el.summen = h('tr', { class: 'kl-summen' }); el.koerper = h('tbody', { onclick: (e) => { const r = e.target.closest('tr'); if (r && !e.target.closest('button') && !getSelection().toString()) kanalBlatt(r.dataset.name); } });
  return [h('table', {}, h('caption', { class: 'unsichtbar' }, 'Kanäle mit Kontostand und Herkunft der Punkte'), h('thead', {}, el.kopf, el.summen), el.koerper)];
}
function listeBauen() {
  el.kopf = null; el.summen = h('div', { class: 'zeile kl-summen' }); el.koerper = h('div', { class: 'liste' });
  return [el.summen, el.koerper];
}
function zeileFuer(s) {
  let z = zeilen.get(s.name);
  if (!z) {
    const auf = () => kanalBlatt(s.name);
    z = art === 'liste' ? h('button', { type: 'button', class: 'zeile klickbar', onclick: auf }) : h('tr', { dataset: { name: s.name } });
    z.bild = h('span', { class: 'kl-bild' }); z.name = h('button', { type: 'button', class: 'kl-name', onclick: auf }, s.name); zeilen.set(s.name, z); // bleibt stehen, damit der Fokus nach dem Schließen der Details zurückfindet
  }
  const strom = wo(s); z.bild.classList.toggle('live', s.online); wenn(z.bild, Boolean(s.avatar), () => profilbild(s.name, { bild: s.avatar }));
  const key = JSON.stringify([strom, s.dran, s.fertig, s.bekannt, s.points, s.von, art === 'weit' && s.title, A.zeit]);
  if (z.dataset.stand === key) return z;
  z.dataset.stand = key;
  const punkte = s.fertig ? nf.format(s.points) : '–', auge = s.dran && icon('visibility', { voll: true, klasse: 'kl-auge' });
  if (art === 'liste') z.replaceChildren(h('span', { class: 'vorn' }, z.bild), h('span', { class: 'mitte' }, h('span', { class: 'titel' }, s.name, auge), h('span', { class: `text einzeilig ${s.online ? 'an' : ''}` }, s.online && !strom.endsWith('ignoriert') ? [s.dran ? 'Wird geschaut' : 'Live', s.game].filter(Boolean).join(' · ') : strom)), h('span', { class: 'hinten' }, h('span', { class: 'kl-werte' }, h('b', { class: s.sum < 0 ? 'negativ' : s.sum ? '' : 'kl-null' }, s.sum ? signed(s.sum) : s.bekannt ? '0' : '–'), h('span', { class: 'leise' }, punkte))));
  else {
    const hatFokus = z.name === document.activeElement;
    z.replaceChildren(h('td', {}, h('div', { class: 'kl-kanal' }, z.bild, h('div', {}, h('div', { class: 'kl-titel' }, z.name, auge), h('div', { class: 'leise klein einzeilig' }, s.dran ? `Wird geschaut · ${strom}` : strom)))),
      ...(art === 'weit' ? [h('td', { class: 'kl-strom' }, h('div', { class: 'einzeilig', title: s.title ?? '' }, s.online ? s.title ?? '' : ''))] : []),
      h('td', {}, punkte), h('td', { class: 'kl-stark' }, s.bekannt ? menge(s.sum) : '–'), ...SOURCES.map(([k]) => h('td', {}, s.bekannt ? menge(s[k], s.von[k]?.[1]) : '–')));
    if (hatFokus) z.name.focus({ preventScroll: true });
  }
  return z;
}
function csv() {
  const kopf = ['Kanal', 'Live', 'Punkte', ZEITEN[A.zeit], ...SOURCES.flatMap(([, name]) => [name, `${name} Anzahl`])];
  const reihen = gefunden.map((s) => [s.name, s.online ? 'ja' : 'nein', s.points, s.sum, ...SOURCES.flatMap(([k]) => [s[k], s.von[k]?.[1] ?? 0])]);
  download(`twitch-punkte-${stempel()}.csv`, `﻿${[kopf, ...reihen].map((r) => r.join(';')).join('\r\n')}`, 'text/csv');
}

// --- Seite --------------------------------------------------------------------------
const gemessen = new ResizeObserver(() => { if (el.liste?.isConnected && passend() !== art) zeigeListe(); });
const nachladen = new IntersectionObserver((e) => { if (e.some((x) => x.isIntersecting)) mehr(); }, { rootMargin: '600px' });
function mehr() { if (gefunden.length <= A.anzahl) return; A.anzahl += STUECK; zeigeListe(); }
const punktestand = () => `${S.state.status}/${(S.state.streamers ?? []).reduce((a, s) => a + s.points, 0)}`;
let faelligeTage, faelligePunkte, uhr;

function bauen({ teil }) {
  el = {}; art = ''; zeilen.clear(); belegung = [null, null]; gemessen.disconnect(); nachladen.disconnect(); clearInterval(uhr);
  el.plaetze = h('section', { class: 'ue-plaetze', 'aria-label': 'Wird gerade geschaut' });
  uhr = setInterval(() => { if (!el.plaetze.isConnected) return clearInterval(uhr); if (!document.hidden && S.state.status === 'running') for (const k of el.plaetze.children) k.tick?.(); }, 1000);
  if (!S.saved.username) return el.plaetze;

  el.zahl = h('p', { class: 'ue-zahl' }); el.balken = herkunftsbalken(); el.aufstellung = herkunftsliste(); el.nichts = h('p', { class: 'leise', hidden: true }, 'Heute kam noch nichts dazu.'); el.fakten = h('dl', { class: 'ue-fakten' });
  const kopf = h('div', { class: 'ue-buehne' }, el.plaetze, h('section', { class: 'ue-heute', 'aria-label': 'Heute' }, h('div', { class: 'ue-heute-kopf' }, h('h2', {}, 'Heute'), el.zahl), h('div', { class: 'ue-woher' }, el.balken, el.aufstellung, el.nichts), el.fakten));

  el.tagebild = tagebalken(); el.tage = h('div', { class: 'dia-box' }); el.tagesumme = h('p', { class: 'leise' });
  el.kanalwahl = h('div', { class: 'ue-kanalwahl' }); el.verlauf = kanalVerlauf('', { ...A.verlauf, onwahl: (v) => { A.verlauf = v; } });
  el.verlaeufe = h('div', { class: 'ue-verlaeufe' },
    abschnitt('Punkte pro Tag', null, karte([h('div', { class: 'ue-verlauf-kopf' }, el.tagesumme), el.tage]), { id: 'tage', aktionen: [gruppe('Anzahl der Tage', [['7', '7 Tage'], ['14', '14 Tage'], ['30', '30 Tage'], ['90', '90 Tage']], A.tage, (v) => { A.tage = v; holeTage(); }), tabellenknopf(A.tageTabelle, (an) => { A.tageTabelle = an; zeigeTage(); })] }),
    abschnitt('Punkteverlauf', null, karte([h('div', { class: 'ue-verlauf-kopf' }, el.kanalwahl, el.verlauf.kopf), el.verlauf.el]), { id: 'verlauf', aktionen: el.verlauf.aktionen }));

  el.seit = h('p'); el.csv = iconknopf('download', 'Als CSV speichern, z. B. für Excel', { art: 'tonal', onclick: csv });
  el.sortieren = iconknopf('swap_vert', 'Sortieren', { art: 'tonal', klasse: 'kl-sortieren', 'aria-haspopup': 'menu', onclick: () => menue(el.sortieren, Object.entries(SORTEN()).map(([k, text]) => ({ text, icon: A.nach === k ? (k === 'live' ? 'check' : A.ab ? 'arrow_downward' : 'arrow_upward') : 'sort', onclick: () => sortiere(k) }))) });
  el.sichten = Object.fromEntries(Object.entries(SICHTEN).map(([k, [name]]) => [k, chip(name, { an: A.sicht === k, onclick: () => { A.sicht = k; A.anzahl = STUECK; zeigeListe(); } })]));
  el.liste = h('div', { class: 'kl' }); el.problem = h('div', { class: 'kl-problem' }); el.leer = h('p', { class: 'kl-leer leise', hidden: true }); el.mehr = knopf('Weitere zeigen', { klasse: 'kl-mehr', hidden: true, onclick: mehr });
  el.kanaele = abschnitt('Kanäle', null, [
    h('div', { class: 'kl-leiste' }, suchfeld('Kanal suchen', A.suche, (v) => { A.suche = v; A.anzahl = STUECK; zeigeListe(); }), h('div', { class: 'chips', role: 'group', 'aria-label': 'Auswahl' }, Object.values(el.sichten)), h('div', { class: 'kl-knoepfe' }, el.sortieren, el.csv)),
    el.problem, h('div', { class: 'kl-rahmen' }, el.liste, el.leer), el.mehr], { id: 'liste', aktionen: gruppe('Zeitraum der Punkte', ZEITWAHL, A.zeit, (v) => { A.zeit = speicher('zeitraum', v); holePunkte(); }, { klasse: 'kl-zeitraum' }) });
  el.kanaele.querySelector('.kopf').append(el.seit);

  gemessen.observe(el.liste.parentElement); nachladen.observe(el.mehr);
  faelligeTage = takt(punktestand); faelligePunkte = takt(punktestand);
  if (teil) setTimeout(() => document.getElementById(teil)?.scrollIntoView({ block: 'start' }));
  zeigeTage();
  return [kopf, el.verlaeufe, el.kanaele];
}
function stand() {
  zeigePlaetze();
  if (!S.saved.username) return;
  zeigeHeute(); zeigeVerlauf(); zeigeListe();
  if (faelligeTage()) holeTage(); if (faelligePunkte()) holePunkte(); el.verlauf.nachziehen();
}
export default { titel: 'Übersicht', icon: 'dashboard', intro: '', bauen, stand };
