// System: Aussehen mit Material You, Konto, Sicherung, Protokolldateien, Statistik. Dazu der Listen-Detail-Aufbau, den auch „Meldungen“ benutzt.
import { h, svg, api, nf, get, put, clone, same, wenn, dauer, stempel, download } from '../dom.js';
import { S, geaendert, speichern, aktualisieren, ort } from '../zustand.js';
import { icon, knopf, iconknopf, gruppe, schalter, abschnitt, liste, zeile, hinweis, etikett, frage, formular, passwortfeld, blatt, meldung } from '../ui.js';
import { feld, lebendig } from '../felder.js';
import { form, formflaeche } from '../formen.js';
import { faerben, schema, speicher, farbenAusBild } from '../farbe.js';
import { T, options, SWITCH_FIELDS } from '../texte.js';

// --- Listen-Detail-Aufbau ----------------------------------------------------
const breit = () => (document.getElementById('seite')?.clientWidth ?? 0) >= 840; // wie in seite-system.css
const listeY = {};
let aktuell, ausListe = false;
/**
 * Bereiche links, der gewählte rechts. Auf schmalen Bildschirmen erst die Liste, dann der Bereich mit Zurück-Knopf.
 * eintraege: [{ key, titel, text, icon, lebt(zeile) }], offen: gewählter Bereich aus der Adresse oder '', bauen(key) → Elemente,
 * oben: steht über beidem, solange kein Bereich offen ist.
 */
export function bereiche(seite, eintraege, offen, bauen, { oben } = {}) {
  if (!eintraege.some((e) => e.key === offen)) offen = '';
  const hier = offen || eintraege[0].key, wahl = eintraege.find((e) => e.key === hier), falsch = (key) => Object.keys(S.errors).some((p) => ort(p).join() === `${seite},${key}`);
  if (aktuell?.seite === seite && aktuell.offen === offen && !aktuell.el.isConnected && !(falsch(hier) && (offen || breit()))) { // Nach dem Speichern mit Fehlern dorthin, wo der erste steht
    const ziel = eintraege.find((e) => falsch(e.key)); if (ziel) location.replace(`#${seite}/${ziel.key}`);
  }
  const zeilen = eintraege.map((e) => {
    const marke = h('span', { class: 'marken' }), z = zeile(e.titel, e.text, { href: `#${seite}/${e.key}`, onclick: () => { ausListe = !breit(); }, vorn: formflaeche('keks9', icon(e.icon, { voll: true })), hinten: [marke, icon('chevron_right', { klasse: 'weiter' })], klasse: e.key === hier ? 'hier' : '' });
    if (e.key === hier && (offen || breit())) z.setAttribute('aria-current', 'true');
    return lebendig(z, () => { wenn(marke, falsch(e.key), () => (falsch(e.key) ? etikett('Prüfen', 'fehler') : [])); e.lebt?.(z); });
  });
  const zurueck = iconknopf('arrow_back', 'Zurück zur Liste', { klasse: 'zurueck', onclick: () => { if (ausListe) { ausListe = false; history.back(); } else location.replace(`#${seite}`); } });
  const kopf = h('h2', { tabIndex: -1 }, wahl.titel), wechsel = aktuell?.el.isConnected && aktuell.seite === seite && aktuell.offen !== offen;
  const el = h('div', { class: `bereiche ${offen ? 'offen' : ''}` }, oben && h('div', { class: 'bereiche-oben' }, oben), liste(zeilen, { klasse: 'bereiche-liste', role: 'navigation', 'aria-label': 'Bereiche' }),
    h('div', { class: `bereich ${wechsel ? 'wechselt' : ''}` }, h('div', { class: 'bereich-kopf' }, zurueck, kopf), h('div', { class: 'bereich-inhalt' }, bauen(hier))));
  if (wechsel) {
    const vorher = aktuell.offen; if (!vorher) listeY[seite] = scrollY;
    requestAnimationFrame(() => { // nach dem Seitenaufbau in app.js, aber noch vor dem Zeichnen
      scrollTo(0, offen || breit() ? 0 : listeY[seite] ?? 0);
      (breit() ? zeilen[eintraege.indexOf(wahl)] : offen ? kopf : zeilen[eintraege.findIndex((e) => e.key === vorher)])?.focus({ preventScroll: true });
    });
  }
  aktuell = { el, seite, offen };
  return el;
}
/** Ereignisse nach Themen, für Meldungen und die Farben der Konsole. */
export const ereignisgruppen = () => {
  const rest = [...S.meta.events], nimm = (re) => rest.filter((e) => re.test(e)).map((e) => rest.splice(rest.indexOf(e), 1)[0]);
  return [['Drops', 'redeem', 'drops', nimm(/^DROP/)], ['Wetten', 'casino', 'bets', nimm(/^BET/)], ['Punkte', 'toll', 'claim', nimm(/^GAIN|CLAIM$|RAID/)], ['Kanäle', 'live_tv', 'live', nimm(/^STREAMER/)], ['Sonstiges', 'chat', 'other', rest]].filter((g) => g[3].length);
};

