// Material You: works out the whole color scheme from one seed color (Google's material-color-utilities, spec 2025).
import { Hct, MaterialDynamicColors, SchemeExpressive, SchemeVibrant, SchemeTonalSpot, QuantizerCelebi, Score, Blend,
  argbFromHex, hexFromArgb, argbFromRgb } from '../vendor/material-color.js';
import { pref } from './prefs.js';

const dynamic = new MaterialDynamicColors();
const ROLES = ['surface', 'surfaceDim', 'surfaceBright', 'surfaceContainerLowest', 'surfaceContainerLow', 'surfaceContainer', 'surfaceContainerHigh', 'surfaceContainerHighest',
  'onSurface', 'onSurfaceVariant', 'outline', 'outlineVariant', 'inverseSurface', 'inverseOnSurface', 'scrim',
  ...['primary', 'secondary', 'tertiary', 'error'].flatMap((n) => [n, `${n}Dim`, `on${n[0].toUpperCase()}${n.slice(1)}`, `${n}Container`, `on${n[0].toUpperCase()}${n.slice(1)}Container`]), 'inversePrimary'];
const VARIANTS = { expressive: SchemeExpressive, vibrant: SchemeVibrant, tonal: SchemeTonalSpot };
export const DEFAULT_LOOK = { color: '#9146ff', variant: 'expressive' };
/** Colors with a fixed meaning. They are shifted towards the seed color so that they belong to the rest. */
const FIXED = {
  good: '#2e9e5b', warning: '#e0a100', live: '#f0384b',
  watch: '#7c6cff', claim: '#1fa97c', streak: '#f08a24', raid: '#2f8fe8', bets: '#e0509a', other: '#8b8f98',
};
/** Lightness of the source colors [light, dark]: neighbours stay apart even for people with color blindness. */
const TONES = { watch: [42, 58], claim: [32, 76], streak: [49, 58], raid: [49, 76], bets: [32, 58], other: [49, 84] };
const kebab = (s) => s.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`);
const HEX = /^#[0-9a-f]{6}$/i;
const seedOf = (color) => argbFromHex(HEX.test(color ?? '') ? color : DEFAULT_LOOK.color);
const schemeOf = (seed, variant, dark) => new (VARIANTS[variant] ?? SchemeExpressive)(Hct.fromInt(seed), dark, 0, '2025', 'phone');

const systemDark = matchMedia('(prefers-color-scheme: dark)');
export const isDark = () => { const theme = pref('theme'); return theme ? theme === 'dark' : systemDark.matches; };

/** All color roles as { '--md-primary': '#…' }. */
export function scheme({ color, variant } = DEFAULT_LOOK, dark = isDark()) {
  const seed = seedOf(color), s = schemeOf(seed, variant, dark), out = {};
  for (const role of ROLES) out[`--md-${kebab(role)}`] = hexFromArgb(dynamic[role]().getArgb(s));
  if (dark) { // The spec makes this surface almost black. A little lighter, buttons and selections do not look switched off.
    out['--md-secondary-container'] = hexFromArgb(s.secondaryPalette.tone(28)); out['--md-on-secondary-container'] = hexFromArgb(s.secondaryPalette.tone(92));
  }
  for (const [name, hex] of Object.entries(FIXED)) {
    const hct = Hct.fromInt(Blend.harmonize(argbFromHex(hex), seed)), tone = (t, c = hct.chroma) => hexFromArgb(Hct.from(hct.hue, c, t).toInt());
    out[`--${name}`] = tone((TONES[name] ?? [44, 76])[dark ? 1 : 0]);
    out[`--${name}-container`] = tone(dark ? 28 : 90, Math.min(hct.chroma, 40));
    out[`--on-${name}-container`] = tone(dark ? 90 : 22);
  }
  return out;
}
/** Colors of the built-in logo. They follow the seed color but stay the same in light and dark, so the little miner is always recognizable. */
export function logoColors({ color, variant } = DEFAULT_LOOK) {
  const seed = seedOf(color), { hue, chroma } = Hct.fromInt(seed), light = schemeOf(seed, variant, false), role = (name) => hexFromArgb(dynamic[name]().getArgb(light));
  return { face: hexFromArgb(Hct.from(hue, Math.min(chroma, 70), 56).toInt()), ink: hexFromArgb(Hct.from(hue, 50, 20).toInt()), helmet: role('tertiaryContainer'), brim: role('onTertiaryContainer') };
}

let last = DEFAULT_LOOK, painted = () => {};
/** Calls fn(look) after every change of the colors, also while someone tries out colors in the settings. */
export const onColors = (fn) => { painted = fn; };
/** Puts the color scheme on the page. Without an argument: work out the last one again (light/dark has changed). */
export function applyColors(look = last) {
  last = { color: look?.color ?? DEFAULT_LOOK.color, variant: look?.variant ?? DEFAULT_LOOK.variant };
  const root = document.documentElement, dark = isDark(), values = scheme(last, dark);
  for (const [k, v] of Object.entries(values)) root.style.setProperty(k, v);
  for (const [k, v] of Object.entries(logoColors(last))) root.style.setProperty(`--logo-${k}`, v);
  root.dataset.theme = dark ? 'dark' : 'light'; root.style.colorScheme = dark ? 'dark' : 'light';
  let meta = document.querySelector('meta[name=theme-color]');
  if (!meta) { meta = document.createElement('meta'); meta.name = 'theme-color'; document.head.append(meta); }
  meta.content = values['--md-surface'];
  pref('look', JSON.stringify(last)); painted(last);
}
systemDark.addEventListener('change', () => applyColors());
/** The colors of the last visit, so that the page does not change color while loading. */
export function applyStoredColors() { try { applyColors(JSON.parse(pref('look') || 'null') ?? DEFAULT_LOOK); } catch { applyColors(DEFAULT_LOOK); } }

/** The main colors of an image (data: URL or a path of our own), best first, four at most. */
export async function colorsFromImage(src) {
  const img = await new Promise((ok, fail) => { const i = new Image(); i.onload = () => ok(i); i.onerror = fail; i.src = src; });
  const canvas = document.createElement('canvas'); canvas.width = canvas.height = 96;
  const g = canvas.getContext('2d', { willReadFrequently: true }); g.drawImage(img, 0, 0, 96, 96);
  const d = g.getImageData(0, 0, 96, 96).data, pixels = [];
  for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 200) pixels.push(argbFromRgb(d[i], d[i + 1], d[i + 2]));
  return pixels.length ? Score.score(QuantizerCelebi.quantize(pixels, 128)).slice(0, 4).map(hexFromArgb) : [];
}
