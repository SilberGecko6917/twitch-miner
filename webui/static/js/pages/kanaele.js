// Kanäle: Favoriten in ihrer Reihenfolge, gefolgte und ignorierte Kanäle. Dazu das Blatt mit den eigenen Einstellungen eines Kanals.
import { h, get, put, clone, nf, wenn } from '../dom.js';
import { S, auf, geaendert, kanalIgnorieren, fertigGeladen } from '../zustand.js';
import { feld } from '../felder.js';
import { SWITCH_FIELDS, CHAT_FIELD, BET_FIELDS, FILTER_FIELDS, T } from '../texte.js';
import { profilbild } from '../formen.js';
import { icon, knopf, iconknopf, gruppe, chip, schalter, suchfeld, abschnitt, liste, zeile, hinweis, leer, blatt, menue, meldung } from '../ui.js';

const TEILE = [['liste', 'Favoriten'], ['gefolgt', 'Gefolgt'], ['ignoriert', 'Ignoriert']];
const ANFANG = 8, SCHRITT = 30; // so viele gefolgte Kanäle stehen erst einmal da, und so viele kommen je Klick dazu

let teile = null;         // Elemente der offenen Seite
let live = new Map();     // Name → Eintrag aus S.state.streamers, da = Punkte sind geladen
let suche = '', nurLive = false, mehr = ANFANG;
let zug = false;          // gerade wird eine Zeile gezogen
let gemeldet = S.errors;  // zu diesen Fehlern ist das Blatt schon aufgegangen
let bleiben = false;      // Neubau nach dem Speichern oder Verwerfen: nicht springen

const platz = (name) => S.draft.streamers.findIndex((s) => s.username === name);
const istFavorit = (name) => platz(name) >= 0;
const istIgnoriert = (name) => S.draft.blacklist.includes(name);
/** Eine Punkte-Regel vor der Reihenfolge füllt immer schon beide Plätze. */
const nachPunkten = () => S.draft.priority.slice(0, S.draft.priority.indexOf('ORDER')).some((p) => p.startsWith('POINTS'));
const eigene = ({ overrides: o }) => Object.keys(o).filter((k) => k !== 'bet').length + Object.keys(o.bet ?? {}).length;
const eigeneText = (n) => `${n} eigene Einstellung${n > 1 ? 'en' : ''}`;
const punkte = (n) => `${nf.format(n)} Punkte`;
const aufzaehlen = (namen) => namen.slice(0, 5).join(', ') + (namen.length > 5 ? ` und ${nf.format(namen.length - 5)} weitere` : '');

// --- Listen abgleichen und bewegen --------------------------------------------
/** Bringt die Kinder von box auf den Stand von namen. Vorhandene Elemente bleiben dieselben und behalten den Fokus. */
function abgleichen(box, namen, bauen, zeigen) {
  const alt = box.zeilen, neu = new Map(namen.map((n) => [n, alt?.get(n) ?? bauen(n)])), fokus = document.activeElement;
  const setze = (el, vor) => (box.moveBefore && box.isConnected && el.parentNode === box ? box.moveBefore(el, vor) : box.insertBefore(el, vor));
  alt?.forEach((el, n) => { if (!neu.has(n)) el.remove(); });
  namen.forEach((n, i) => {
    const el = neu.get(n), da = box.children[i] ?? null;
    if (da !== el) { if (da?.nextElementSibling === el) setze(da, null); else setze(el, da); }
    if (alt && !alt.has(n)) { el.classList.add('kanal-neu'); el.addEventListener('animationend', () => el.classList.remove('kanal-neu'), { once: true }); }
    zeigen?.(el, n, i);
  });
  box.zeilen = neu;
  if (fokus !== document.activeElement && box.contains(fokus)) fokus.focus({ preventScroll: true });
}
/** Führt eine Änderung aus und lässt danach alles mit Federbewegung an den neuen Platz rücken. sichtbar: Name, der im Bild bleiben soll. */
function mitBewegung(aendern, sichtbar) {
  if (!teile) return aendern();
  const boxen = [teile.favoriten, teile.gefolgte, teile.ignorierte], vorher = new Map(), wege = [];
  // Wo jede Zeile gerade zu sehen ist, auch mitten in einer Bewegung
  for (const el of boxen.flatMap((box) => [...box.children])) { const r = el.getBoundingClientRect(); vorher.set(el, [r.left + (r.width - el.offsetWidth) / 2, r.top + scrollY + (r.height - el.offsetHeight) / 2]); }
  aendern();
  for (const box of boxen) {
    const r = box.getBoundingClientRect(), links = r.left - box.offsetLeft, oben = r.top + scrollY - box.offsetTop;
    for (const el of box.children) {
      const [x, y] = vorher.get(el) ?? [links + el.offsetLeft, oben + el.offsetTop], dx = x - links - el.offsetLeft, dy = y - oben - el.offsetTop;
      if (Math.abs(dx) + Math.abs(dy) > 1 || el.style.translate) wege.push([el, dx, dy]);
    }
    const ziel = sichtbar && box.zeilen.get(sichtbar), kopf = ziel && oben + ziel.offsetTop - scrollY;
    if (ziel) scrollBy(0, Math.min(0, kopf - 96) || Math.max(0, kopf + ziel.offsetHeight + 128 - innerHeight));
  }
  for (const [el, x, y] of wege) { el.classList.add('starr'); el.style.translate = `${x}px ${y}px`; }
  if (wege.length) wege[0][0].getBoundingClientRect(); // einmal rechnen lassen, sonst gibt es keinen Übergang
  for (const [el] of wege) { el.classList.remove('starr'); el.style.translate = ''; }
}
/** Ändert die Favoriten. Fehler vom Server hängen an der Platznummer und ziehen mit um. */
function umbauen(fn) {
  const alt = [...S.draft.streamers], umgezogen = {};
  fn(S.draft.streamers);
  delete S.errors.streamers;
  for (const [pfad, text] of Object.entries(S.errors)) {
    const [, nr, rest] = pfad.match(/^streamers\.(\d+)(\..+)$/) ?? [];
    if (!nr) continue;
    const neu = S.draft.streamers.indexOf(alt[nr]);
    if (neu >= 0) umgezogen[`streamers.${neu}${rest}`] = text;
    delete S.errors[pfad];
  }
  Object.assign(S.errors, umgezogen);
  geaendert();
}
/** Nach dem Entfernen einer Zeile soll die Tastatur nicht an den Seitenanfang zurückfallen. */
function fokusHalten(box, i, auswahl) {
  if (document.activeElement && document.activeElement !== document.body) return;
  const ziel = box.children[Math.min(i, box.children.length - 1)]?.querySelector(auswahl) ?? (matchMedia('(pointer: fine)').matches ? box.closest('section').querySelector('input') : null); // am Handy ginge sonst die Tastatur auf
  ziel?.focus({ preventScroll: true });
}