// --- Aussehen: Material You ----------------------------------------------------
const PALETTE = [['Violett', '#9146ff'], ['Indigo', '#4a5cf0'], ['Blau', '#1587e0'], ['Türkis', '#00a3a6'], ['Grün', '#1f9d57'], ['Limette', '#86b817'], ['Gelb', '#eab308'], ['Orange', '#f2701d'], ['Rot', '#e23b3b'], ['Pink', '#e6428f']];
const GESTALT = ['keks9', 'klee4', 'keks6', 'sonne', 'keks4', 'keks12', 'blume', 'keks7', 'klee8', 'keks9'];
const STILE = { expressive: ['Expressiv', 'Neben- und Zusatzfarbe weichen deutlich von der Hauptfarbe ab.'], vibrant: ['Lebhaft', 'Alles bleibt kräftig und nah an deiner Farbe.'], tonal: ['Ruhig', 'Gedämpfte Töne, wie man sie von Android kennt.'] };
const logoVon = (look) => look.logo || '/static/icon.svg';
const logoFarben = new Map(); // Bild → Vorschläge, damit nicht jedes Öffnen neu rechnet
let nr = 0;

function waehle(aenderung) {
  Object.assign(S.draft.appearance, aenderung);
  for (const k of Object.keys(aenderung)) delete S.errors[`appearance.${k}`];
  faerben(S.draft.appearance); geaendert();
}
/** Eine wählbare Farbe: oben die Farbe selbst, unten die Neben- und Zusatzfarbe, die daraus entstehen. */
function tupfer(name, hex, gestalt) {
  const id = `tupfer${++nr}`, teil = (klasse, x, y, width) => svg('rect', { class: klasse, x, y, width, height: 50 });
  const el = h('button', { type: 'button', role: 'radio', class: 'tupfer', title: name, 'aria-label': name, onclick: () => waehle({ color: hex }) },
    svg('svg', { viewBox: '0 0 100 100', 'aria-hidden': 'true' }, svg('clipPath', { id }, svg('path', { d: form(gestalt) })), svg('g', { 'clip-path': `url(#${id})` }, teil('t1', 0, 0, 100), teil('t2', 0, 50, 50), teil('t3', 50, 50, 50))), h('span', { class: 'haken' }, icon('check')));
  el.hex = hex; el.style.setProperty('--t1', hex);
  el.malen = (variant) => { const f = schema({ color: hex, variant }, true); el.style.setProperty('--t2', f['--md-secondary']); el.style.setProperty('--t3', f['--md-tertiary']); };
  return el;
}
function farbwahl() {
  const look = () => S.draft.appearance, eigen = h('input', { type: 'color', 'aria-label': 'Eigene Farbe wählen' }), frei = h('label', { class: 'tupfer eigen', title: 'Eigene Farbe' }, svg('svg', { viewBox: '0 0 100 100', 'aria-hidden': 'true' }, svg('path', { d: form('kreis') })), icon('colorize'), eigen);
  let bild;
  eigen.addEventListener('input', () => { cancelAnimationFrame(bild); bild = requestAnimationFrame(() => waehle({ color: eigen.value })); });
  const reihe = (name, inhalt) => h('div', { class: 'tupfer-reihe', role: 'radiogroup', 'aria-label': name, onkeydown: (e) => {
    const by = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key], alle = [...e.currentTarget.querySelectorAll('[role=radio]')], i = alle.indexOf(document.activeElement);
    if (by && i >= 0) { e.preventDefault(); const ziel = alle[(i + by + alle.length) % alle.length]; ziel.focus(); ziel.click(); }
  } }, inhalt);
  const feste = reihe('Farbe', [...PALETTE.map(([name, hex], i) => tupfer(name, hex, GESTALT[i])), frei]), logoReihe = reihe('Farben aus dem Logo'), ausLogo = h('div', { class: 'aus-logo', hidden: true }, h('p', { class: 'leise' }, 'Aus deinem Logo'), logoReihe);
  const erklaerung = h('p', { class: 'leise' }), stil = gruppe('Farbstil', Object.entries(STILE).map(([k, v]) => [k, v[0]]), look().variant, (variant) => waehle({ variant }), { klasse: 'voll' });
  const probe = (name, i, gestalt, klasse) => h('div', { class: `probe ${klasse}` }, formflaeche(gestalt, icon(i, { voll: true })), h('span', {}, name));
  const el = h('div', { class: 'materialyou' },
    h('div', { class: 'proben' }, probe('Hauptfarbe', 'palette', 'keks9', 'p-haupt'), probe('Nebenfarbe', 'star', 'klee4', 'p-neben'), probe('Zusatzfarbe', 'favorite', 'sonne', 'p-zusatz')),
    h('div', { class: 'farbwahl' }, feste, ausLogo, h('div', { class: 'farbstil' }, stil, erklaerung)));
  let gemalt;
  const zeigen = (neu) => {
    const { color, variant } = look(), alle = [...el.querySelectorAll('.tupfer[role=radio]')], an = alle.filter((t) => t.hex === color);
    for (const t of alle) { t.setAttribute('aria-checked', String(t.hex === color)); t.tabIndex = t.hex === color || (t === t.parentElement.querySelector('[role=radio]') && !an.some((x) => x.parentElement === t.parentElement)) ? 0 : -1; }
    frei.classList.toggle('an', !an.length); eigen.value = color; stil.setze(variant); erklaerung.textContent = STILE[variant]?.[1] ?? '';
    if (neu || gemalt !== variant) { gemalt = variant; for (const t of alle) t.malen(variant); }
  };
  lebendig(el, async () => { // neues Logo: Vorschläge neu ausrechnen
    const quelle = logoVon(look()); zeigen();
    if (logoReihe.dataset.von === quelle) return;
    logoReihe.dataset.von = quelle;
    if (!logoFarben.has(quelle)) logoFarben.set(quelle, await farbenAusBild(quelle).catch(() => []));
    if (logoReihe.dataset.von !== quelle) return;
    const farben = logoFarben.get(quelle).filter((f) => f !== '#4285f4'); // das ist Googles Ersatzfarbe für Bilder ohne kräftige Farbe
    logoReihe.replaceChildren(...farben.map((hex, i) => tupfer(`Farbe ${i + 1} aus dem Logo`, hex, ['keks7', 'blume', 'klee8', 'keks12'][i]))); ausLogo.hidden = !farben.length; zeigen(true);
  });
  return el;
}

