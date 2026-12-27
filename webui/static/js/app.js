// Rahmen des Panels: Navigation, Kopfleiste mit Status, Hinweise, Speichern-Leiste und Seitenwechsel.
import { h, api, beiAbmeldung, nf, wenn } from './dom.js';
import { S, auf, rufe, laden, aktualisieren, changes, speichern, verwerfen, fertigGeladen } from './zustand.js';
import { T } from './texte.js';
import { icon, knopf, iconknopf, frage, menue, blatt, meldung, liste, zeile } from './ui.js';
import { laden as ladeform, welle } from './formen.js';
import { faerben, vorfaerben } from './farbe.js';
import uebersicht from './pages/uebersicht.js';
import kanaele from './pages/kanaele.js';
import drops from './pages/drops.js';
import sammeln from './pages/sammeln.js';
import wetten from './pages/wetten.js';
import meldungen from './pages/meldungen.js';
import protokoll from './pages/protokoll.js';
import system from './pages/system.js';
import { anmelden } from './pages/anmelden.js';

/** Eine Seite: { titel, icon, intro, bauen({ teil, rest }) → Elemente, stand() (optional, alle 5 Sekunden) } */
const SEITEN = { uebersicht, kanaele, drops, wetten, sammeln, meldungen, protokoll, system };
const UNTEN = ['uebersicht', 'kanaele', 'drops', 'wetten']; // auf dem Handy, der Rest steckt hinter „Mehr“
const $app = document.getElementById('app');
const logo = () => (S.saved?.appearance.logo || '/static/icon.svg');

// --- Miner steuern ----------------------------------------------------------
export async function steuern(aktion, text) {
  try { await api(`miner/${aktion}`, 'POST', {}); meldung(text); setTimeout(aktualisieren, 1500); } catch (e) { meldung(e.message); }
}
async function neustart() {
  const n = S.state.total ?? 0;
  if (await frage('Miner neu starten?', `Er lädt danach alle Kanäle neu${n > 20 ? `, bei ${nf.format(n)} Kanälen dauert das etwa ${Math.max(1, Math.round((n * 2) / 60))} Minuten` : ''}. In der Zeit sammelt er nichts. Punkte und Laufzeit bleiben erhalten.`, 'Neu starten', { icon: 'restart_alt' })) steuern('restart', 'Der Miner startet neu.');
}
const anmeldenBeiTwitch = () => steuern('relogin', 'Gleich erscheint hier ein neuer Code.');
async function stopp() {
  if (await frage('Miner stoppen?', 'Er sammelt nichts mehr, bis du ihn wieder startest.', 'Stoppen', { gefahr: true, icon: 'stop' })) steuern('stop', 'Der Miner wird gestoppt.');
}