// --- Aktionen -------------------------------------------------------------------
function ruecken(name, nach, sichtbar) {
  const von = platz(name), n = S.draft.streamers.length;
  if (nach < 0 || nach >= n) { teile.ansage.textContent = `${name} steht schon ganz ${nach < 0 ? 'oben' : 'unten'}.`; return; }
  if (nach !== von) mitBewegung(() => umbauen((l) => l.splice(nach, 0, ...l.splice(von, 1))), sichtbar && name);
  teile.ansage.textContent = `${name}: Platz ${nach + 1} von ${n}.`;
}
const neuerFavorit = (name) => ({ enabled: true, overrides: {}, username: name });
function entfernen(name) {
  const i = platz(name), eintrag = S.draft.streamers[i];
  mitBewegung(() => umbauen((l) => l.splice(i, 1))); fokusHalten(teile.favoriten, i, '.mehr-knopf');
  meldung(`${name} ist kein Favorit mehr.`, { text: 'Rückgängig', onclick: () => { if (!istFavorit(name)) mitBewegung(() => umbauen((l) => l.splice(i, 0, eintrag))); } });
}
function alsFavorit(name) {
  const i = [...teile.gefolgte.children].indexOf(teile.gefolgte.zeilen.get(name));
  mitBewegung(() => umbauen((l) => l.push(neuerFavorit(name)))); fokusHalten(teile.gefolgte, i, '.knopf');
  meldung(`${name} ist jetzt Favorit auf Platz ${S.draft.streamers.length}.`, { text: 'Rückgängig', onclick: () => { if (istFavorit(name)) mitBewegung(() => umbauen((l) => l.splice(platz(name), 1))); } });
}
function ignorieren(name) {
  const i = [...teile.gefolgte.children].indexOf(teile.gefolgte.zeilen.get(name));
  mitBewegung(() => kanalIgnorieren(name)); fokusHalten(teile.gefolgte, i, '.knopf + .knopf');
  meldung(`${name} wird ab jetzt ignoriert.`, { text: 'Rückgängig', onclick: () => mitBewegung(() => { S.draft.blacklist = S.draft.blacklist.filter((n) => n !== name); geaendert(); }) });
}
function nichtIgnorieren(name) {
  const i = S.draft.blacklist.indexOf(name);
  const fehlerWeg = () => { for (const pfad of Object.keys(S.errors)) if (pfad.startsWith('blacklist')) delete S.errors[pfad]; };
  mitBewegung(() => { S.draft.blacklist.splice(i, 1); fehlerWeg(); geaendert(); }); fokusHalten(teile.ignorierte, i, 'button');
  meldung(`${name} wird nicht mehr ignoriert.`, { text: 'Rückgängig', onclick: () => { if (!istIgnoriert(name)) mitBewegung(() => { S.draft.blacklist.splice(i, 0, name); geaendert(); }); } });
}