/** Bild verkleinern und als PNG ablegen. Dabei fällt alles weg, was kein Bild ist, etwa Skripte in SVG-Dateien. */
async function logoLesen(file) {
  const url = await new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = no; r.readAsDataURL(file); });
  const img = await new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = url; });
  const w = img.naturalWidth || 256, ht = img.naturalHeight || 256;
  for (const size of [256, 192, 128, 64]) {
    const k = size / Math.max(w, ht), canvas = h('canvas', { width: Math.max(1, Math.round(w * k)), height: Math.max(1, Math.round(ht * k)) });
    canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height);
    const data = canvas.toDataURL('image/png');
    if (data.length <= 200000) return data;
  }
  throw new Error('zu groß');
}
const dateiwahl = (accept, nehmen) => { const el = h('input', { type: 'file', accept, hidden: true, onchange: async () => { const [file] = el.files; el.value = ''; if (file) await nehmen(file); } }); return el; };
function aussehen() {
  const wahl = dateiwahl('image/png,image/jpeg,image/webp,image/gif,image/svg+xml', async (file) => {
    let logo; try { logo = await logoLesen(file); } catch { return meldung('Dieses Bild lässt sich nicht lesen. Am besten klappen PNG und JPG.'); }
    waehle({ logo });
    const [farbe] = logoFarben.set(logo, await farbenAusBild(logo).catch(() => [])).get(logo);
    if (farbe && farbe !== '#4285f4') meldung('Soll das Panel die Farbe des Logos annehmen?', { text: 'Übernehmen', onclick: () => waehle({ color: farbe }) });
  });
  const bild = h('img', { alt: 'Aktuelles Logo' }), weg = knopf('Entfernen', { art: 'text', onclick: () => waehle({ logo: '' }) }), problem = h('span', { class: 'fehlertext' });
  return [
    abschnitt('Farbe', 'Aus einer einzigen Farbe entsteht das ganze Panel. Du siehst jede Wahl sofort, gespeichert wird sie erst mit „Speichern“.', farbwahl()),
    abschnitt('Hell und dunkel', null, liste(zeile('Ansicht', 'Gilt nur für dieses Gerät, ohne Speichern.', { klasse: 'a-umbruch ansichtswahl', hinten: gruppe('Ansicht', [['', 'Wie das Gerät', 'contrast'], ['light', 'Hell', 'light_mode'], ['dark', 'Dunkel', 'dark_mode']], speicher('theme'), (v) => { speicher('theme', v); faerben(S.draft.appearance); }) }))),
    abschnitt('Name und Logo', null, liste([
      feld('appearance', { key: 'name', label: 'Name', hint: 'Steht in der Navigation, auf der Anmeldeseite und im Browser-Tab.' }),
      lebendig(zeile('Logo', ['PNG, JPG, WebP oder SVG. Wird automatisch verkleinert.', problem], { klasse: 'a-umbruch', vorn: h('span', { class: 'logobild' }, bild), hinten: [weg, knopf('Bild wählen', { icon: 'image', onclick: () => wahl.click() })] }), () => {
        const look = S.draft.appearance; if (bild.getAttribute('src') !== logoVon(look)) bild.src = logoVon(look);
        weg.hidden = !look.logo; problem.textContent = S.errors['appearance.logo'] ?? '';
      }), wahl]))];
}

