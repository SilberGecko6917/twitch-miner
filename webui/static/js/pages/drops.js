// Drops: was gerade läuft, was der Miner davon schaut, was noch zu holen ist und was schon da ist.
import { api, datum, dauer, gruppiert, h, nf, svg, wenn } from '../dom.js';
import { S, dropStand, geaendert, geschaut } from '../zustand.js';
import { lebendig } from '../felder.js';
import { abschnitt, auswahl, chip, etikett, hinweis, icon, knopf, leer, liste, meldung, menue, suchfeld, zeile } from '../ui.js';
import { form, formVon, laden, profilbild, welle } from '../formen.js';

const INVENTAR = 'https://www.twitch.tv/drops/inventory', AKTIONEN = 'https://www.twitch.tv/drops/campaigns';
let daten = null, geholt = 0, fehler = '', jetztBox, aktionBox, offenBox, codeBox, daBox, uhren = [];
const suche = { text: '', spiel: '' };

async function lade() {
  geholt = Date.now();
  try { daten = await api('drops'); fehler = ''; } catch (e) { fehler = e.message; }
  zeichne();
}
const extern = (text, href, mehr = {}) => knopf(text, { href, target: '_blank', rel: 'noreferrer', icon: 'open_in_new', ...mehr });
const kanalLink = (n) => h('a', { href: `https://www.twitch.tv/${encodeURIComponent(n)}`, target: '_blank', rel: 'noreferrer' }, n);

let nr = 0;
/** Bild eines Drops in einer M3-Form. Ohne Bild oder bei einem Ladefehler bleibt das Geschenk. */
function dropbild(d, groesse = 'm', gestalt = formVon(d.name)) {
  const id = `drop${++nr}`, pfad = form(gestalt);
  return h('span', { class: `dropbild db-${groesse}`, 'aria-hidden': 'true' }, svg('svg', { viewBox: '0 0 100 100' }, svg('path', { d: pfad })), icon('redeem', { voll: true }),
    d.image && svg('svg', { viewBox: '0 0 100 100' }, svg('defs', {}, svg('clipPath', { id }, svg('path', { d: pfad }))), svg('path', { d: pfad }), svg('image', { href: d.image, width: 100, height: 100, preserveAspectRatio: 'xMidYMid slice', 'clip-path': `url(#${id})`, onerror: (e) => e.target.parentElement.remove() })));
}
const minuten = (n) => (n >= 60 ? `${dauer(n * 60)}`.replace(' 0 Min', '') : `${nf.format(n)} Min`);
/** „noch 8 Tage, bis 4. Januar“; die letzten zwei Tage mit Uhrzeit */
function bis(t) {
  if (!t) return '';
  const rest = t - Date.now() / 1000, std = Math.floor(rest / 3600), tag = datum(t * 1000, { day: 'numeric', month: 'long' }), uhr = new Date(t * 1000).toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' });
  return rest <= 0 ? 'gerade abgelaufen' : std >= 48 ? `noch ${Math.floor(std / 24)} Tage, bis ${tag}` : `noch ${std > 1 ? `${std} Stunden` : 'unter zwei Stunden'}, bis ${tag}, ${uhr} Uhr`;
}