// --- Umsortieren durch Ziehen am Griff ------------------------------------------
function ziehen(e, name) {
  if (e.button || !e.isPrimary || zug) return;
  e.preventDefault();
  const griff = e.currentTarget, box = teile.favoriten, zeilen = [...box.children], von = platz(name), el = zeilen[von], letzte = zeilen.length - 1;
  const lage = zeilen.map((z) => ({ oben: z.offsetTop, hoehe: z.offsetHeight })), schritt = lage[von].hoehe + (parseFloat(getComputedStyle(box).rowGap) || 0);
  const start = e.clientY + scrollY, unten = document.querySelector('.navigation').getBoundingClientRect(), rand = innerHeight - (unten.top > 0 ? unten.height : 0) - 128;
  let y = e.clientY, nach = von, bild = 0;
  zug = true; griff.setPointerCapture(e.pointerId); el.classList.add('zieht'); box.classList.add('in-bewegung');

  const lauf = () => {
    if (!zug || !el.isConnected) return; // die Seite wurde inzwischen neu gebaut
    const rollen = y < 136 ? (y - 136) / 7 : y > rand ? (y - rand) / 7 : 0; // am Rand weiterrollen, je näher desto schneller
    if (rollen) scrollBy(0, Math.sign(rollen) * Math.min(24, Math.ceil(Math.abs(rollen))));
    const weg = Math.max(lage[0].oben - lage[von].oben - 12, Math.min(y + scrollY - start, lage[letzte].oben + lage[letzte].hoehe - lage[von].oben - lage[von].hoehe + 12));
    el.style.translate = `0 ${weg}px`;
    const kopf = lage[von].oben + weg, fuss = kopf + lage[von].hoehe;
    let ziel = von;
    while (ziel < letzte && fuss > lage[ziel + 1].oben + lage[ziel + 1].hoehe / 2) ziel++;
    while (ziel > 0 && ziel <= von && kopf < lage[ziel - 1].oben + lage[ziel - 1].hoehe / 2) ziel--;
    if (ziel !== nach) {
      for (let j = Math.min(von, nach, ziel); j <= Math.max(von, nach, ziel); j++) { // nur die Zeilen anfassen, die gerade ausweichen oder zurückkommen
        const vorbei = j === von ? 0 : j > von && j <= ziel ? -1 : j < von && j >= ziel ? 1 : 0;
        if (j !== von) zeilen[j].style.translate = vorbei ? `0 ${vorbei * schritt}px` : '';
        zeilen[j].rang.textContent = j === von ? ziel + 1 : j + 1 + vorbei;
      }
      nach = ziel;
    }
    bild = requestAnimationFrame(lauf);
  };
  const bewegt = (ev) => { y = ev.clientY; };
  const taste = (ev) => { if (ev.key === 'Escape') { ev.preventDefault(); fertig(); } };
  const fertig = (ev) => {
    if (!zug) return;
    zug = false; cancelAnimationFrame(bild); removeEventListener('keydown', taste, true);
    for (const n of ['pointermove', 'pointerup', 'pointercancel', 'lostpointercapture']) griff.removeEventListener(n, n === 'pointermove' ? bewegt : fertig);
    if (ev?.type === 'pointerup' && nach !== von) ruecken(name, nach); else mitBewegung(zeichnen);
    el.classList.remove('zieht'); box.classList.remove('in-bewegung');
  };
  griff.addEventListener('pointermove', bewegt); addEventListener('keydown', taste, true);
  for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) griff.addEventListener(n, fertig);
  lauf();
}