// --- Konto ---------------------------------------------------------------------
async function neuAnmelden() {
  if (!await frage('Neu bei Twitch anmelden?', 'Der Miner startet neu und wartet, bis du den Code auf twitch.tv/activate eingegeben hast. Danach lädt er alle Kanäle neu.', 'Neu anmelden', { icon: 'key' })) return;
  try { await api('miner/relogin', 'POST', {}); meldung('Der Code erscheint gleich oben auf der Seite.'); setTimeout(aktualisieren, 1500); } catch (e) { meldung(e.message); }
}
const passwortAendern = () => formular('Passwort ändern', 'Andere Geräte werden dabei abgemeldet.', [passwortfeld('current', 'Aktuelles Passwort'), passwortfeld('next', 'Neues Passwort (mindestens 10 Zeichen)', 'new-password'), passwortfeld('repeat', 'Neues Passwort wiederholen', 'new-password')], 'Ändern', async (f) => {
  if (f.next.value !== f.repeat.value) throw new Error('Die neuen Passwörter sind nicht gleich.');
  await api('password', 'POST', { current: f.current.value, new: f.next.value }); meldung('Passwort geändert.');
});
function konto() {
  const zugang = h('div', { class: 'stapel eng' });
  const schutz = (an) => formular(an ? 'Passwort wieder verlangen?' : 'Passwort ausschalten?', an ? 'Es gilt das bisherige Passwort. Gib es zur Bestätigung ein.'
    : 'Dann kann jeder, der die Adresse kennt, alles ansehen und ändern: Kanäle, Wetten, Stopp. Schalte es nur aus, wenn das Panel nicht aus dem Internet erreichbar ist.',
  passwortfeld('current', 'Passwort'), an ? 'Einschalten' : 'Trotzdem ausschalten', async (f) => {
    await api('protection', 'POST', { on: an, current: f.current.value }); S.protected = an; zeigen(); meldung(an ? 'Das Panel verlangt wieder ein Passwort.' : 'Das Panel ist jetzt ohne Passwort offen.');
  }, { gefahr: !an });
  const zeigen = () => wenn(zugang, S.protected, () => {
    const s = schalter(S.protected, (an) => { s.firstChild.checked = S.protected; schutz(an); }, { 'aria-label': 'Passwort verlangen' });
    return [!S.protected && hinweis('Das Panel ist offen: Wer die Adresse kennt, kann alles ansehen und ändern.', { ton: 'warnung' }), liste([
      h('label', { class: 'zeile klickbar' }, h('span', { class: 'vorn' }, icon('lock')), h('span', { class: 'mitte' }, h('span', { class: 'titel' }, 'Passwort verlangen'), h('span', { class: 'text' }, 'Dann ist ohne Anmeldung nichts zu sehen.')), h('span', { class: 'hinten' }, s)),
      zeile('Passwort ändern', 'Andere Geräte werden dabei abgemeldet.', { vorn: icon('key'), hinten: icon('chevron_right'), onclick: passwortAendern }),
      S.protected && zeile('Abmelden', 'Nur auf diesem Gerät.', { vorn: icon('logout'), onclick: async () => { try { await api('logout', 'POST', {}); aktualisieren(); } catch (e) { meldung(e.message); } } })])];
  });
  zeigen();
  const name = feld('', { key: 'username', label: 'Benutzername', hint: 'Bei einem anderen Konto fragt der Miner nach einer neuen Anmeldung.', placeholder: 'dein_twitch_name' });
  if (!S.saved.username) setTimeout(() => name.querySelector('input').focus({ preventScroll: true }), 50); // erste Einrichtung
  return [
    abschnitt('Twitch', null, liste([
      name,
      zeile('Neu bei Twitch anmelden', 'Verwirft die gespeicherte Anmeldung. Danach erscheint hier ein neuer Code.', { vorn: icon('restart_alt'), hinten: icon('chevron_right'), onclick: neuAnmelden })])),
    abschnitt('Zugang zum Panel', null, zugang)];
}

