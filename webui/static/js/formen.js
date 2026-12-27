// Die Formen von M3 Expressive als SVG-Pfade: Kekse, Kleeblätter, Sonnen. Dazu Ladeanzeige, Welle und Profilbilder.
import { h, svg } from './dom.js';

const PUNKTE = 144;
/** zacken: Zahl der Ausbuchtungen, tiefe: 0 = Kreis. Alle Formen haben gleich viele Punkte und lassen sich deshalb ineinander morphen. */
export const FORMEN = {
  kreis: [1, 0], keks4: [4, .085], keks6: [6, .055], keks7: [7, .048], keks9: [9, .036], keks12: [12, .027], klee4: [4, .15], klee8: [8, .065], sonne: [10, .05], blume: [6, .1],
};
const radien = ([zacken, tiefe]) => Array.from({ length: PUNKTE }, (_, i) => 1 - tiefe + tiefe * Math.cos((i / PUNKTE) * Math.PI * 2 * zacken));
const pfad = (r, groesse = 100, dreh = 0) => {
  const m = groesse / 2;
  return `M${r.map((v, i) => { const a = (i / PUNKTE) * Math.PI * 2 - Math.PI / 2 + dreh; return `${(m + Math.cos(a) * v * m).toFixed(2)} ${(m + Math.sin(a) * v * m).toFixed(2)}`; }).join('L')}Z`;
};
export const form = (name, groesse = 100) => pfad(radien(FORMEN[name] ?? FORMEN.kreis), groesse);

/** Immer dieselbe Form für denselben Namen, damit man Kanäle wiedererkennt. */
const REIHE = ['keks9', 'klee4', 'keks6', 'sonne', 'keks4', 'keks12', 'blume', 'keks7', 'klee8'];
const zahl = (text) => [...text].reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7);
export const formVon = (name) => REIHE[zahl(name) % REIHE.length];

let nr = 0;
/** Profilbild in einer M3-Form. Ohne Bild: Anfangsbuchstabe. groesse: 's' 40px, 'm' 56px, 'l' 96px, 'xl' 144px */
export function profilbild(name, { bild = false, groesse = 's', gestalt = formVon(name), an = false } = {}) {
  const id = `form${++nr}`, d = form(gestalt);
  const buchstabe = svg('text', { x: 50, y: 52, 'text-anchor': 'middle', 'dominant-baseline': 'central' }); buchstabe.textContent = name[0]?.toUpperCase() ?? '?';
  return svg('svg', { viewBox: '0 0 100 100', class: `profil profil-${groesse} ton-${zahl(name) % 3} ${an ? 'an' : ''}`, 'aria-hidden': 'true' },
    svg('defs', {}, svg('clipPath', { id }, svg('path', { d }))), svg('path', { d, class: 'grund' }), buchstabe,
    bild && svg('image', { href: `/avatar/${encodeURIComponent(name)}`, width: 100, height: 100, preserveAspectRatio: 'xMidYMid slice', 'clip-path': `url(#${id})` }));
}
/** Ruhende Form als Untergrund für ein Icon, z. B. in leeren Ansichten. */
export const formflaeche = (gestalt, inhalt, klasse = '') => h('span', { class: `formflaeche ${klasse}` }, svg('svg', { viewBox: '0 0 100 100', 'aria-hidden': 'true' }, svg('path', { d: form(gestalt) })), inhalt);

const ruhig = matchMedia('(prefers-reduced-motion: reduce)');
/** Ladeanzeige von M3 Expressive: eine Form, die sich dreht und verwandelt. */
export function laden(text = 'Lädt', groesse = 'm') {
  const folge = ['sonne', 'keks9', 'keks4', 'klee4', 'keks7', 'blume'].map((n) => radien(FORMEN[n])), p = svg('path', { d: pfad(folge[0]) });
  const el = h('div', { class: `laden laden-${groesse}`, role: 'progressbar', 'aria-label': text }, svg('svg', { viewBox: '0 0 100 100', 'aria-hidden': 'true' }, p));
  if (ruhig.matches) return el;
  const TAKT = 650, start = performance.now(), feder = (t) => 1 - Math.exp(-6 * t) * Math.cos(7 * t);
  let da = false;
  const schritt = (jetzt) => {
    if (el.isConnected) da = true; else if (da || jetzt - start > 5000) return; // aus der Seite entfernt
    const t = Math.max(0, jetzt - start) / TAKT, i = Math.floor(t), k = feder(t - i), a = folge[i % folge.length], b = folge[(i + 1) % folge.length];
    p.setAttribute('d', pfad(a.map((v, j) => v + (b[j] - v) * k), 100, (i + k) * (Math.PI / 2) + t * .35));
    requestAnimationFrame(schritt);
  };
  requestAnimationFrame(schritt);
  return el;
}

/** Welliger Fortschrittsbalken. wert: 0 bis 1. Mit .setze(wert) weiterschieben, ohne neu zu bauen. */
export function welle(wert, { text = 'Fortschritt', bewegt = true } = {}) {
  const LAENGE = 40, d = `M0 7${Array.from({ length: 60 }, () => `q${LAENGE / 4} -5 ${LAENGE / 2} 0t${LAENGE / 2} 0`).join('')}`;
  const el = h('div', { class: `welle ${bewegt ? 'bewegt' : ''}`, role: 'progressbar', 'aria-label': text, 'aria-valuemin': 0, 'aria-valuemax': 100 },
    h('div', { class: 'welle-an' }, svg('svg', { class: 'welle-linie', 'aria-hidden': 'true', height: 14, width: 2400 }, svg('path', { d }))), h('div', { class: 'welle-rest' }));
  el.setze = (v) => { const p = Math.max(0, Math.min(1, v || 0)); el.style.setProperty('--wert', p); el.setAttribute('aria-valuenow', Math.round(p * 100)); };
  el.setze(wert);
  return el;
}