// --- Zeilen ---------------------------------------------------------------------
/** Zustand eines Kanals als kleine Zeile: live, Punkte, eigene Einstellungen. */
function kanalInfo(box, name, eintrag, fehler) {
  const z = live.get(name), an = !['offline', 'paused'].includes(S.state.status), n = eintrag ? eigene(eintrag) : 0;
  const da = eintrag && !eintrag.enabled ? 'Aus, wird nie geschaut' : z?.da ? punkte(z.points)
    : eintrag && !S.saved.streamers.some((s) => s.username === name) && !z ? 'Kommt nach dem Speichern dazu' : S.state.status === 'loading' ? 'Wird geladen' : 'Noch kein Kontostand';
  wenn(box, [fehler, an && z?.watching, an && z?.online, da, n], () => [
    fehler && h('span', { class: 'lage-fehler' }, icon('error', { voll: true }), fehler),
    an && z?.watching ? h('span', { class: 'lage-schaut' }, icon('visibility', { voll: true }), 'Wird geschaut') : an && z?.online && h('span', { class: 'lage-live' }, icon('sensors'), 'Live'),
    h('span', {}, da), n > 0 && h('span', { class: 'lage-eigene' }, `${n} eigene`, h('span', { class: 'lang' }, `Einstellung${n > 1 ? 'en' : ''}`))]);
}
function favoritBauen(name) {
  const rang = h('span', { class: 'fav-rang' }), bild = h('span', { class: 'bild' }), info = h('span', { class: 'lage-zeile' });
  const tasten = { ArrowUp: () => platz(name) - 1, ArrowDown: () => platz(name) + 1, Home: () => 0, End: () => S.draft.streamers.length - 1 };
  const griff = h('button', { type: 'button', class: 'fav-griff', title: 'Ziehen oder Pfeiltasten', 'aria-describedby': 'griffhilfe', onpointerdown: (e) => ziehen(e, name),
    onkeydown: (e) => { const nach = !zug && tasten[e.key]?.(); if (Number.isInteger(nach)) { e.preventDefault(); ruecken(name, nach, true); } } }, icon('drag_indicator'), rang);
  const an = schalter(true, (v) => { S.draft.streamers[platz(name)].enabled = v; delete S.errors.streamers; geaendert(); }, { 'aria-label': `${name} schauen` });
  const mehrKnopf = iconknopf('more_vert', `Mehr zu ${name}`, { klasse: 'mehr-knopf', 'aria-haspopup': 'menu', onclick: () => {
    const i = platz(name), letzter = i === S.draft.streamers.length - 1;
    menue(mehrKnopf, [{ text: 'Anpassen', icon: 'tune', onclick: () => anpassen(name) }, null,
      i > 0 && { text: 'Ganz nach oben', icon: 'vertical_align_top', onclick: () => ruecken(name, 0) }, i > 0 && { text: 'Nach oben', icon: 'arrow_upward', onclick: () => ruecken(name, i - 1) },
      !letzter && { text: 'Nach unten', icon: 'arrow_downward', onclick: () => ruecken(name, i + 1) }, S.draft.streamers.length > 1 && null,
      { text: 'Entfernen', icon: 'delete', gefahr: true, onclick: () => entfernen(name) }].filter((e) => e !== false));
  } });
  const el = zeile(h('button', { type: 'button', class: 'fav-name', title: 'Anpassen', 'aria-label': `${name} anpassen`, onclick: () => anpassen(name) }, name), info,
    { vorn: [griff, bild], hinten: [h('span', { class: 'fav-mehr' }, icon('tune')), an, mehrKnopf], klasse: 'favorit', role: 'listitem' });
  return Object.assign(el, { rang, bild, info, griff, an: an.firstChild });
}
function favoritZeigen(el, name, i) {
  const s = S.draft.streamers[i], fehler = S.errors[`streamers.${i}.username`] ?? (Object.keys(S.errors).some((p) => p.startsWith(`streamers.${i}.overrides`)) ? 'Eingabe prüfen' : '');
  if (el.rang.textContent !== String(i + 1)) el.rang.textContent = i + 1;
  el.griff.setAttribute('aria-label', `${name} verschieben, Platz ${i + 1} von ${S.draft.streamers.length}`);
  wenn(el.bild, Boolean(live.get(name)?.avatar), () => profilbild(name, { bild: live.get(name)?.avatar }));
  kanalInfo(el.info, name, s, fehler);
  el.an.checked = s.enabled;
  el.classList.toggle('aus', !s.enabled); el.classList.toggle('ohne-eigene', !eigene(s)); el.classList.toggle('schaut', s.enabled && Boolean(live.get(name)?.watching) && !['offline', 'paused'].includes(S.state.status));
}
function gefolgtBauen(name) {
  const bild = h('span', { class: 'bild' }), info = h('span', { class: 'lage-zeile' });
  const el = zeile(name, info, { vorn: bild, hinten: [iconknopf('star', `${name} als Favorit`, { art: 'tonal', onclick: () => alsFavorit(name) }), iconknopf('block', `${name} ignorieren`, { onclick: () => ignorieren(name) })], klasse: 'gefolgter', role: 'listitem' });
  return Object.assign(el, { bild, info });
}
function gefolgtZeigen(el, name) {
  wenn(el.bild, Boolean(live.get(name)?.avatar), () => profilbild(name, { bild: live.get(name)?.avatar }));
  kanalInfo(el.info, name);
}

// --- Zeichnen: läuft bei jeder Änderung und bei jedem neuen Stand vom Server ------
function zeichnen() {
  if (!teile || zug) return;
  const d = S.draft, st = S.state, fertig = fertigGeladen();
  live = new Map((st.streamers ?? []).map((s, i) => [s.name, { ...s, da: i < fertig }]));

  abgleichen(teile.favoriten, d.streamers.map((s) => s.username), favoritBauen, favoritZeigen);
  // Frisch entfernte Favoriten zählen erst nach dem Speichern wieder als gefolgt, vorher weiß es niemand
  const bekannt = new Set([...d.streamers, ...S.saved.streamers].map((s) => s.username)), weg = new Set([...d.blacklist, ...S.saved.blacklist]);
  const gefolgt = d.followers ? [...live.keys()].filter((n) => !bekannt.has(n) && !weg.has(n)) : [];
  const davonLive = gefolgt.filter((n) => live.get(n).online), treffer = (nurLive ? davonLive : gefolgt).filter((n) => n.includes(suche));
  const leerlauf = !d.followers && !d.streamers.some((s) => s.enabled), regel = !d.priority.includes('ORDER') ? 'Dafür fehlt unter „Sammeln“ die Regel „Reihenfolge“.' : nachPunkten() ? 'Unter „Sammeln“ geht der Punktestand vor.' : '';

  wenn(teile.ansagen, [leerlauf, regel, S.errors.streamers], () => [
    (leerlauf || S.errors.streamers) && hinweis('Der Miner hat nichts zu tun: Schalte die gefolgten Kanäle ein oder mindestens einen Favoriten.', { ton: 'fehler' }),
    regel && hinweis(`Die Reihenfolge zählt gerade nicht. ${regel}`, { ton: 'warnung', aktion: knopf('Ansehen', { art: 'text', href: '#sammeln/vorrang' }) })]);
  wenn(teile.danach, [d.streamers.length, d.followers, gefolgt.length], () => (!d.streamers.length ? leer('star', 'Noch keine Favoriten', 'Trag oben ein, wen du am liebsten schaust. Favoriten kommen vor allen anderen Kanälen dran.')
    : h('p', {}, icon(d.followers ? 'arrow_downward' : 'block'), d.followers ? `Danach ${gefolgt.length === 1 ? 'kommt 1 gefolgter Kanal' : `kommen ${gefolgt.length ? `${nf.format(gefolgt.length)} gefolgte` : 'die gefolgten'} Kanäle`}, sortiert nach Follow-Datum.` : 'Andere Kanäle werden nicht geschaut.')));

  teile.uebersicht.hidden = !d.followers;
  teile.filter.hidden = gefolgt.length < 2;
  teile.chip.lastChild.textContent = `Live ${nf.format(davonLive.length)}`; teile.chip.setAttribute('aria-pressed', String(nurLive));
  abgleichen(teile.gefolgte, treffer.slice(0, mehr), gefolgtBauen, gefolgtZeigen);
  wenn(teile.rest, [treffer.length, mehr, suche, nurLive, gefolgt.length, d.followers === S.saved.followers, st.status], () => (
    treffer.length > mehr ? knopf(`${nf.format(Math.min(SCHRITT, treffer.length - mehr))} weitere zeigen`, { icon: 'expand_more', onclick: () => { mehr += SCHRITT; zeichnen(); } })
      : !treffer.length && h('p', { class: 'leise' }, !S.saved.followers ? 'Nach dem Speichern erscheinen hier die Kanäle, denen du folgst.'
        : gefolgt.length ? (suche ? `Kein gefolgter Kanal passt zu „${suche}“${nurLive ? ' und ist live' : ''}.` : 'Gerade ist keiner davon live.')
          : live.size && st.status !== 'loading' ? 'Alle geladenen Kanäle sind schon Favoriten oder werden ignoriert.' : 'Hier erscheinen die Kanäle, denen du folgst, sobald der Miner sie geladen hat.')));

  abgleichen(teile.ignorierte, d.blacklist, (n) => chip(n, { onweg: () => nichtIgnorieren(n), role: 'listitem' }));
  teile.ignorierte.hidden = !d.blacklist.length;
  const falsch = Object.entries(S.errors).find(([p]) => p.startsWith('blacklist'));
  wenn(teile.ignoriertInfo, [d.blacklist.length, falsch], () => (falsch ? h('p', { class: 'fehlertext' }, `${d.blacklist[falsch[0].split('.')[1]] ?? ''}: ${falsch[1]}`) : !d.blacklist.length && h('p', { class: 'leise' }, 'Du ignorierst keinen Kanal.')));
}
auf('entwurf', () => { if (teile?.favoriten.isConnected) zeichnen(); });
auf('gespeichert', () => { bleiben = S.seite === 'kanaele'; });