// --- Sicherung -----------------------------------------------------------------
/** Was eine Datei mitbringen kann, einzeln abwählbar. */
const TEILE = [
  ['Name, Logo und Farben', ['appearance']], ['Twitch-Benutzername', ['username']], ['Kanäle', ['streamers', 'blacklist', 'followers', 'followers_order']],
  ['Sammeln', ['priority', 'claim_drops_startup', ...SWITCH_FIELDS.map((f) => `defaults.${f.key}`), 'defaults.chat']], ['Wetten', ['defaults.bet']],
  ['Meldungen', ['notifications']], ['Protokoll und Sonstiges', ['logger', 'analytics', 'disable_ssl_cert_verification', 'disable_at_in_nickname']],
];
async function uebernehmen(file) {
  if (file.size > 900000) throw new Error('Die Datei ist zu groß.');
  const { settings, notes } = await api('settings/import', 'POST', { text: await file.text() });
  const anders = TEILE.filter(([, pfade]) => pfade.some((p) => !same(get(settings, p), get(S.saved, p))));
  if (!anders.length) return meldung('Die Datei entspricht den gespeicherten Einstellungen.');
  formular('Einstellungen übernehmen?', 'Das ist in der Datei anders als hier:', [
    liste(anders.map(([name, pfade], i) => h('label', { class: 'zeile klickbar' }, h('span', { class: 'mitte' }, h('span', { class: 'titel' }, name), pfade[0] === 'username' && h('span', { class: 'text' }, settings.username)), h('span', { class: 'hinten' }, schalter(pfade[0] !== 'username' || !S.saved.username, () => {}, { name: `a${i}` }))))),
    notes.length > 0 && h('p', {}, `Nicht erkannt und ausgelassen: ${notes.join(', ')}`)], 'Übernehmen und speichern', async (f) => {
    const gewaehlt = anders.filter((_, i) => f[`a${i}`].checked);
    if (!gewaehlt.length) throw new Error('Bitte mindestens einen Bereich wählen.');
    // Gespeichert werden nur die gewählten Bereiche. Was du sonst gerade änderst, bleibt ungespeichert stehen.
    const pfade = gewaehlt.flatMap(([, p]) => p), ziel = clone(S.saved);
    for (const p of pfade) { put(ziel, p, clone(get(settings, p))); put(S.draft, p, clone(get(S.saved, p))); }
    if (await speichern(ziel)) return;
    for (const p of pfade) put(S.draft, p, clone(get(settings, p))); // hat nicht geklappt: Dann steht die Auswahl als Änderung da
    geaendert();
  });
}
function sicherung() {
  const wahl = dateiwahl('.json,.py,application/json,text/x-python', (file) => uebernehmen(file).catch((e) => meldung(e.message)));
  const sichern = (weitergeben) => {
    const data = clone(S.saved); for (const p of S.meta.secrets) put(data, p, '');
    if (weitergeben) { delete data.username; delete data.notifications; }
    download(weitergeben ? 'vorlage.json' : `twitch-miner-sicherung-${stempel()}.json`, JSON.stringify(data, null, 2), 'application/json');
  };
  return [
    abschnitt('Speichern', 'Gesichert wird, was gespeichert ist, nicht was du gerade änderst.', liste([
      zeile('Alles sichern', 'Für dich oder einen neuen Server. Passwörter und Tokens fehlen darin.', { klasse: 'a-umbruch', vorn: icon('backup'), hinten: knopf('Sicherung', { icon: 'download', onclick: () => sichern(false), 'aria-label': 'Sicherung herunterladen' }) }),
      zeile('Zum Weitergeben', 'Aussehen, Kanäle und Regeln, ohne deinen Twitch-Namen und ohne Meldungen.', { klasse: 'a-umbruch', vorn: icon('share'), hinten: knopf('Vorlage', { icon: 'download', onclick: () => sichern(true), 'aria-label': 'Vorlage herunterladen' }) })])),
    abschnitt('Übernehmen', null, liste([
      zeile('Aus einer Datei', 'Eine Sicherung, eine Vorlage oder die run.py des normalen Twitch Miners. Du wählst danach aus, was übernommen wird.', { klasse: 'a-umbruch', vorn: icon('upload'), hinten: knopf('Datei wählen', { icon: 'upload', onclick: () => wahl.click() }) }), wahl]))];
}