// --- Läuft gerade ---------------------------------------------------------------
const gleich = (a, b) => a.name === b.name && a.campaign === b.campaign;
/** Was die Plätze gerade für einen Drop schauen; ergänzt um das, was /api/drops dazu weiß. */
const aufPlatz = () => (S.state.status === 'running' ? S.state.slots ?? [] : []).filter((s) => s.drop).map((s) => ({ game: s.game, ...(daten?.active.find((a) => gleich(a, s.drop)) ?? {}), ...s.drop, channel: s.name, minutes: s.drop.minutes ?? daten?.active.find((a) => gleich(a, s.drop))?.minutes ?? null }));
/** Voraussetzungen, damit der Miner Drops sammelt: [erfüllt, Titel, Text, Ziel] */
const voraussetzungen = () => {
  const an = S.draft.defaults.claim_drops, i = S.draft.priority.indexOf('DROPS');
  return [
    [an, '„Drops sammeln“ ist an', '„Drops sammeln“ ist aus', an ? 'Fertige Drops löst der Miner selbst ein.' : 'Ohne diese Einstellung kümmert sich der Miner nicht um Drops.', '#sammeln/was/claim_drops'],
    [i >= 0, `Die Regel „Drops“ steht im Vorrang an Stelle ${i + 1}`, 'Die Regel „Drops“ fehlt im Vorrang', i >= 0 ? 'Kanäle mit laufender Aktion bekommen einen der zwei Plätze.' : 'Ohne sie bekommen Kanäle mit laufender Aktion keinen Platz bevorzugt.', '#sammeln/vorrang/DROPS'],
  ];
};
const fehlt = () => voraussetzungen().filter(([ok]) => !ok).map(([, , titel, text, ziel]) => hinweis([h('b', {}, `${titel}. `), text], { ton: 'warnung', aktion: knopf('Dorthin', { href: ziel, art: 'text' }) }));

function held(d) {
  const weiter = daten.active.filter((a) => a.campaign === d.campaign && !gleich(a, d)).sort((a, b) => a.required - b.required);
  const stand = h('div', { class: 'drop-stand' }), zahl = h('b'), seit = h('span'), balken = welle(0, { text: `Fortschritt bei ${d.name}` });
  uhren.push(() => {
    const platz = S.state.slots?.find((s) => s.name === d.channel), s = dropStand(d, platz), m = platz ? geschaut(platz) : 0;
    wenn(stand, [Boolean(s), s?.geschaetzt], () => (!s ? h('p', {}, 'Wie weit der Drop ist, verrät Twitch dem Miner nicht.', seit) : [h('p', {}, zahl), balken, s.geschaetzt && h('p', { class: 'drop-schaetzung' }, 'Geschätzt aus der Zeit in diesem Stream.')]));
    if (s) { zahl.textContent = s.text; balken.setze(s.anteil); } else seit.textContent = m >= 1 ? ` In diesem Stream schaut er seit ${dauer(m * 60)}.` : '';
  });
  return h('article', { class: 'karte t-primaer drop-held' }, dropbild(d, 'xl', 'keks9'), h('header', {}, h('h3', {}, d.name), h('p', {}, `Aktion „${d.campaign}“${d.game ? ` in ${d.game}` : ''}`)), h('div', { class: 'drop-rest' },
    h('ul', { class: 'drop-daten' }, h('li', {}, profilbild(d.channel, { bild: Boolean(S.state.streamers?.find((s) => s.name === d.channel)?.avatar) }), h('span', {}, 'läuft auf ', kanalLink(d.channel))),
      h('li', {}, icon('timer'), h('span', {}, `${minuten(d.required)} zuschauen`)), d.ends_at && h('li', {}, icon('schedule'), h('span', {}, bis(d.ends_at)))),
    stand,
    weiter.length > 0 && h('div', { class: 'drop-danach' }, h('p', {}, 'Danach in dieser Aktion'), h('ul', {}, weiter.map((a) => h('li', {}, dropbild(a, 's'), h('span', {}, h('b', {}, a.name), h('span', {}, minuten(a.required)))))))));
}
const spielkonto = () => h('p', { class: 'leise drop-notiz' }, 'Kommt ein Drop nicht an? Für manche Spiele muss dein Spielkonto auf ', h('a', { href: AKTIONEN, target: '_blank', rel: 'noreferrer' }, 'twitch.tv/drops'), ' verbunden sein.');
function aktion(drops) {
  const [a] = drops, offen = drops.sort((x, y) => x.required - y.required);
  return liste([zeile(a.campaign, [a.game, a.channel && ['läuft auf ', kanalLink(a.channel)], bis(a.ends_at)].filter(Boolean).flatMap((x, i) => (i ? [h('br'), x] : [x])), { klasse: 'drop-kopf' }),
    ...offen.map((d) => zeile(d.name, d.minutes === null ? `${minuten(d.required)} zuschauen` : `${nf.format(d.minutes)} von ${nf.format(d.required)} Minuten geschafft`, { vorn: dropbild(d), unten: d.minutes !== null && welle(d.minutes / d.required, { text: `Fortschritt bei ${d.name}`, bewegt: false }) }))]);
}
const soGehts = () => liste([
  ...voraussetzungen().map(([ok, ja, nein, text, ziel]) => zeile(ok ? ja : nein, text, { vorn: icon(ok ? 'check' : 'warning', { voll: true, klasse: ok ? 'gut' : 'warnt' }), href: ziel, hinten: icon('chevron_right') })),
  zeile('Einer deiner Favoriten oder gefolgten Kanäle zeigt ein Spiel mit laufender Aktion', 'Welche Aktionen es gerade gibt, siehst du auf Twitch. Folge einem Kanal, der das Spiel streamt.', { href: AKTIONEN, target: '_blank', rel: 'noreferrer', vorn: icon('sports_esports'), hinten: icon('open_in_new') }),
  zeile('Dein Spielkonto ist mit Twitch verbunden', 'Manche Spiele geben Drops nur dann heraus. Ob es nötig ist, steht bei der Aktion auf Twitch.', { vorn: icon('key') }),
]);

