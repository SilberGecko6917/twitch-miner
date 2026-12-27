// Anmeldeseite. Erscheint beim ersten Aufruf und immer, wenn der Server eine Anmeldung verlangt.
import { h, api } from '../dom.js';
import { S } from '../zustand.js';
import { icon, iconknopf, meldung } from '../ui.js';
import { formflaeche } from '../formen.js';

const BEFEHL = 'docker compose exec webui cat /app/config/initial_password.txt';
export function anmelden(app, start) {
  if (app.querySelector('.anmelden')) return; // mehrere Abfragen können gleichzeitig abgewiesen werden
  for (const box of document.querySelectorAll('dialog[open]')) box.close();
  const name = S.saved?.appearance.name ?? S.name, fehler = h('p', { class: 'fehlertext', id: 'pw-fehler', role: 'alert' });
  const feld = h('input', { id: 'pw', name: 'password', type: 'password', autocomplete: 'current-password', required: true, 'aria-describedby': 'pw-fehler', oninput: () => { if (!sperre) zeige(''); } });
  const auge = iconknopf('visibility', 'Passwort anzeigen', { onclick: () => {
    const offen = feld.type === 'password'; feld.type = offen ? 'text' : 'password'; auge.replaceChildren(icon(offen ? 'visibility_off' : 'visibility')); auge.title = offen ? 'Passwort verbergen' : 'Passwort anzeigen'; auge.setAttribute('aria-label', auge.title); feld.focus();
  } });
  const text = h('span', {}, 'Anmelden'), los = h('button', { class: 'knopf k-voll g-m' }, text);
  const zeige = (t) => { fehler.textContent = t; feld.setAttribute('aria-invalid', String(Boolean(t))); };
  let sperre;
  /** Nach zu vielen Versuchen nennt der Server die Wartezeit; sie läuft hier sichtbar ab. */
  const warten = (sekunden) => {
    const bis = Date.now() + sekunden * 1000; los.disabled = true;
    const tick = () => {
      const rest = Math.ceil((bis - Date.now()) / 1000);
      if (rest > 0 && seite.isConnected) return zeige(`Zu viele Versuche. Bitte noch ${rest >= 120 ? `${Math.ceil(rest / 60)} Minuten` : rest === 1 ? '1 Sekunde' : `${rest} Sekunden`} warten.`);
      clearInterval(sperre); sperre = null; los.disabled = false; zeige(''); feld.focus();
    };
    sperre = setInterval(tick, 1000); tick();
  };
  const formular = h('form', { onsubmit: async (e) => {
    e.preventDefault(); if (los.disabled) return;
    zeige(''); los.disabled = true; text.textContent = 'Wird angemeldet'; seite.classList.add('laeuft');
    try { await api('login', 'POST', { password: feld.value }); await start(); return; } catch (err) {
      los.disabled = false; text.textContent = 'Anmelden'; seite.classList.remove('laeuft');
      if (!seite.isConnected) return meldung(err.message);
      const wartezeit = err.status === 429 && Number(/(\d+) Sekunden/.exec(err.message)?.[1]);
      if (wartezeit) return warten(wartezeit);
      zeige(err.status ? err.message : 'Das Panel ist gerade nicht erreichbar.'); feld.focus(); feld.select();
    }
  } },
  h('label', { htmlFor: 'pw' }, 'Passwort'), h('span', { class: 'feld breit' }, feld, auge), fehler, los,
  h('details', { class: 'anleitung' }, h('summary', {}, icon('help'), h('span', {}, 'Zum ersten Mal hier?'), icon('expand_more', { klasse: 'pfeil' })),
    h('div', {}, h('p', {}, 'Beim ersten Start legt das Panel selbst ein Passwort fest. Dieser Befehl zeigt es an, ausgeführt auf dem Server im Ordner des Miners:'),
      h('div', { class: 'befehl' }, h('code', {}, BEFEHL), iconknopf('content_copy', 'Befehl kopieren', { onclick: async () => { try { await navigator.clipboard.writeText(BEFEHL); meldung('Befehl kopiert.'); } catch { meldung('Kopieren ging nicht. Bitte abtippen.'); } } })),
      h('p', {}, 'Ändere es danach unter System, Konto.'))));
  const seite = h('main', { class: 'anmelden' }, h('div', { class: 'anmelden-bild' }, formflaeche('klee4', null, 'hinten'), formflaeche('keks9', h('img', { src: '/logo', alt: '' }), 'vorn')), h('div', { class: 'anmelden-inhalt' }, h('h1', {}, name), formular));
  app.className = ''; app.replaceChildren(seite); document.title = name; feld.focus();
}
