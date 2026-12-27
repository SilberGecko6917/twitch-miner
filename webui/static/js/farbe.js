// Material You: rechnet aus einer Startfarbe das ganze Farbschema aus (Googles material-color-utilities, Spec 2025).
import { Hct, MaterialDynamicColors, SchemeExpressive, SchemeVibrant, SchemeTonalSpot, QuantizerCelebi, Score, Blend,
  argbFromHex, hexFromArgb, argbFromRgb } from '../vendor/material-color.js';

const farben = new MaterialDynamicColors();
const ROLLEN = ['surface', 'surfaceDim', 'surfaceBright', 'surfaceContainerLowest', 'surfaceContainerLow', 'surfaceContainer', 'surfaceContainerHigh', 'surfaceContainerHighest',
  'onSurface', 'onSurfaceVariant', 'outline', 'outlineVariant', 'inverseSurface', 'inverseOnSurface', 'scrim',
  ...['primary', 'secondary', 'tertiary', 'error'].flatMap((n) => [n, `${n}Dim`, `on${n[0].toUpperCase()}${n.slice(1)}`, `${n}Container`, `on${n[0].toUpperCase()}${n.slice(1)}Container`]), 'inversePrimary'];
const ARTEN = { expressive: SchemeExpressive, vibrant: SchemeVibrant, tonal: SchemeTonalSpot };
export const STANDARD = { color: '#9146ff', variant: 'expressive' };
/** Farben mit fester Bedeutung. Sie werden zur Startfarbe hin verschoben, damit sie dazugehören. */
const FEST = {
  gut: '#2e9e5b', warnung: '#e0a100', live: '#f0384b',
  watch: '#7c6cff', claim: '#1fa97c', streak: '#f08a24', raid: '#2f8fe8', bets: '#e0509a', other: '#8b8f98',
};
/** Helligkeit der Quellenfarben [hell, dunkel]: Nachbarn unterscheiden sich auch bei Farbfehlsichtigkeit. */
const TON = { watch: [42, 58], claim: [32, 76], streak: [49, 58], raid: [49, 76], bets: [32, 58], other: [49, 84] };
const kebab = (s) => s.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`);
const HEX = /^#[0-9a-f]{6}$/i;

const dunkelSystem = matchMedia('(prefers-color-scheme: dark)');
export const istDunkel = () => { const t = speicher('theme'); return t ? t === 'dark' : dunkelSystem.matches; };
export function speicher(key, value) {
  try { if (value === undefined) return localStorage.getItem(key) ?? ''; if (value === '') localStorage.removeItem(key); else localStorage.setItem(key, value); } catch { /* privates Fenster */ }
  return value ?? '';
}

/** Alle Farbrollen als { '--md-primary': '#…' }. */
export function schema({ color, variant } = STANDARD, dunkel = istDunkel()) {
  const start = argbFromHex(HEX.test(color ?? '') ? color : STANDARD.color);
  const s = new (ARTEN[variant] ?? SchemeExpressive)(Hct.fromInt(start), dunkel, 0, '2025', 'phone'), out = {};
  for (const rolle of ROLLEN) out[`--md-${kebab(rolle)}`] = hexFromArgb(farben[rolle]().getArgb(s));
  if (dunkel) { // Laut Spec ist diese Fläche im Dunkeln fast schwarz. Etwas heller wirken Knöpfe und Auswahl nicht wie ausgeschaltet.
    out['--md-secondary-container'] = hexFromArgb(s.secondaryPalette.tone(28)); out['--md-on-secondary-container'] = hexFromArgb(s.secondaryPalette.tone(92));
  }
  for (const [name, hex] of Object.entries(FEST)) {
    const hct = Hct.fromInt(Blend.harmonize(argbFromHex(hex), start)), ton = (t, c = hct.chroma) => hexFromArgb(Hct.from(hct.hue, c, t).toInt());
    out[`--${name}`] = ton((TON[name] ?? [44, 76])[dunkel ? 1 : 0]);
    out[`--${name}-flaeche`] = ton(dunkel ? 28 : 90, Math.min(hct.chroma, 40));
    out[`--auf-${name}-flaeche`] = ton(dunkel ? 90 : 22);
  }
  return out;
}
let zuletzt = STANDARD;
/** Setzt das Farbschema auf die Seite. Ohne Angabe: das zuletzt benutzte neu rechnen (hell/dunkel gewechselt). */
export function faerben(look = zuletzt) {
  zuletzt = { color: look?.color ?? STANDARD.color, variant: look?.variant ?? STANDARD.variant };
  const root = document.documentElement, dunkel = istDunkel(), werte = schema(zuletzt, dunkel);
  for (const [k, v] of Object.entries(werte)) root.style.setProperty(k, v);
  root.dataset.theme = dunkel ? 'dark' : 'light'; root.style.colorScheme = dunkel ? 'dark' : 'light';
  let meta = document.querySelector('meta[name=theme-color]');
  if (!meta) { meta = document.createElement('meta'); meta.name = 'theme-color'; document.head.append(meta); }
  meta.content = werte['--md-surface'];
  speicher('look', JSON.stringify(zuletzt));
}
dunkelSystem.addEventListener('change', () => faerben());
/** Farbe vom letzten Besuch, damit die Seite beim Laden nicht umspringt. */
export function vorfaerben() { try { faerben(JSON.parse(speicher('look') || 'null') ?? STANDARD); } catch { faerben(STANDARD); } }

/** Die prägenden Farben eines Bildes (data:-URL oder eigener Pfad), beste zuerst, höchstens vier. */
export async function farbenAusBild(src) {
  const img = await new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = src; });
  const c = document.createElement('canvas'); c.width = c.height = 96;
  const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(img, 0, 0, 96, 96);
  const d = g.getImageData(0, 0, 96, 96).data, pixel = [];
  for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 200) pixel.push(argbFromRgb(d[i], d[i + 1], d[i + 2]));
  return pixel.length ? Score.score(QuantizerCelebi.quantize(pixel, 128)).slice(0, 4).map(hexFromArgb) : [];
}