// --- Rahmen -----------------------------------------------------------------
let inhalt, titel, intro, status, banner, sparleiste, nav;
function rahmen() {
  const ziel = (k) => h('a', { href: `#${k}`, class: 'ziel', dataset: { seite: k } }, h('span', { class: 'ziel-icon' }, icon(SEITEN[k].icon), icon(SEITEN[k].icon, { voll: true })), h('span', { class: 'ziel-text' }, SEITEN[k].titel));
  const mehr = h('button', { type: 'button', class: 'ziel mehr', 'aria-haspopup': 'dialog', onclick: () => blatt('Mehr', (zu) => liste(Object.keys(SEITEN).filter((k) => !UNTEN.includes(k)).map((k) => zeile(SEITEN[k].titel, SEITEN[k].intro, { href: `#${k}`, onclick: zu, vorn: icon(SEITEN[k].icon), hinten: icon('chevron_right'), klasse: k === S.seite ? 'gewaehlt' : '' }))), { klasse: 'niedrig' }) },
    h('span', { class: 'ziel-icon' }, icon('more_horiz'), icon('more_horiz')), h('span', { class: 'ziel-text' }, 'Mehr'));
  nav = h('nav', { class: 'navigation', 'aria-label': 'Bereiche' },
    h('a', { class: 'marke', href: '#uebersicht' }, h('img', { src: logo(), alt: '' }), h('span', {}, S.saved.appearance.name)), Object.keys(SEITEN).map(ziel), mehr);
  titel = h('h1', { tabIndex: -1 }); intro = h('p'); status = h('div', { class: 'status' }); banner = h('div', { id: 'banner' }); inhalt = h('div', { id: 'seite' });
  const zahl = h('span', { role: 'status' }), sichern = knopf('Speichern', { icon: 'check', art: 'voll', onclick: async () => { sichern.lastChild.textContent = 'Speichert …'; sichern.setAttribute('aria-busy', 'true'); await speichern(); sichern.lastChild.textContent = 'Speichern'; sichern.removeAttribute('aria-busy'); leiste(); } });
  sparleiste = h('div', { class: 'sparleiste', hidden: true, role: 'region', 'aria-label': 'Ungespeicherte Änderungen' }, zahl, knopf('Verwerfen', { art: 'text', onclick: verwerfen }), sichern);
  sparleiste.zahl = zahl;
  document.title = S.saved.appearance.name; document.querySelector('link[rel=icon]').href = logo();
  $app.className = 'rahmen';
  $app.replaceChildren(nav, h('main', {}, h('header', { class: 'kopfleiste' }, h('div', { class: 'kopftext' }, titel, intro), status), banner, inhalt), sparleiste);
}
function leiste() {
  const n = changes().length, fehler = Object.keys(S.errors).length;
  if (n) sparleiste.zahl.textContent = fehler ? `${fehler} Eingabe${fehler > 1 ? 'n' : ''} prüfen` : `${n} Änderung${n > 1 ? 'en' : ''}`;
  sparleiste.hidden = !n; $app.classList.toggle('mit-leiste', n > 0);
}
function zeigeStatus() {
  const st = S.state, neu = !S.saved.username && st.status === 'error', [text, ton] = neu ? ['Einrichten', 'warn'] : st.login_problem && st.status === 'running' ? ['Anmeldung nötig', 'bad'] : T.status[st.status] ?? T.status.offline, pause = st.status === 'paused';
  wenn(status, [text, pause], () => {
    if (pause) return knopf('Starten', { icon: 'play_arrow', art: 'voll', onclick: () => steuern('start', 'Der Miner startet.') });
    const pfeil = iconknopf('expand_more', 'Miner steuern', { art: 'tonal', klasse: 'spalt-rechts', 'aria-haspopup': 'menu', onclick: () => menue(pfeil, [{ text: 'Neu starten', icon: 'restart_alt', onclick: neustart }, { text: 'Stoppen', icon: 'stop', gefahr: true, onclick: stopp }]) });
    return h('div', { class: 'spaltknopf' }, h('span', { class: `lage l-${ton || 'leise'}`, role: 'status' }, h('i'), h('span', {}, text)), pfeil);
  });
  const kasten = (ton2, i, kopf, rest, aktion) => h('section', { class: `ansage a-${ton2}` }, i, h('div', {}, h('b', {}, kopf), rest && h('div', {}, rest)), aktion);
  const n = fertigGeladen(), gefunden = (st.streamers ?? []).length, abgelaufen = st.status === 'login' && Boolean(st.login_expires) && st.now > st.login_expires, problem = st.login_problem === true && st.status !== 'login';
  wenn(banner, [S.saved.username, st.status, st.progress, st.status === 'loading' && [n, gefunden], st.pending, st.waiting, st.login_code, st.error, abgelaufen, problem], () => [
    abgelaufen && kasten('primaer', icon('key', { voll: true }), 'Der Code ist abgelaufen', 'Twitch-Codes gelten nur eine halbe Stunde. Hol dir einen neuen und gib ihn gleich ein.', knopf('Neuen Code holen', { art: 'voll', icon: 'restart_alt', onclick: anmeldenBeiTwitch })),
    problem && kasten('fehler', icon('key', { voll: true }), 'Twitch nimmt die Anmeldung nicht mehr an', 'Das passiert zum Beispiel, wenn du dein Twitch-Passwort änderst. Bis du dich neu anmeldest, sammelt der Miner nichts.', knopf('Neu anmelden', { art: 'voll', onclick: anmeldenBeiTwitch })),
    st.status === 'login' && !abgelaufen && kasten('primaer', icon('key', { voll: true }), 'Bei Twitch anmelden', ['Öffne ', h('a', { href: 'https://www.twitch.tv/activate', target: '_blank', rel: 'noreferrer' }, 'twitch.tv/activate'), ' und gib diesen Code ein:', h('output', { class: 'code' }, st.login_code)],
      iconknopf('content_copy', 'Code kopieren', { art: 'voll', onclick: async () => { try { await navigator.clipboard.writeText(st.login_code); meldung('Code kopiert.'); } catch { meldung('Kopieren ging nicht. Bitte abtippen.'); } } })),
    st.status === 'loading' && kasten('leise', ladeform('Kanäle werden geladen', 's'), `Kanäle werden geladen: ${st.progress} %`, [n ? `${nf.format(n)} von ${nf.format(st.total)} fertig. ` : `Schritt 1 von 2: ${nf.format(gefunden)} von ${nf.format(st.total)} gefunden. `, 'Danach geht das Sammeln los.', welle(st.progress / 100, { text: 'Kanäle werden geladen' })]),
    !S.saved.username && kasten('primaer', icon('person', { voll: true }), 'Fast fertig', 'Trage deinen Twitch-Benutzernamen ein und speichere. Danach erscheint hier ein Code für die Anmeldung bei Twitch.', knopf('Zum Benutzernamen', { art: 'voll', href: '#system/konto' })),
    S.saved.username && st.status === 'error' && kasten('fehler', icon('error', { voll: true }), 'Der Miner kann nicht starten', st.error),
    st.status === 'offline' && kasten('fehler', icon('cloud_off', { voll: true }), 'Der Miner antwortet nicht', 'Prüfe auf dem Server mit „docker compose ps“, ob er läuft.'),
    st.waiting && kasten('leise', icon('hourglass_top', { voll: true }), 'Neue Einstellungen warten', 'Sie gelten, sobald alle Kanäle geladen sind.'),
    st.pending?.length > 0 && !pause && kasten('leise', icon('restart_alt'), `Erst nach einem Neustart aktiv: ${st.pending.join(', ')}`, 'Alles andere gilt schon.', knopf('Neu starten', { onclick: neustart })),
  ]);
}

