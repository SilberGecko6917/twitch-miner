// Einstellungen als Listenzeilen. Felder ändern S.draft und halten sich danach selbst aktuell, ohne dass die Seite neu gebaut wird.
import { h, get, put, nf } from './dom.js';
import { S, auf, geaendert } from './zustand.js';
import { schalter, auswahl, regler, gruppe, icon } from './ui.js';

let nr = 0;
/** Felder, die sich bei jeder Änderung abgleichen. Verschwundene fallen von selbst heraus. */
const felder = new Set();
const abgleichen = () => { for (const el of felder) { if (el.isConnected) { el.sah = true; el.abgleich(); } else if (el.sah) felder.delete(el); } };
auf('entwurf', abgleichen);
auf('seite', () => { for (const el of felder) if (!el.isConnected) felder.delete(el); }); // nach dem Seitenwechsel auch alle, die nie zu sehen waren

/**
 * Eine Einstellung als Zeile.
 * f: { key, label, hint, type: 'bool'|'select'|'number'|'text'(Standard), options, unit, min, max, step, secret, placeholder, list, wenn: () => bool }
 * erben: { value } bei Abweichungen einzelner Kanäle: leer heißt „wie der Standard“.
 * onchange(wert): zusätzliche Reaktion nach der Änderung.
 */
export function feld(base, f, { erben, onchange } = {}) {
  const path = base ? `${base}.${f.key}` : f.key, id = `f${++nr}`, wert = () => get(S.draft, path);
  const setze = (v) => { put(S.draft, path, v); delete S.errors[path]; onchange?.(v); geaendert(); };
  const aria = { id, 'aria-describedby': `${id}h` };
  let bedienung, art = 'hinten', nachziehen = () => {}, eingabe;
  const zahl = (e) => (e.target.value === '' ? (erben ? undefined : null) : Number(e.target.value));

  if (erben && f.type === 'bool') {
    const g = gruppe(f.label, [['', `Standard (${erben.value ? 'an' : 'aus'})`], ['true', 'An'], ['false', 'Aus']], wert() ?? '', (v) => setze(v === '' ? undefined : v === 'true'));
    bedienung = g; nachziehen = () => g.setze(wert() ?? ''); art = 'umbruch';
  } else if (f.type === 'bool') {
    bedienung = schalter(wert(), setze, aria); eingabe = bedienung.firstChild; nachziehen = () => { eingabe.checked = Boolean(wert()); };
  } else if (f.type === 'select') {
    const name = erben && f.options.find((o) => o[0] === erben.value)?.[1];
    bedienung = auswahl(erben ? [['', `Standard (${name})`], ...f.options] : f.options, wert() ?? '', (v) => setze(v === '' && erben ? undefined : v), aria);
    eingabe = bedienung.firstChild; nachziehen = () => { eingabe.value = wert() ?? ''; }; art = 'umbruch';
  } else if (f.type === 'number' && f.unit === '%' && !erben) {
    bedienung = regler(wert() ?? f.min, setze, { min: f.min, max: f.max, einheit: '%', ...aria }); eingabe = bedienung.firstChild; art = 'unten';
  } else {
    const geheim = f.secret, gespeichert = () => geheim && wert() === S.meta.secret;
    eingabe = h('input', { ...aria, type: f.type === 'number' ? 'number' : geheim ? 'password' : 'text', min: f.min, max: f.max, step: f.type === 'number' ? f.step ?? 1 : undefined, inputMode: f.type === 'number' ? 'decimal' : undefined,
      list: f.list, spellcheck: false, autocapitalize: 'off', autocomplete: geheim ? 'new-password' : 'off', value: gespeichert() ? '' : wert() ?? '',
      placeholder: gespeichert() ? 'Gespeichert, neu eingeben' : erben ? `Standard: ${typeof erben.value === 'number' ? nf.format(erben.value) : erben.value}` : f.placeholder ?? '',
      oninput: (e) => setze(f.type === 'number' ? zahl(e) : geheim ? e.target.value || (get(S.saved, path) === S.meta.secret ? S.meta.secret : '') : e.target.value) });
    nachziehen = () => { if (!geheim) eingabe.value = wert() ?? ''; };
    const einheit = f.unit ?? '';
    bedienung = h('span', { class: `feld ${f.type === 'number' ? 'zahl' : 'breit'}` }, eingabe, einheit && h('span', { class: 'einheit' }, einheit));
    art = f.type === 'number' ? 'umbruch' : 'unten';
  }
  const fehler = h('span', { class: 'fehlertext', hidden: true });
  const el = h(f.type === 'bool' && !erben ? 'label' : 'div', { class: `zeile einstellung a-${art} ${f.type === 'bool' && !erben ? 'klickbar' : ''}`, dataset: { pfad: path } },
    f.icon && h('span', { class: 'vorn' }, icon(f.icon)),
    h('span', { class: 'mitte' }, h(f.type === 'bool' || !eingabe ? 'span' : 'label', { class: 'titel', htmlFor: eingabe && f.type !== 'bool' ? id : undefined }, f.label), h('span', { class: 'text', id: `${id}h` }, f.hint, fehler)),
    h('span', { class: art === 'unten' ? 'unten' : 'hinten' }, bedienung));
  el.abgleich = () => {
    el.hidden = f.wenn ? !f.wenn() : false;
    const problem = S.errors[path];
    fehler.hidden = !problem; fehler.textContent = problem ?? ''; eingabe?.setAttribute('aria-invalid', String(Boolean(problem)));
    if (document.activeElement !== eingabe || f.type === 'bool') nachziehen();
  };
  felder.add(el); el.abgleich();
  return el;
}
/** Beliebiges Element, das bei jeder Änderung am Entwurf fn(el) ausführt, z. B. für Beispielrechnungen. */
export function lebendig(el, fn) { el.abgleich = () => fn(el); felder.add(el); fn(el); return el; }