// --- Hinzufügen -------------------------------------------------------------------
/** Kanalname aus einem Namen, @Namen oder Twitch-Link. */
const saeubern = (text) => text.trim().toLowerCase().replace(/^(https?:\/\/)?((www|m|go)\.)?twitch\.tv\/((popout|moderator|u)\/)?/, '').replace(/^@/, '').split(/[/?#]/)[0];
const zerlegen = (text) => text.split(/[\s,;]+/).filter(Boolean);
/** Eingabefeld für einen oder viele Kanäle mit Vorschlägen. eintragen(namen) trägt neue ein; belegt: [[Prüfung, Text], …] für Namen, die es schon gibt. */
function hinzufuegen({ id, name, aktion, i, belegt, eintragen, danach }) {
  let treffer = [], aktiv = -1;
  const meldet = h('div', { class: 'rueckmeldung', role: 'status' }), box = h('div', { class: 'vorschlaege', id: `${id}-liste`, role: 'listbox', 'aria-label': 'Vorschläge', hidden: true });
  const markieren = (nr) => { aktiv = nr; [...box.children].forEach((o, j) => o.setAttribute('aria-selected', String(j === nr))); eingabe.setAttribute('aria-activedescendant', nr >= 0 ? `${id}-${nr}` : ''); };
  const zu = () => { box.hidden = true; eingabe.setAttribute('aria-expanded', 'false'); markieren(-1); };
  const vorschlagen = () => {
    const wort = /[\s,;]$/.test(eingabe.value) ? '' : saeubern(zerlegen(eingabe.value).at(-1) ?? '');
    treffer = wort ? [...live.keys()].filter((n) => n.includes(wort) && !istFavorit(n) && !istIgnoriert(n)).sort((a, b) => b.startsWith(wort) - a.startsWith(wort) || a.localeCompare(b)).slice(0, 5) : [];
    if (!treffer.length) return zu();
    box.replaceChildren(...treffer.map((n, j) => h('div', { id: `${id}-${j}`, role: 'option', 'aria-selected': 'false', onclick: () => waehlen(n) }, profilbild(n, { bild: live.get(n).avatar }), h('span', {}, n), live.get(n).online && h('span', { class: 'lage-live' }, icon('sensors'), 'Live'))));
    box.hidden = false; eingabe.setAttribute('aria-expanded', 'true'); markieren(-1);
  };
  const waehlen = (n) => {
    const davor = zerlegen(eingabe.value).slice(0, -1);
    eingabe.value = [...davor, n].join(' '); zu();
    if (davor.length) { eingabe.value += ' '; eingabe.focus(); } else absenden();
  };
  const absenden = () => {
    const namen = [...new Set(zerlegen(eingabe.value).map((w) => saeubern(w) || w))], frei = [], schlecht = [], doppelt = belegt.map(() => []);
    for (const n of namen) { const nr = belegt.findIndex(([pruefen]) => pruefen(n)); if (!/^[a-z0-9_]{1,25}$/.test(n)) schlecht.push(n); else if (nr >= 0) doppelt[nr].push(n); else frei.push(n); }
    zu(); if (!namen.length) return eingabe.focus();
    if (frei.length) mitBewegung(() => eintragen(frei));
    eingabe.value = schlecht.join(' '); beschriften(); // Falsches bleibt zum Verbessern stehen
    meldet.replaceChildren(...[frei.length && h('p', { class: 'gut' }, icon('check'), h('span', {}, danach(frei)), id === 'neu-favorit' && frei.length === 1 && knopf('Anpassen', { art: 'text', onclick: () => anpassen(frei[0]) })),
      ...belegt.map(([, text], nr) => doppelt[nr].length > 0 && h('p', {}, icon('info'), `${text}: ${aufzaehlen(doppelt[nr])}`)), schlecht.length > 0 && h('p', { class: 'schlecht' }, icon('error'), `Kein gültiger Kanalname: ${aufzaehlen(schlecht)}`)].filter(Boolean));
    if (matchMedia('(pointer: fine)').matches) eingabe.focus();
  };
  const eingabe = h('input', { id, type: 'text', role: 'combobox', placeholder: 'Namen oder Links', 'aria-label': name, 'aria-autocomplete': 'list', 'aria-expanded': 'false', 'aria-controls': `${id}-liste`, spellcheck: false, autocapitalize: 'off', autocomplete: 'off', enterKeyHint: 'done',
    oninput: () => { meldet.replaceChildren(); beschriften(); vorschlagen(); }, onblur: () => setTimeout(zu, 100),
    onkeydown: (e) => {
      const by = { ArrowDown: 1, ArrowUp: -1 }[e.key];
      if (box.hidden) return;
      if (by) { e.preventDefault(); markieren((aktiv + by + treffer.length + (aktiv < 0 && by < 0 ? 1 : 0)) % treffer.length); } else if (e.key === 'Enter' && aktiv >= 0) { e.preventDefault(); waehlen(treffer[aktiv]); } else if (e.key === 'Escape') { e.preventDefault(); zu(); }
    },
    onpaste: (e) => { // Zeilenumbrüche würde das Feld sonst verschlucken
      const text = e.clipboardData.getData('text').trim();
      if (/\s/.test(text)) { e.preventDefault(); eingabe.setRangeText(text.replace(/\s+/g, ' '), eingabe.selectionStart, eingabe.selectionEnd, 'end'); eingabe.dispatchEvent(new Event('input')); }
    } });
  const los = knopf(aktion, { art: 'tonal', icon: i, type: 'submit' });
  const beschriften = () => { const n = new Set(zerlegen(eingabe.value).map(saeubern)).size; los.lastChild.textContent = n > 1 ? `${n} ${aktion.toLowerCase()}` : aktion; };
  box.addEventListener('pointerdown', (e) => e.preventDefault()); // sonst verliert das Feld den Fokus vor dem Klick
  return h('form', { class: 'hinzu', onsubmit: (e) => { e.preventDefault(); absenden(); } }, h('div', { class: 'feld' }, eingabe, los), box, meldet);
}

// --- Kanal anpassen -----------------------------------------------------------------
/** Leere Gruppen weg und Schlüssel sortieren wie der Server, damit „zurück auf Standard“ nicht als Änderung zählt. */
function aufraeumen(s) {
  const sortiert = (o) => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined).sort(([a], [b]) => (a < b ? -1 : 1)));
  const { bet, ...rest } = s.overrides, wetten = sortiert(bet ?? {});
  s.overrides = sortiert(Object.keys(wetten).length ? { ...rest, bet: wetten } : rest);
}
/** Blatt mit den eigenen Einstellungen eines Kanals. Leer heißt überall „wie der Standard“. */
function anpassen(name) {
  const i = platz(name), s = S.draft.streamers[i], base = `streamers.${i}.overrides`, def = S.draft.defaults;
  if (!s) {
    adresse();
    if (/^[a-z0-9_]{1,25}$/.test(name)) meldung(`${name} ist kein Favorit.`, { text: 'Hinzufügen', onclick: () => { if (!istFavorit(name)) { S.draft.blacklist = S.draft.blacklist.filter((n) => n !== name); umbauen((l) => l.push(neuerFavorit(name))); } anpassen(name); } });
    return;
  }
  let zeilen = [], vorher = null, filterZeile, filterFelder = [];
  const kopf = h('p'), knoepfe = h('div', { class: 'anpassen-knopf' }), inhalt = h('div', { class: 'stapel' });
  const wettet = () => s.overrides.make_predictions ?? def.make_predictions;
  const fehlerWeg = (pfad) => { for (const p of Object.keys(S.errors)) if (p.startsWith(pfad)) delete S.errors[p]; };
  const eintrag = (unter, f, wert, wenn) => {
    const pfad = `${base}${unter}`, el = feld(pfad, { ...f, wenn, hint: [f.hint, h('span', { class: 'eigen-marke' }, icon('tune'), f.type === 'number' ? 'Eigener Wert. Leeren setzt ihn auf den Standard zurück.' : 'Eigene Einstellung')] },
      { erben: { value: wert }, onchange: () => { if (f.key === 'delay_mode') delete S.errors[`${pfad}.delay`]; aufraeumen(s); } });
    zeilen.push([el, () => get(S.draft, `${pfad}.${f.key}`) !== undefined]);
    return el;
  };
  const filterBauen = () => {
    filterFelder.forEach((el) => el.remove());
    filterFelder = s.overrides.bet?.filter?.enabled ? FILTER_FIELDS().map((f) => feld(`${base}.bet.filter`, { ...f, wenn: wettet })) : [];
    filterZeile.after(...filterFelder);
  };
  const filterWert = () => { const f = s.overrides.bet?.filter; return f ? (f.enabled ? 'an' : 'aus') : ''; };
  const filter = () => {
    const f = def.bet.filter, wahl = gruppe('Filter', [['', `Standard (${f.enabled ? 'an' : 'aus'})`], ['an', 'Eigener Filter'], ['aus', 'Aus']], filterWert(), (v) => {
      put(s.overrides, 'bet.filter', v === '' ? undefined : { ...clone(s.overrides.bet?.filter ?? f), enabled: v === 'an' });
      fehlerWeg(`${base}.bet.filter`); aufraeumen(s); filterBauen(); geaendert();
    });
    filterZeile = zeile('Filter', ['Es wird nur gewettet, wenn diese Bedingung stimmt.', f.enabled && ` Standard: ${T.by[f.by]} ${T.where[f.where]} ${nf.format(f.value)}.`, h('span', { class: 'eigen-marke' }, icon('tune'), 'Eigene Einstellung')], { hinten: wahl, klasse: 'einstellung a-umbruch' });
    zeilen.push([filterZeile, () => Boolean(s.overrides.bet?.filter)]);
    return filterZeile;
  };
  const bauen = () => {
    zeilen = []; filterFelder = [];
    const schalten = (k, hint) => { const f = SWITCH_FIELDS.find((x) => x.key === k); return eintrag('', { ...f, hint: hint ?? f.hint }, def[k]); };
    const zeigen = (f) => () => Boolean(S.errors[`${base}.bet.${f.key}`]) || (wettet() && (!f.only || f.only({ ...def.bet, ...s.overrides.bet })));
    inhalt.replaceChildren(
      abschnitt('Sammeln', null, liste(SWITCH_FIELDS.filter((f) => f.key !== 'make_predictions').map((f) => schalten(f.key)))),
      abschnitt('Chat', null, liste([eintrag('', CHAT_FIELD(), def.chat)])),
      abschnitt('Wetten', null, liste([schalten('make_predictions', 'Setzt auf diesem Kanal Punkte bei Vorhersagen.'), ...BET_FIELDS().map((f) => eintrag('.bet', f, def.bet[f.key], zeigen(f))), filter()])));
    filterBauen();
  };
  const stand = () => {
    const n = eigene(s);
    for (const [el, eigen] of zeilen) el.classList.toggle('eigen', eigen());
    filterZeile.hidden = !wettet();
    wenn(kopf, n > 0 && n, () => [h('b', {}, n ? eigeneText(n) : 'Alles wie der Standard'), h('span', {}, 'Der Standard steht unter ', h('a', { href: '#sammeln/was', onclick: () => fenster.box.close() }, 'Sammeln'), ' und ', h('a', { href: '#wetten/einsatz', onclick: () => fenster.box.close() }, 'Wetten'), '.')]);
    wenn(knoepfe, n ? 'alles' : vorher ? 'zurueck' : '', () => (n ? knopf('Alles auf Standard', { icon: 'restart_alt', onclick: () => { vorher = clone(s.overrides); setzen({}); } })
      : vorher && knopf('Rückgängig', { icon: 'undo', art: 'text', onclick: () => { const alt = vorher; vorher = null; setzen(alt); } })));
  };
  const setzen = (werte) => { s.overrides = werte; fehlerWeg(base); bauen(); geaendert(); knoepfe.querySelector('button')?.focus(); };

  bauen();
  const ab = auf('entwurf', stand), z = live.get(name);
  const fenster = blatt(name, () => [h('div', { class: 'anpassen-kopf' }, profilbild(name, { bild: z?.avatar, groesse: 'l' }), h('div', {}, h('p', { class: 'leise' }, `Platz ${i + 1} von ${S.draft.streamers.length}${z?.da ? `, ${punkte(z.points)}` : ''}`), kopf, knoepfe)), inhalt], { klasse: 'anpassen', onclose: () => { ab(); adresse(); } });
  stand();
}
/** Nimmt den Kanalnamen wieder aus der Adresse, damit das Blatt beim nächsten Neubau zu bleibt. */
function adresse() {
  if (S.seite !== 'kanaele' || !S.rest || !location.hash.startsWith('#kanaele')) return;
  S.rest = ''; history.replaceState(null, '', `#kanaele/${S.teil}`);
}

