// Bausteine nach Material 3 Expressive. Aussehen: css/bausteine.css. Seiten bauen nichts davon selbst nach.
import { h, svg } from './dom.js';
import { ICONS } from '../vendor/icons.js';
import { formflaeche, profilbild } from './formen.js';

export function icon(name, { voll = false, klasse = '' } = {}) {
  const [umriss, gefuellt] = ICONS[name] ?? ICONS.help;
  return svg('svg', { viewBox: '0 -960 960 960', class: `icon ${klasse}`, 'aria-hidden': 'true' }, svg('path', { d: voll ? gefuellt ?? umriss : umriss }));
}
/** Knopf. art: voll | tonal | umriss | text | gefahr. groesse: xs | s | m | l. Mit href wird es ein Link. */
export function knopf(text, { icon: i, art = 'tonal', groesse = 's', klasse = '', ...rest } = {}) {
  return h(rest.href ? 'a' : 'button', { ...(rest.href ? {} : { type: 'button' }), ...rest, class: `knopf k-${art} g-${groesse} ${klasse}` }, i && icon(i), h('span', {}, text));
}
/** Runder Knopf nur mit Icon. text ist Pflicht: Tooltip und Name für Screenreader. gedrueckt: true/false macht ihn zum Umschalter. */
export function iconknopf(i, text, { art = 'text', groesse = 's', klasse = '', gedrueckt, ...rest } = {}) {
  return h(rest.href ? 'a' : 'button', { ...(rest.href ? {} : { type: 'button' }), title: text, 'aria-label': text, 'aria-pressed': gedrueckt === undefined ? undefined : String(gedrueckt), ...rest, class: `knopf nur k-${art} g-${groesse} ${klasse}` }, icon(i, { voll: gedrueckt }));
}
/** Verbundene Knopfgruppe (eine Auswahl), z. B. für Zeiträume. wahl: [[wert, text, icon?], …]. Mit .setze(wert) von außen umstellen. */
export function gruppe(name, wahl, wert, onpick, { klasse = '' } = {}) {
  const el = h('div', { class: `gruppe ${klasse}`, role: 'radiogroup', 'aria-label': name });
  const setze = (neu) => { for (const b of el.children) { const an = b.dataset.wert === String(neu); b.setAttribute('aria-checked', String(an)); b.tabIndex = an ? 0 : -1; } };
  el.append(...wahl.map(([v, text, i]) => h('button', { type: 'button', role: 'radio', dataset: { wert: v }, onclick: () => { setze(v); onpick(v); } }, i && icon(i), h('span', {}, text))));
  el.addEventListener('keydown', (e) => {
    const schritt = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (!schritt) return;
    e.preventDefault(); const alle = [...el.children], ziel = alle[(alle.indexOf(document.activeElement) + schritt + alle.length) % alle.length]; ziel.focus(); ziel.click();
  });
  setze(wert); el.setze = setze;
  return el;
}
/** Filter-Chip (an/aus) oder, mit onweg, ein Chip mit Kreuz zum Entfernen. */
export const chip = (text, { an, icon: i, onclick, onweg, klasse = '', ...rest } = {}) => (onweg
  ? h('span', { class: `chip fest ${klasse}`, ...rest }, i && icon(i), h('span', {}, text), h('button', { type: 'button', 'aria-label': `${text} entfernen`, title: 'Entfernen', onclick: onweg }, icon('close')))
  : h('button', { type: 'button', class: `chip ${klasse}`, 'aria-pressed': an === undefined ? undefined : String(an), onclick, ...rest }, h('span', { class: 'chip-icon' }, icon(an ? 'check' : i ?? 'check')), h('span', {}, text)));
/** Kleines Etikett. ton: gut | warnung | fehler | live | primaer | leise */
export const etikett = (text, ton = 'leise', i) => h('span', { class: `etikett e-${ton}` }, i && icon(i, { voll: true }), text);

/** Kanal als Pille mit Profilbild, mit href als Link. */
export const kanalpille = (name, { bild = false, href } = {}) => h(href ? 'a' : 'span', { class: 'kanalpille', href }, profilbild(name, { bild }), h('span', {}, name));

