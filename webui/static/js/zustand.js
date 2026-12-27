// Gemeinsamer Zustand: was der Server sagt, was gespeichert ist und was gerade bearbeitet wird.
import { api, clone, get, nf, put, same } from './dom.js';
import { meldung } from './ui.js';

export const S = {
  meta: null, protected: true, name: 'Twitch Miner',
  state: {},                                  // /api/state, alle 5 Sekunden neu
  saved: null, draft: null, rev: null,        // Einstellungen: gespeichert / in Bearbeitung
  errors: {},                                 // Pfad → Fehlertext vom Server
  seite: 'uebersicht', teil: '',              // aus der Adresse: #seite/teil
};

// --- Ereignisse: 'stand' (neuer Zustand vom Server), 'entwurf' (Einstellung geändert), 'gespeichert', 'seite' (Seite neu gebaut) ---
const hoerer = {};
/** Meldet einen Zuhörer an; gibt eine Funktion zum Abmelden zurück. */
export function auf(name, fn) { (hoerer[name] ??= new Set()).add(fn); return () => hoerer[name].delete(fn); }
export const rufe = (name) => hoerer[name]?.forEach((fn) => { try { fn(); } catch (e) { console.error(e); } });

/** Setzt einen neuen gespeicherten Stand und spielt die eigenen Änderungen wieder ein. Gibt die Pfade zurück, die auch woanders geändert wurden. */
function einspielen({ settings, rev }) {
  const alt = S.saved, eigene = alt ? changes().map((p) => [p, get(S.draft, p)]) : [];
  Object.assign(S, { saved: settings, draft: clone(settings), rev });
  for (const [p, v] of eigene) put(S.draft, p, v);
  return eigene.filter(([p]) => !same(get(alt, p), get(settings, p))).map(([p]) => p);
}
/** Lädt alles. Nach einer erneuten Anmeldung sind ungespeicherte Änderungen noch da. */
export async function laden() {
  const [meta, settings, state, me] = await Promise.all([api('meta'), api('settings'), api('state'), api('me')]);
  einspielen(settings); Object.assign(S, { meta, state, errors: {}, protected: me.protected });
}
let speichert = false;
export async function aktualisieren() {
  if (!S.meta || document.hidden) return;
  try { S.state = await api('state'); } catch (e) { if (e.status === 401 || !S.meta) return; S.state = { ...S.state, status: 'offline' }; }
  rufe('stand'); await nachladen();
}
/** Wurde woanders gespeichert, kommt der neue Stand auch hier an. Nicht mitten in eigenen Änderungen, beim Tippen und Ziehen oder hinter einem offenen Fenster. */
async function nachladen() {
  const passt = () => S.meta && !speichert && !changes().length && !document.querySelector('dialog[open], .menue, .zieht, #app :is(textarea, select, input:not([type=checkbox], [type=radio], [type=range])):focus');
  if (!S.state.saved_rev || S.state.saved_rev === S.rev || !passt()) return;
  try { const neu = await api('settings'); if (neu.rev !== S.rev && passt()) { einspielen(neu); S.errors = {}; rufe('gespeichert'); } } catch { /* beim nächsten Stand wieder */ }
}

/** Nach jeder Änderung am Entwurf aufrufen: aktualisiert Felder und die Speichern-Leiste. */
export const geaendert = () => rufe('entwurf');
/** Pfade aller geänderten Werte; Listen zählen als eine Änderung. */
export function changes(a = S.saved, b = S.draft, path = '') {
  if (same(a, b)) return [];
  const plain = (v) => v && typeof v === 'object' && !Array.isArray(v);
  if (!plain(a) || !plain(b)) return [path];
  return [...new Set([...Object.keys(a), ...Object.keys(b)])].flatMap((k) => changes(a[k], b[k], path ? `${path}.${k}` : k));
}
/** Wo eine Einstellung zu finden ist: [Seite, Teil]. */
export function ort(path) {
  const [a, b, c] = path.split('.');
  if (['streamers', 'blacklist'].includes(a) || a.startsWith('followers')) return ['kanaele', { streamers: 'liste', blacklist: 'ignoriert' }[a] ?? 'gefolgt'];
  if (a === 'defaults' && b === 'bet') return ['wetten', c === 'filter' ? 'filter' : 'einsatz'];
  if (a === 'defaults' || a === 'claim_drops_startup' || a === 'priority') return ['sammeln', a === 'priority' ? 'vorrang' : 'was'];
  if (a === 'notifications') return ['meldungen', b];
  return ['system', { appearance: 'aussehen', username: 'konto', logger: 'protokoll' }[a] ?? 'mehr'];
}
export function verwerfen() { S.draft = clone(S.saved); S.errors = {}; rufe('gespeichert'); }
const LISTEN = { streamers: 'die Favoriten', blacklist: 'die ignorierten Kanäle', priority: 'der Vorrang' };
/** Woanders wurde inzwischen gespeichert: neuen Stand holen, eigene Änderungen behalten und Bescheid sagen. */
async function zusammenfuehren() {
  const beide = einspielen(await api('settings')).map((p) => LISTEN[p]).filter(Boolean);
  S.errors = {}; rufe('gespeichert');
  if (!changes().length) return meldung('Inzwischen wurde woanders etwas geändert. Hier steht jetzt der neue Stand.');
  meldung(`Inzwischen wurde woanders etwas geändert. Deine Änderungen sind noch da, bitte prüfen und noch mal speichern.${beide.length ? ` Auch dort geändert: ${new Intl.ListFormat('de').format(beide)}. Beim Speichern gilt deine Fassung.` : ''}`, null, 15000);
}
/** Speichert den Entwurf oder die angegebenen Einstellungen; dann bleibt am Entwurf stehen, was davon abweicht.
 *  Bei Eingabefehlern stehen sie danach in S.errors und die Seite mit dem ersten Fehler geht auf. */