function zeichneAktiv() {
  const jetzt = aufPlatz(), laeuft = S.state.status === 'running', aktiv = daten?.active ?? [], gezeigt = new Set(jetzt.map((d) => d.campaign));
  const gruppen = Object.values(gruppiert(aktiv.filter((a) => !gezeigt.has(a.campaign)), (a) => a.campaign)).sort((a, b) => (a[0].ends_at ?? Infinity) - (b[0].ends_at ?? Infinity));
  const stunde = Math.floor(Date.now() / 3600000), warnen = [S.draft.defaults.claim_drops, S.draft.priority];
  wenn(jetztBox, [Boolean(daten), fehler, jetzt, aktiv.filter((a) => gezeigt.has(a.campaign)), stunde, !jetzt.length && [laeuft, aktiv.length > 0, offene().length > 0, warnen]], () => {
    uhren = [];
    if (!daten) return fehler ? hinweis('Die Drops konnten nicht geladen werden.', { ton: 'fehler', aktion: knopf('Noch mal versuchen', { art: 'text', onclick: lade }) }) : h('div', { class: 'drop-warten' }, laden('Drops werden geladen'));
    if (jetzt.length) return abschnitt('Wird gerade geschaut', 'Für Drops nimmt der Miner höchstens einen Platz, der andere bleibt für Punkte frei.', jetzt.map(held));
    if (aktiv.length) return [...fehlt(), !laeuft ? hinweis('Der Miner läuft gerade nicht. Diese Aktionen gab es zuletzt.') : !fehlt().length && hinweis('Gerade bekommt keine Aktion einen Platz. Meist gehen dann Regeln vor, die im Vorrang weiter oben stehen.', { aktion: knopf('Zum Vorrang', { href: '#sammeln/vorrang', art: 'text' }) })];
    if (offene().length) return [hinweis(laeuft ? 'Gerade läuft auf keinem deiner Kanäle eine Aktion.' : 'Der Miner läuft gerade nicht.'), ...fehlt()];
    return h('div', { class: 'drop-leer' }, leer('redeem', 'Gerade läuft keine Drop-Aktion', laeuft ? 'Sobald einer deiner Favoriten oder gefolgten Kanäle eine hat, siehst du sie hier.' : 'Der Miner läuft gerade nicht. Danach siehst du hier, welche Aktionen er findet.'), abschnitt('So kommst du an Drops', '', soGehts()));
  });
  wenn(aktionBox, [gruppen, stunde, jetzt.length > 0], () => gruppen.length > 0 && abschnitt(jetzt.length ? 'Läuft auch' : 'Offene Aktionen', jetzt.length ? 'Kommt dran, sobald ein Platz dafür frei wird.' : '', [...gruppen.map(aktion), spielkonto()]));
  jetztBox.parentElement.classList.toggle('zwei', jetzt.length > 0 && gruppen.length > 0);
  for (const fn of uhren) fn();
}