export function schalter(an, onchange, props = {}) {
  const el = h('input', { type: 'checkbox', role: 'switch', checked: Boolean(an), onchange: (e) => onchange(e.target.checked), ...props });
  return h('span', { class: 'schalter' }, el, h('span', { class: 'schiene', 'aria-hidden': 'true' }, h('span', { class: 'knauf' }, icon('check'))));
}
/** Auswahlfeld. wahl: [[wert, text], …] */
export function auswahl(wahl, wert, onpick, props = {}) {
  const el = h('select', { ...props, onchange: (e) => onpick(e.target.value) }, wahl.map(([v, text]) => h('option', { value: v }, text)));
  el.value = wert ?? '';
  return h('span', { class: 'auswahl' }, el, icon('expand_more'));
}
/** Schieberegler von M3 Expressive mit Zahl daneben. */
export function regler(wert, onchange, { min = 0, max = 100, step = 1, einheit = '', ...props } = {}) {
  const zahl = h('output', { class: 'regler-zahl' }), el = h('input', { type: 'range', min, max, step, value: wert, ...props });
  const zeigen = () => { el.style.setProperty('--wert', (el.value - min) / (max - min)); zahl.textContent = `${el.value}${einheit ? ` ${einheit}` : ''}`; };
  el.addEventListener('input', () => { zeigen(); onchange(Number(el.value)); }); zeigen();
  return h('span', { class: 'regler' }, el, zahl);
}
export const suchfeld = (text, wert, oninput) => h('label', { class: 'suche' }, icon('search'), h('input', { type: 'search', placeholder: text, 'aria-label': text, value: wert, spellcheck: false, autocapitalize: 'off', oninput: (e) => oninput(e.target.value) }));

/** Abschnitt: Überschrift, Erklärung und Inhalt. aktionen stehen rechts neben der Überschrift. */
export const abschnitt = (titel, text, inhalt, { aktionen, klasse = '', id } = {}) => h('section', { class: `abschnitt ${klasse}`, id },
  (titel || aktionen) && h('header', {}, h('div', { class: 'kopf' }, titel && h('h2', {}, titel), text && h('p', {}, text)), aktionen && h('div', { class: 'aktionen' }, aktionen)), inhalt);
/** Karte. ton: '' | hoch | primaer | sekundaer | tertiaer | umriss */
export const karte = (inhalt, { ton = '', klasse = '', ...rest } = {}) => h('div', { class: `karte ${ton && `t-${ton}`} ${klasse}`, ...rest }, inhalt);
/** Verbundene Liste wie in den Android-Einstellungen: Zeilen mit 2px Fuge, außen rund, innen eckig. */
export const liste = (zeilen, { klasse = '', ...rest } = {}) => h('div', { class: `liste ${klasse}`, ...rest }, zeilen);
/** Zeile einer Liste. vorn/hinten: Elemente; unten: Element in voller Breite darunter. Mit onclick/href ist die ganze Zeile klickbar. */
export function zeile(titel, text, { vorn, hinten, unten, klasse = '', ...rest } = {}) {
  const klickbar = rest.onclick || rest.href;
  return h(rest.href ? 'a' : klickbar ? 'button' : 'div', { ...(klickbar && !rest.href ? { type: 'button' } : {}), ...rest, class: `zeile ${klickbar ? 'klickbar' : ''} ${klasse}` },
    vorn && h('span', { class: 'vorn' }, vorn), h('span', { class: 'mitte' }, h('span', { class: 'titel' }, titel), text && h('span', { class: 'text' }, text)), hinten && h('span', { class: 'hinten' }, hinten), unten && h('span', { class: 'unten' }, unten));
}
/** Hinweis. ton: info | warnung | fehler | gut */
export const hinweis = (text, { ton = 'info', aktion } = {}) => h('div', { class: `hinweis h-${ton}`, role: ton === 'fehler' ? 'alert' : undefined }, icon({ info: 'info', warnung: 'warning', fehler: 'error', gut: 'check' }[ton], { voll: true }), h('div', {}, text), aktion);
/** Leere Ansicht: Form mit Icon, ein Satz, was hier erscheinen wird, optional ein Knopf. */
export const leer = (i, titel, text, aktion, gestalt = 'keks9') => h('div', { class: 'leer' }, formflaeche(gestalt, icon(i, { voll: true })), h('h3', {}, titel), text && h('p', {}, text), aktion);

