// Sign-in page. Appears on the first visit and whenever the server asks for signing in.
import { h, api } from '../dom.js';
import { t } from '../i18n.js';
import { S } from '../store.js';
import { icon, iconButton, toast } from '../ui.js';
import { iconShape } from '../shapes.js';
import { logo } from '../logo.js';

const COMMAND = 'docker compose exec webui cat /app/config/initial_password.txt';
export function login(app, start) {
  if (app.querySelector('.login')) return; // several requests can be turned away at the same time
  for (const box of document.querySelectorAll('dialog[open]')) box.close();
  const name = S.saved?.appearance.name ?? S.name, image = S.saved?.appearance.logo ?? S.logo, error = h('p', { class: 'error-text', id: 'login-error', role: 'alert' });
  const input = h('input', { id: 'password', name: 'password', type: 'password', autocomplete: 'current-password', required: true, 'aria-describedby': 'login-error', oninput: () => { if (!lock) show(''); } });
  const eye = iconButton('visibility', t('login.show'), { onclick: () => {
    const reveal = input.type === 'password'; input.type = reveal ? 'text' : 'password'; eye.replaceChildren(icon(reveal ? 'visibility_off' : 'visibility')); eye.title = t(reveal ? 'login.hide' : 'login.show'); eye.setAttribute('aria-label', eye.title); input.focus();
  } });
  const label = h('span', {}, t('login.submit')), submit = h('button', { class: 'btn btn-filled btn-m' }, label);
  const show = (text) => { error.textContent = text; input.setAttribute('aria-invalid', String(Boolean(text))); };
  let lock;
  /** After too many attempts the server says how long to wait; the time runs down here. */
  const wait = (seconds) => {
    const until = Date.now() + seconds * 1000; submit.disabled = true;
    const tick = () => {
      const left = Math.ceil((until - Date.now()) / 1000);
      if (left > 0 && page.isConnected) return show(left >= 120 ? t('login.wait.minutes', { count: Math.ceil(left / 60) }) : t('login.wait.seconds', { count: left }));
      clearInterval(lock); lock = null; submit.disabled = false; show(''); input.focus();
    };
    lock = setInterval(tick, 1000); tick();
  };
  const form = h('form', { onsubmit: async (e) => {
    e.preventDefault(); if (submit.disabled) return;
    show(''); submit.disabled = true; label.textContent = t('login.busy'); page.classList.add('busy');
    try { await api('login', 'POST', { password: input.value }); await start(); return; } catch (err) {
      submit.disabled = false; label.textContent = t('login.submit'); page.classList.remove('busy');
      if (!page.isConnected) return toast(err.message);
      const seconds = err.status === 429 && Number(/\d+/.exec(err.message)?.[0]);
      if (seconds) return wait(seconds);
      show(err.status ? err.message : t('common.error.unreachable')); input.focus(); input.select();
    }
  } },
  h('label', { htmlFor: 'password' }, t('login.password')), h('span', { class: 'field wide' }, input, eye), error, submit,
  h('details', { class: 'guide' }, h('summary', {}, icon('help'), h('span', {}, t('login.first.title')), icon('expand_more', { class: 'arrow' })),
    h('div', {}, h('p', {}, t('login.first.text')),
      h('div', { class: 'login-command' }, h('code', {}, COMMAND), iconButton('content_copy', t('login.first.copy'), { onclick: async () => { try { await navigator.clipboard.writeText(COMMAND); toast(t('login.first.copied')); } catch { toast(t('login.first.copyFailed')); } } })),
      h('p', {}, t('login.first.change')))));
  const page = h('main', { class: 'login' }, h('div', { class: 'login-picture' }, iconShape('clover4', null, 'login-back'), image ? iconShape('cookie9', logo({ image }), 'login-front') : logo({ mood: 'awake' })), h('div', { class: 'login-body' }, h('h1', {}, name), form));
  app.className = ''; app.replaceChildren(page); document.title = name; input.focus();
}