// --- Noch zu holen --------------------------------------------------------------
const MAX_OFFEN = 6;
let alleOffenen = false;
/** Was man noch bekommen kann, ohne das, was oben schon als laufend steht. Sortiert hat der Server, ältere Versionen liefern das Feld nicht. */
const offene = () => (daten?.available ?? []).filter((a) => !daten.active.some((x) => x.campaign === a.campaign && x.name === a.reward));
const inListe = (liste, n) => liste.some((s) => s.enabled && s.username === n.toLowerCase());
/** 'frei' (überall), 'schaut', 'neu' (hinzugefügt, noch nicht gespeichert), 'wartet' oder 'fehlt' */
function lage(a) {
  if (!a.channels?.length) return 'frei';
  if (S.state.slots?.some((s) => a.channels.some((n) => n.toLowerCase() === s.name))) return 'schaut';
  if (a.channels.some((n) => inListe(S.saved.streamers, n))) return 'wartet';
  return a.channels.some((n) => inListe(S.draft.streamers, n)) ? 'neu' : a.followed ? 'wartet' : 'fehlt';
}
/** Hängt Kanäle ans Ende der Favoriten. Gespeichert wird mit der Leiste unten. */
function hinzufuegen(namen) {
  for (const n of new Set(namen.map((x) => x.toLowerCase()))) {
    const da = S.draft.streamers.find((s) => s.username === n);
    if (da) da.enabled = true; else S.draft.streamers.push({ username: n, enabled: true, overrides: {} });
    S.draft.blacklist = S.draft.blacklist.filter((x) => x !== n);
  }
  geaendert(); meldung(`${namen.length > 1 ? `${namen.length} Kanäle stehen` : `${namen[0]} steht`} am Ende deiner Favoriten. Jetzt noch speichern.`);
}
const aufzaehlen = (namen) => { const n = namen.slice(0, 3).flatMap((x, i) => [i > 0 && ', ', kanalLink(x)]), rest = namen.length - 3; return rest > 0 ? [...n, ` und ${rest} ${rest > 1 ? 'weiteren' : 'weiterem'}`] : n; };
function belohnung(a) {
  const wie = lage(a), viele = a.channels?.length > 1, id = `${a.campaign}/${a.reward}`;
  const dazu = (n) => { hinzufuegen([n]); [...offenBox.querySelectorAll('.drop-status')].find((e) => e.dataset.id === id)?.focus(); };
  const plus = knopf(viele ? 'Einen Kanal hinzufügen' : 'Kanal hinzufügen', { icon: 'add', 'aria-haspopup': viele ? 'menu' : undefined, 'aria-label': viele ? undefined : `${a.channels?.[0]} hinzufügen`, onclick: () => (viele ? menue(plus, a.channels.slice(0, 12).map((n) => ({ text: n, icon: 'add', onclick: () => dazu(n) }))) : dazu(a.channels[0])) });
  const [text, ton, i] = { schaut: ['Kanal wird gerade geschaut', 'primaer', 'visibility'], neu: ['Hinzugefügt', 'gut', 'check'], wartet: [`Wird geschaut, sobald ${viele ? 'einer davon' : 'er'} live ist`, 'leise', 'schedule'] }[wie] ?? [];
  return zeile(a.reward, [h('span', { class: 'drop-zeit' }, [a.game ?? a.campaign, a.required && `${minuten(a.required)} zuschauen`, bis(a.ends_at)].filter(Boolean).join(', ')),
    wie === 'frei' ? a.text && h('span', { class: 'drop-text' }, a.text) : h('span', {}, viele ? 'Nur auf diesen Kanälen: ' : 'Nur auf ', aufzaehlen(a.channels))],
  { klasse: 'drop-offen', vorn: dropbild({ name: a.reward, image: a.image }), hinten: wie === 'fehlt' ? plus : text && h('span', { class: 'drop-status', tabIndex: -1, dataset: { id } }, etikett(text, ton, i)) });
}
function zeichneOffen() {
  const alle = offene(), fehlend = [...new Set(alle.filter((a) => lage(a) === 'fehlt').map((a) => a.channels[0].toLowerCase()))].filter((n) => !S.draft.blacklist.includes(n));
  wenn(offenBox, [alle, alle.map(lage), fehlend, alleOffenen, daten?.active.length > 0, Math.floor(Date.now() / 3600000)], () => alle.length > 0 && abschnitt('Noch zu holen', 'Viele Belohnungen gibt es nur auf bestimmten Kanälen. Fehlt so ein Kanal, kannst du ihn hier zu deinen Favoriten nehmen.', [
    liste(alle.slice(0, alleOffenen ? undefined : MAX_OFFEN).map(belohnung)),
    alle.length > MAX_OFFEN && !alleOffenen && knopf(`Weitere ${alle.length - MAX_OFFEN} zeigen`, { icon: 'expand_more', klasse: 'drop-mehr', onclick: () => { alleOffenen = true; zeichneOffen(); offenBox.querySelectorAll('.drop-offen')[MAX_OFFEN]?.querySelector('a, button')?.focus(); } }),
    !daten.active.length && spielkonto(),
  ], { aktionen: fehlend.length > 1 && knopf(`Alle ${fehlend.length} fehlenden Kanäle hinzufügen`, { icon: 'add', art: 'voll', title: fehlend.join(', '), onclick: () => { hinzufuegen(fehlend); offenBox.querySelector('.drop-status')?.focus(); } }) }));
}