// --- Fenster ----------------------------------------------------------------
/** Öffnet ein Fenster. Ein Klick daneben schließt es, aber nur, wenn er dort auch begonnen hat: nicht beim Markieren von Text und nicht auf dem eigenen Rand. */
function oeffnen(box) {
  const daneben = (e) => { const r = box.getBoundingClientRect(); return e.target === box && (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom); };
  let begonnen = false;
  box.addEventListener('pointerdown', (e) => { begonnen = daneben(e); });
  box.addEventListener('click', (e) => { if (begonnen && daneben(e) && box.dispatchEvent(new Event('cancel', { cancelable: true }))) box.close(); begonnen = false; });
  box.addEventListener('close', () => box.remove());
  document.body.append(box); box.showModal();
  return box;
}
/** Fragt nach. Gibt true oder false zurück. */
export const frage = (titel, text, ja, { gefahr = false, icon: i } = {}) => new Promise((ok) => {
  const box = h('dialog', { class: 'dialog', 'aria-label': titel }, i && icon(i, { klasse: 'dialog-icon' }), h('h2', {}, titel), h('p', {}, text),
    h('div', { class: 'dialog-aktionen' }, knopf('Abbrechen', { art: 'text', onclick: () => box.close('') }), knopf(ja, { art: gefahr ? 'gefahr' : 'voll', onclick: () => box.close('ja') })));
  box.addEventListener('close', () => ok(box.returnValue === 'ja'));
  oeffnen(box);
});
/** Fenster mit Eingaben. Wirft `senden` einen Fehler, bleibt es offen und zeigt ihn an. */
export function formular(titel, text, felder, aktion, senden, { gefahr = false } = {}) {
  const fehler = h('p', { class: 'fehlertext', role: 'alert' }), los = h('button', { class: `knopf k-${gefahr ? 'gefahr' : 'voll'} g-s` }, h('span', {}, aktion));
  const box = h('dialog', { class: 'dialog', 'aria-label': titel }, h('form', { onsubmit: async (e) => {
    e.preventDefault(); fehler.textContent = ''; los.disabled = true;
    try { await senden(e.target.elements); box.close(); } catch (err) { fehler.textContent = err.message; } finally { los.disabled = false; }
  } }, h('h2', {}, titel), text && h('p', {}, text), felder, fehler, h('div', { class: 'dialog-aktionen' }, knopf('Abbrechen', { art: 'text', onclick: () => box.close() }), los)));
  return oeffnen(box);
}
export const passwortfeld = (name, text, ac = 'current-password') => h('label', { class: 'feld breit' }, h('span', {}, text), h('input', { name, type: 'password', autocomplete: ac, required: true, minLength: ac === 'new-password' ? 10 : 0 }));
/** Blatt von unten (Handy) oder von rechts (ab 840px). bauen(schliessen) liefert den Inhalt. Gibt { box, schliessen } zurück. */
export function blatt(titel, bauen, { klasse = '', onclose } = {}) {
  const schliessen = () => { if (!box.open || box.classList.contains('geht')) return; box.classList.add('geht'); setTimeout(() => box.close(), 200); };
  const box = h('dialog', { class: `blatt ${klasse}`, 'aria-label': titel, oncancel: (e) => { e.preventDefault(); schliessen(); } },
    h('div', { class: 'blatt-kopf' }, h('h2', {}, titel), iconknopf('close', 'Schließen', { onclick: schliessen })), h('div', { class: 'blatt-inhalt' }, bauen(schliessen)));
  if (onclose) box.addEventListener('close', onclose);
  oeffnen(box);
  return { box, schliessen };
}
/** Menü an einem Knopf. eintraege: [{ text, icon, onclick, gefahr, href } | null (Trennlinie), …] */
export function menue(anker, eintraege) {
  const box = h('div', { class: 'menue', popover: 'auto', role: 'menu' }, eintraege.map((e) => (e ? h(e.href ? 'a' : 'button', { ...(e.href ? { href: e.href, target: '_blank', rel: 'noreferrer' } : { type: 'button' }), role: 'menuitem', class: e.gefahr ? 'gefahr' : '', onclick: () => { schliessen(); e.onclick?.(); } }, e.icon && icon(e.icon), h('span', {}, e.text)) : h('hr'))));
  // Browser ohne popover (vor Safari 17): dieselbe Liste als gewöhnliches Element, das sich selbst schließt
  const einfach = !box.showPopover, daneben = (e) => { if (!box.contains(e.target)) weg(); };
  const weg = () => { box.remove(); anker.setAttribute('aria-expanded', 'false'); removeEventListener('pointerdown', daneben, true); };
  const schliessen = () => (einfach ? weg() : box.hidePopover());
  (einfach && anker.closest('dialog') || document.body).append(box); box.addEventListener('toggle', (e) => { if (e.newState === 'closed') weg(); });
  box.addEventListener('keydown', (e) => {
    if (einfach && e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); weg(); return anker.focus(); }
    const by = { ArrowDown: 1, ArrowUp: -1 }[e.key]; if (!by) return;
    e.preventDefault(); const alle = [...box.querySelectorAll('[role=menuitem]')]; alle[(alle.indexOf(document.activeElement) + by + alle.length) % alle.length].focus();
  });
  if (einfach) { box.classList.add('offen'); addEventListener('pointerdown', daneben, true); } else box.showPopover();
  anker.setAttribute('aria-expanded', 'true');
  const a = anker.getBoundingClientRect(), b = box.getBoundingClientRect(), unten = a.bottom + 4 + b.height < innerHeight;
  box.style.left = `${Math.max(8, Math.min(a.right - b.width, innerWidth - b.width - 8))}px`; box.style.top = `${unten ? a.bottom + 4 : Math.max(8, a.top - b.height - 4)}px`;
  box.querySelector('[role=menuitem]')?.focus();
}
let timer;
/** Kurze Meldung unten. aktion: { text, onclick }, dauer in Millisekunden für längere Texte */
export function meldung(text, aktion, dauer = aktion ? 8000 : 4500) {
  const el = document.getElementById('meldung');
  el.replaceChildren(h('span', {}, text), ...(aktion ? [knopf(aktion.text, { art: 'text', onclick: () => { el.classList.remove('da'); aktion.onclick(); } })] : []));
  el.classList.add('da'); clearTimeout(timer); timer = setTimeout(() => el.classList.remove('da'), dauer);
}