// --- Protokolldateien ------------------------------------------------------------
const farbenJeEreignis = () => blatt('Farben je Ereignis', () => [h('p', { class: 'leise' }, 'So färbt die Konsole die Zeilen ein (docker logs).'),
  ereignisgruppen().map(([name, , , events]) => abschnitt(name, null, liste(events.map((e) => feld('logger.colors', { key: e, label: T.event[e] ?? e, type: 'select', options: options(S.meta.colors, T.color) })), { klasse: 'farbliste' })))]);
function protokoll() {
  const umfang = options(S.meta.levels, T.level), log = () => S.draft.logger, eigene = h('span', {});
  return [
    abschnitt('Dateien', null, liste([
      feld('logger', { key: 'save', label: 'In Dateien speichern', hint: 'Liegen auf dem Server im Ordner logs.', type: 'bool' }),
      feld('logger', { key: 'file_level', label: 'Umfang der Dateien', hint: '„Alles“ füllt bei vielen Kanälen etwa 1 GB am Tag.', type: 'select', options: umfang, wenn: () => log().save }),
      feld('logger', { key: 'auto_clear', label: 'Täglich neue Datei', hint: 'Behält die letzten 7 Dateien.', type: 'bool', wenn: () => log().save })])),
    abschnitt('Konsole', null, liste([
      feld('logger', { key: 'console_level', label: 'Umfang der Konsole', hint: 'Was docker logs ausgibt.', type: 'select', options: umfang }),
      feld('logger', { key: 'colored', label: 'Farbige Konsole', hint: 'Hebt einzelne Ereignisse in der Konsole farbig hervor.', type: 'bool' }),
      lebendig(zeile('Farben je Ereignis', eigene, { vorn: null, hinten: icon('chevron_right'), onclick: farbenJeEreignis }), (z) => {
        const n = Object.values(log().colors).filter((c) => c !== 'RESET').length; z.hidden = !log().colored; eigene.textContent = n ? `${nf.format(n)} mit eigener Farbe` : 'Alle in der Standardfarbe';
      })])),
    abschnitt('Form der Meldungen', 'Gilt für Dateien und Konsole.', liste([
      feld('logger', { key: 'less', label: 'Kurze Meldungen', hint: 'Lässt Kanalnummern und andere Einzelheiten weg.', type: 'bool' }),
      feld('logger', { key: 'emoji', label: 'Emojis', hint: 'Setzt vor jede Meldung ein passendes Zeichen.', type: 'bool' }),
      feld('logger', { key: 'console_username', label: 'Benutzername in jeder Zeile', hint: 'Hilfreich, wenn mehrere Miner in dasselbe Ziel melden.', type: 'bool' }),
      feld('logger', { key: 'time_zone', label: 'Zeitzone', hint: 'Bestimmt auch, wann im Panel ein neuer Tag beginnt.', list: 'zonen' })])),
    h('datalist', { id: 'zonen' }, (Intl.supportedValuesOf?.('timeZone') ?? []).map((z) => h('option', { value: z })))];
}