// --- Seitenwechsel ------------------------------------------------------------
let gezeigt = '';
/** Baut die Seite neu und rollt nach y. */
function seiteBauen(y = 0) {
  const seite = SEITEN[S.seite];
  titel.textContent = seite.titel; intro.textContent = seite.intro ?? ''; intro.hidden = !seite.intro;
  inhalt.className = `seite s-${S.seite}`; inhalt.replaceChildren(...[seite.bauen({ teil: S.teil, rest: S.rest })].flat(9).filter(Boolean));
  for (const a of nav.querySelectorAll('.ziel')) { const an = a.dataset.seite === S.seite || (a.classList.contains('mehr') && !UNTEN.includes(S.seite)); if (an) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); }
  zeigeStatus(); leiste(); seite.stand?.(); rufe('seite');
  scrollTo(0, y);
}
// Nach dem Speichern oder Verwerfen entsteht die Seite neu. Fokus und Stelle sollen bleiben, deshalb merkt sich das Panel, woran es ein Bedienelement wiedererkennt.
const kennung = (el) => ({ tag: el.tagName, pfad: el.closest('[data-pfad]')?.dataset.pfad, name: el.getAttribute('aria-label') || el.textContent.trim().slice(0, 80) });
let zuletzt = null; // das letzte Bedienelement auf der Seite: Dorthin geht es nach „Speichern“ zurück, die Leiste ist dann weg
$app.addEventListener('focusin', (e) => { if (inhalt?.contains(e.target)) zuletzt = kennung(e.target); });
function fokussiere(k) {
  const alle = [...$app.querySelectorAll(k.tag)].filter((el) => el.closest('[data-pfad]')?.dataset.pfad === k.pfad), el = alle.find((x) => kennung(x).name === k.name) ?? (k.pfad ? alle[0] : null);
  const tippt = el?.matches('input:not([type=checkbox], [type=radio], [type=range]), textarea') && matchMedia('(pointer: coarse)').matches; // sonst ginge auf dem Handy die Tastatur auf
  (el && !tippt && !el.disabled ? el : titel).focus({ preventScroll: true });
}
function weg() {
  const [seite, teil = '', rest = ''] = location.hash.slice(1).split('/').map((t) => { try { return decodeURIComponent(t); } catch { return ''; } }); // „%“ allein ist keine gültige Adresse
  S.seite = SEITEN[seite] ? seite : 'uebersicht'; S.teil = teil; S.rest = rest;
  if (!S.meta) return;
  const gleich = gezeigt === S.seite, erstes = !gezeigt; gezeigt = S.seite; if (!gleich) zuletzt = null;
  if (gleich || erstes || !document.startViewTransition || matchMedia('(prefers-reduced-motion: reduce)').matches) seiteBauen(gleich ? scrollY : 0);
  else { const w = document.startViewTransition(() => seiteBauen()); w.ready.catch(() => {}); w.finished.catch(() => {}); } // abgebrochene Übergänge sind harmlos
  aktualisieren();
}
addEventListener('hashchange', weg);
auf('stand', () => { zeigeStatus(); SEITEN[S.seite].stand?.(); });
auf('entwurf', leiste);
auf('gespeichert', () => {
  const y = scrollY, an = document.activeElement, fokus = sparleiste.contains(an) ? zuletzt ?? kennung(titel) : $app.contains(an) ? kennung(an) : null; // vor rahmen(): Danach ist die Seite kurz leer
  faerben(S.draft.appearance); rahmen(); gezeigt = S.seite; seiteBauen(y);
  if (fokus) fokussiere(fokus);
});
addEventListener('beforeunload', (e) => { if (S.meta && changes().length) e.preventDefault(); });

async function start() {
  await laden(); faerben(S.saved.appearance); rahmen(); weg();
}
beiAbmeldung(() => { S.meta = null; gezeigt = ''; anmelden($app, start); });
vorfaerben();
$app.replaceChildren(h('div', { class: 'start' }, ladeform('Panel wird geladen', 'l')));
(async () => {
  try {
    const me = await api('me'); S.name = me.name; faerben(me); document.title = me.name;
    if (me.logged_in) await start(); else anmelden($app, start);
  } catch (e) { if (e.status !== 401) $app.replaceChildren(h('div', { class: 'start' }, h('p', {}, 'Das Panel ist gerade nicht erreichbar.'), knopf('Noch mal versuchen', { icon: 'restart_alt', onclick: () => location.reload() }))); }
})();
setInterval(aktualisieren, 5000);
document.addEventListener('visibilitychange', () => { if (!document.hidden) aktualisieren(); });