// --- Schon da -------------------------------------------------------------------
/** Belohnungen mit Code sind nur geschafft: Einlösen kann sie der Miner nicht. Ist die Frist bekannt und vorbei, rutschen sie zu den übrigen. */
const abholen = (e) => e.kind === 'belohnung' && !(e.ends_at && e.ends_at < Date.now() / 1000);
function zeichneCodes() {
  const codes = (daten?.earned ?? []).filter(abholen);
  wenn(codeBox, [codes, new Date().toDateString()], () => codes.length > 0 && abschnitt('Geschafft, Code noch abholen', 'Klick im Inventar auf Twitch zuerst auf „Erhalten“, dann gib den Code auf der Einlöseseite ein. Ob du das schon getan hast, weiß das Panel nicht.',
    liste(codes.map((c) => zeile(c.name, [c.campaign, c.ends_at ? bis(c.ends_at) : c.at && `Fertig seit ${datum(c.at * 1000, { day: 'numeric', month: 'long' })}`].filter(Boolean).flatMap((x, i) => (i ? [h('br'), x] : [x])), { klasse: 'drop-code', vorn: dropbild(c), hinten: c.url && c.url !== INVENTAR && extern('Zur Einlöseseite', c.url, { art: 'umriss' }) }))), { aktionen: extern('Inventar auf Twitch öffnen', INVENTAR, { art: 'voll' }) }));
}
/** Überschrift, unter der ein Drop steht: die letzten 7 Tage, dann nach Monat */
function zeitraum(t) {
  if (!t) return 'Ohne Datum';
  const d = new Date(t * 1000), tag = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate()), her = Math.round((tag(new Date()) - tag(d)) / 86400000);
  return her < 7 ? 'Letzte 7 Tage' : datum(d, { month: 'long', year: 'numeric' });
}
const kachel = (d) => h('li', { class: 'drop-kachel', title: [d.campaign, d.at && new Date(d.at * 1000).toLocaleString('de-DE', { dateStyle: 'long', timeStyle: 'short' })].filter(Boolean).join(', ') || undefined }, dropbild(d, 'l'), h('b', {}, d.name), h('span', {}, d.kind === 'belohnung' ? 'Frist vorbei' : d.game), d.at && h('time', { dateTime: new Date(d.at * 1000).toISOString() }, datum(d.at * 1000, { day: 'numeric', month: 'short' })));
let galerie, filterBox;
function zeichneDa() {
  const alle = (daten?.earned ?? []).filter((e) => !abholen(e)), spiele = Object.entries(gruppiert(alle.filter((d) => d.game), (d) => d.game)).sort((a, b) => b[1].length - a[1].length);
  if (!spiele.some(([s]) => s === suche.spiel)) suche.spiel = '';
  daBox.hidden = !daten;
  // Erst ab einer Reihe von Drops lohnt sich ein Filter; bei vielen Spielen wird aus den Chips eine Auswahl
  wenn(filterBox, [alle.length > 8 && spiele.length > 1, spiele.map(([s, l]) => [s, l.length]), suche.spiel], () => alle.length > 8 && spiele.length > 1 && [
    alle.length > 20 && suchfeld('Drop oder Spiel suchen', suche.text, (v) => { suche.text = v; zeichneDa(); }),
    spiele.length > 7 ? auswahl([['', 'Alle Spiele'], ...spiele.map(([s, l]) => [s, `${s} (${l.length})`])], suche.spiel, (v) => { suche.spiel = v; zeichneDa(); }, { 'aria-label': 'Spiel' })
      : h('div', { class: 'chips', role: 'group', 'aria-label': 'Nach Spiel filtern' }, spiele.map(([s, l]) => chip(`${s} ${l.length}`, { an: suche.spiel === s, onclick: () => { suche.spiel = suche.spiel === s ? '' : s; zeichneDa(); [...filterBox.querySelectorAll('.chip')].find((c) => c.textContent.startsWith(s))?.focus(); } })))]);
  const wort = suche.text.trim().toLowerCase(), da = alle.filter((d) => (!suche.spiel || d.game === suche.spiel) && (!wort || [d.name, d.game, d.campaign].some((x) => x?.toLowerCase().includes(wort))));
  wenn(galerie, [da, new Date().toDateString(), alle.length], () => {
    if (!alle.length) return leer('stars', 'Noch nichts eingesammelt', 'Fertige Drops holt der Miner selbst ab. Danach stehen sie hier.', null, 'klee4');
    if (!da.length) return h('p', { class: 'leise drop-nichts' }, 'Dazu gibt es keinen Drop.');
    return Object.entries(gruppiert(da, (d) => zeitraum(d.at))).map(([titel, drops]) => h('section', { class: 'drop-monat', vars: { '--n': drops.length } }, h('h3', {}, titel), h('ul', {}, drops.map(kachel))));
  });
}
function zeichne() {
  if (!jetztBox) return;
  zeichneAktiv(); zeichneOffen(); zeichneCodes(); zeichneDa();
}

export default {
  titel: 'Drops', icon: 'redeem', intro: 'Was gerade läuft, was es noch gibt und was du schon hast.',
  bauen() {
    jetztBox = h('div', { class: 'stapel' }); aktionBox = h('div', { class: 'stapel' }); offenBox = lebendig(h('div', { class: 'drop-offene' }), zeichneOffen); codeBox = h('div', { class: 'drop-codes' }); alleOffenen = false; galerie = h('div', { class: 'drop-galerie' }); filterBox = h('div', { class: 'drop-filter' });
    daBox = abschnitt('Schon eingesammelt', 'Fertige Drops löst der Miner selbst ein.', [filterBox, galerie]);
    return [h('div', { class: 'drop-oben' }, jetztBox, aktionBox), offenBox, codeBox, daBox];
  },
  stand() { zeichne(); if (Date.now() - geholt > 60000) lade(); },
};