// --- Statistik, Sonstiges, Über ----------------------------------------------------
let ueber;
function mehr() {
  ueber = liste([], { klasse: 'ueber' }); zeigeUeber();
  const an = () => S.draft.analytics.enabled;
  return [
    abschnitt('Statistik', null, liste([
      feld('analytics', { key: 'enabled', label: 'Punkteverlauf aufzeichnen', hint: 'Nötig für die Verläufe in der Übersicht.', type: 'bool' }),
      feld('analytics', { key: 'refresh', label: 'Altes Dashboard: Aktualisierung', hint: 'Betrifft nur die Seite des Original-Miners auf Port 5000.', type: 'number', unit: 'Min', min: 1, max: 1440, wenn: an }),
      feld('analytics', { key: 'days_ago', label: 'Altes Dashboard: Zeitraum', hint: 'So weit reichen seine Verläufe zurück.', type: 'number', unit: 'Tage', min: 1, max: 3650, wenn: an })])),
    abschnitt('Sonstiges', null, liste([
      feld('', { key: 'disable_at_in_nickname', label: 'Erwähnungen ohne @ erkennen', hint: 'Meldet auch, wenn im Chat nur dein Name fällt.', type: 'bool' }),
      feld('', { key: 'disable_ssl_cert_verification', label: 'Zertifikatsprüfung abschalten', hint: 'Unsicher. Nur bei SSL-Fehlern verwenden.', type: 'bool' })])),
    abschnitt('Über', null, ueber)];
}
function zeigeUeber() {
  const st = S.state, seit = st.uptime_since && st.now ? dauer(st.now - st.uptime_since) : null;
  wenn(ueber, [S.meta.version, st.streamers?.length, seit, st.started], () => [
    ['Miner-Version', S.meta.version ?? 'unbekannt'], ['Kanäle', nf.format(st.streamers?.length ?? 0)], ['Laufzeit ohne Pause', seit ?? 'Läuft gerade nicht'],
    ['Letzter Start', st.started ? new Date(st.started * 1000).toLocaleString('de-DE', { dateStyle: 'medium', timeStyle: 'short' }) : 'Unbekannt'],
  ].map(([name, wert]) => zeile(name, null, { hinten: h('span', { class: 'wert' }, wert) })));
}

const BEREICHE = [
  { key: 'aussehen', titel: 'Aussehen', text: 'Farben, Name und Logo', icon: 'palette', bauen: aussehen },
  { key: 'konto', titel: 'Konto', text: 'Twitch-Anmeldung und Passwort', icon: 'person', bauen: konto },
  { key: 'sicherung', titel: 'Sicherung', text: 'Sichern, weitergeben, übernehmen', icon: 'backup', bauen: sicherung },
  { key: 'protokoll', titel: 'Protokolldateien', text: 'Umfang, Konsole und Zeitzone', icon: 'receipt_long', bauen: protokoll },
  { key: 'mehr', titel: 'Statistik und Sonstiges', text: 'Aufzeichnung, Version, Laufzeit', icon: 'tune', bauen: mehr },
];
export default {
  titel: 'System', icon: 'settings', intro: 'Aussehen, Konto und Sicherung.',
  bauen: ({ teil }) => bereiche('system', BEREICHE, teil, (key) => BEREICHE.find((b) => b.key === key).bauen()),
  stand: () => { if (ueber?.isConnected) zeigeUeber(); },
};