export async function speichern(was = S.draft) {
  if (speichert) return false;
  // Solange die Antwort aussteht, nimmt die Seite nichts an: Es würde vom neuen Stand überschrieben.
  const app = document.getElementById('app'), fokus = document.activeElement;
  let res, fehler;
  speichert = true; app.inert = true;
  try { res = await api('settings', 'PUT', { settings: was, rev: S.rev }); } catch (e) { fehler = e; }
  speichert = false; app.inert = false;
  if (fokus?.isConnected) fokus.focus({ preventScroll: true });
  if (res) {
    if (was === S.draft) Object.assign(S, { saved: res.settings, draft: clone(res.settings), rev: res.rev }); else einspielen(res);
    S.errors = {}; rufe('gespeichert'); meldung('Gespeichert.'); setTimeout(aktualisieren, 2500);
    return true;
  }
  if (fehler.status === 409) { try { await zusammenfuehren(); } catch (e) { meldung(e.message); } return false; }
  meldung(fehler.message);
  if (fehler.data?.fields) {
    S.errors = fehler.data.fields;
    const [seite, teil] = ort(Object.keys(S.errors)[0]);
    if (seite !== S.seite) location.hash = `${seite}/${teil}`; else rufe('gespeichert');
    setTimeout(() => document.querySelector('[aria-invalid=true]')?.focus(), 400);
  }
  return false;
}

/** Beim Laden kommen Kanäle, dann Punkte und Status der Reihe nach. So viele sind schon fertig. */
export function fertigGeladen() {
  const list = S.state.streamers ?? [];
  return S.state.status === 'loading' ? list.findLastIndex((s) => s.points > 0 || s.online) + 1 : list.length;
}
let versatz = 0, gesehen;
/** Uhrzeit des Servers in Sekunden: Die Uhr des Geräts kann falsch gehen. */
export const jetzt = () => { if (S.state.now && S.state.now !== gesehen) { gesehen = S.state.now; versatz = gesehen - Date.now() / 1000; } return Date.now() / 1000 + versatz; };
/** So viele Minuten schaut der Miner auf diesem Platz schon, läuft zwischen zwei Ständen weiter. */
export const geschaut = (platz) => (platz.minutes ?? 0) + Math.max(0, jetzt() - S.state.now) / 60;
/** Wie weit ein Drop ist: { minuten, anteil, text, geschaetzt }. Nennt Twitch den Fortschritt nicht, zählen die Minuten in diesem Stream als Mindestwert.
 *  null, wenn auch das nichts mehr sagt: Sie liegen schon über dem Soll, und trotzdem ist er nicht fertig. */
export function dropStand({ required, minutes }, platz) {
  const geschaetzt = minutes == null, minuten = Math.floor(geschaetzt ? platz ? geschaut(platz) : Infinity : minutes);
  return geschaetzt && minuten >= required ? null : { minuten, geschaetzt, anteil: Math.min(1, minuten / required), text: `${geschaetzt ? 'mind. ' : ''}${nf.format(minuten)} von ${nf.format(required)} Min` };
}
/** Einen Kanal zu den Favoriten nehmen und dort seine Einstellungen öffnen. */
export function kanalAnpassen(name) {
  if (!S.draft.streamers.some((s) => s.username === name)) {
    S.draft.streamers.push({ username: name, enabled: true, overrides: {} });
    S.draft.blacklist = S.draft.blacklist.filter((n) => n !== name); geaendert();
  }
  location.hash = `kanaele/liste/${name}`;
}
export function kanalIgnorieren(name) {
  S.draft.streamers = S.draft.streamers.filter((s) => s.username !== name);
  if (!S.draft.blacklist.includes(name)) S.draft.blacklist.push(name);
  geaendert();
}