// --- Seite ------------------------------------------------------------------------
export default {
  titel: 'Kanäle', icon: 'live_tv', intro: 'Wen der Miner schaut und in welcher Reihenfolge.',
  bauen({ teil, rest }) {
    const d = S.draft, gewaehlt = TEILE.some(([k]) => k === teil) ? teil : 'liste', box = (klasse, props) => h('div', { class: klasse, ...props });
    const vorne = d.priority.slice(0, Math.max(0, d.priority.indexOf('ORDER'))).map((p) => T.priority[p][0]);
    zug = false;
    teile = {
      favoriten: liste([], { klasse: 'favoriten-liste', role: 'list', 'aria-label': 'Favoriten' }), danach: box('danach'), ansagen: box('ansagen'), ansage: box('unsichtbar', { role: 'status' }),
      gefolgte: liste([], { role: 'list', 'aria-label': 'Gefolgte Kanäle' }), rest: box('rest'), uebersicht: box('uebersicht'), filter: box('filter'),
      ignorierte: box('chips', { role: 'list', 'aria-label': 'Ignorierte Kanäle' }), ignoriertInfo: box('ignoriert-info'),
      chip: chip('Live', { an: nurLive, onclick: () => { nurLive = !nurLive; mehr = ANFANG; zeichnen(); } }),
    };
    teile.filter.append(suchfeld('Gefolgte Kanäle suchen', suche, (v) => { suche = v.trim().toLowerCase(); mehr = ANFANG; zeichnen(); }), teile.chip);
    teile.uebersicht.append(teile.filter, teile.gefolgte, teile.rest);

    const wurzel = h('div', { class: 'kanaele', dataset: { teil: gewaehlt } },
      gruppe('Bereich', TEILE, gewaehlt, (v) => { wurzel.dataset.teil = v; S.teil = v; S.rest = ''; history.replaceState(null, '', `#kanaele/${v}`); scrollTo(0, 0); }, { klasse: 'voll umschalter' }),
      abschnitt('Favoriten', ['Wer oben steht, kommt zuerst dran.', vorne.length > 0 && !nachPunkten() && [' Nur ', h('a', { href: '#sammeln/vorrang' }, new Intl.ListFormat('de').format(vorne)), ' gehen vor.']], [
        hinzufuegen({ id: 'neu-favorit', name: 'Kanäle zu den Favoriten, mehrere mit Leerzeichen trennen', aktion: 'Hinzufügen', i: 'add', belegt: [[istFavorit, 'Schon Favorit'], [istIgnoriert, 'Wird ignoriert']],
          eintragen: (namen) => umbauen((l) => l.push(...namen.map(neuerFavorit))),
          danach: (namen) => (namen.length > 1 ? `${nf.format(namen.length)} Favoriten hinzugefügt: ${aufzaehlen(namen)}` : `${namen[0]} steht jetzt auf Platz ${S.draft.streamers.length}.`) }),
        teile.ansagen, teile.favoriten, teile.danach, h('p', { id: 'griffhilfe', hidden: true }, 'Pfeiltasten verschieben um einen Platz, Pos 1 und Ende ganz nach oben oder unten.'), teile.ansage], { klasse: 'teil-liste' }),
      abschnitt('Gefolgte Kanäle', 'Kommen nach den Favoriten dran. Neue Follows findet der Miner jede Stunde von selbst, Änderungen gelten ohne Neustart.', [
        liste([feld('', { key: 'followers', label: 'Alle gefolgten Kanäle laden', hint: 'Aus: Es werden nur deine Favoriten geschaut.', type: 'bool' }, { onchange: () => delete S.errors.streamers }),
          feld('', { key: 'followers_order', label: 'Reihenfolge', hint: 'Sortiert nach dem Datum, an dem du gefolgt bist.', type: 'select', options: [['ASC', 'Älteste zuerst'], ['DESC', 'Neueste zuerst']], wenn: () => S.draft.followers })]),
        teile.uebersicht], { klasse: 'teil-gefolgt' }),
      abschnitt('Ignorierte Kanäle', 'Werden nie geschaut, auch wenn du ihnen folgst.', [
        hinzufuegen({ id: 'neu-ignoriert', name: 'Kanäle ignorieren, mehrere mit Leerzeichen trennen', aktion: 'Ignorieren', i: 'block', belegt: [[istIgnoriert, 'Wird schon ignoriert'], [istFavorit, 'Ist Favorit, bitte erst dort entfernen']],
          eintragen: (namen) => { S.draft.blacklist.push(...namen); geaendert(); }, danach: (namen) => `${aufzaehlen(namen)} ${namen.length > 1 ? 'werden' : 'wird'} ab jetzt ignoriert.` }),
        teile.ignorierte, teile.ignoriertInfo,
        hinweis('Kanäle, die rund um die Uhr senden, füllen Lücken und bringen Drops mit. Sie gehören eher ans Ende der Favoriten als hierher.')], { klasse: 'teil-ignoriert' }));
    zeichnen();

    // Nach einem Fehler beim Speichern das richtige Blatt öffnen, sonst den Kanal aus der Adresse
    const falsch = S.errors !== gemeldet && Object.keys(S.errors).map((p) => p.match(/^streamers\.(\d+)\.overrides/)?.[1]).find(Boolean), springen = teil && !bleiben;
    gemeldet = S.errors; bleiben = false;
    setTimeout(() => { // erst wenn die Seite steht
      if (!wurzel.isConnected) return;
      const kanal = falsch ? S.draft.streamers[falsch]?.username : rest;
      if (kanal) teile.favoriten.zeilen.get(kanal)?.scrollIntoView({ block: 'center' }); else if (springen && !wurzel.firstChild.offsetParent) wurzel.querySelector(`.teil-${gewaehlt}`).scrollIntoView({ block: 'nearest' });
      if (kanal) anpassen(kanal);
    });
    return wurzel;
  },
  stand: zeichnen,
};
