// Frame of the panel: navigation, top bar with status, banners, save bar and changing pages.
import { h, api, onSignedOut, patch } from './dom.js';
import { rich, setLang, t } from './i18n.js';
import { S, on, emit, load, refresh, changes, save, discard, loadedCount, healthProblems } from './store.js';
import { status as statusOf } from './labels.js';
import { icon, button, iconButton, ask, menu, sheet, toast, list, row } from './ui.js';
import { loader, wave } from './shapes.js';
import { applyColors, applyStoredColors, onColors } from './color.js';
import { logo, showTabIcon, uploadedLogo } from './logo.js';
import { pref } from './prefs.js';
import { watchEvents } from './browser-alerts.js';
import { sayUpdated, searchUpdate, updateBanner } from './update.js';
import overview from './pages/overview.js';
import channels from './pages/channels.js';
import drops from './pages/drops.js';
import bets from './pages/bets.js';
import rules from './pages/rules.js';
import alerts from './pages/alerts.js';
import log from './pages/log.js';
import system from './pages/system.js';
import { login } from './pages/login.js';

/** A page: { icon, build({ part, rest }) → elements, update() (optional, every 5 seconds) }. Title and intro are common.nav.<page>. */
const PAGES = { overview, channels, drops, bets, rules, alerts, log, system };
const BOTTOM = ['overview', 'channels', 'drops', 'bets']; // on the phone, the rest is behind "More"
const titleOf = (page) => t(`common.nav.${page}.title`), introOf = (page) => t(`common.nav.${page}.intro`);
const $app = document.getElementById('app');
/** The uploaded logo or ''. S.logo is for the time before signing in. pref('logo') remembers for the start screen which one it was. */
const ownLogo = () => S.saved?.appearance.logo ?? S.logo ?? (pref('logo') === 'uploaded' ? '/logo' : '');

// --- Control the miner --------------------------------------------------------
export async function control(action, text) {
  try { await api(`miner/${action}`, 'POST', {}); toast(text); setTimeout(refresh, 1500); } catch (e) { toast(e.message); }
}
async function restart() {
  const n = S.state.total ?? 0, text = n > 20 ? t('common.miner.restartTextLong', { count: Math.max(1, Math.round((n * 2) / 60)), channels: n }) : t('common.miner.restartText');
  if (await ask(t('common.miner.restartTitle'), text, t('common.miner.restart'), { icon: 'restart_alt' })) control('restart', t('common.miner.restarting'));
}
const signInToTwitch = () => control('relogin', t('common.miner.codeComing'));
async function stop() {
  if (await ask(t('common.miner.stopTitle'), t('common.miner.stopText'), t('common.miner.stop'), { danger: true, icon: 'stop' })) control('stop', t('common.miner.stopping'));
}

// --- Frame --------------------------------------------------------------------
let content, title, intro, status, banners, saveBar, nav;
function buildFrame() {
  const item = (k) => h('a', { href: `#${k}`, class: 'nav-item', dataset: { page: k } }, h('span', { class: 'nav-icon' }, icon(PAGES[k].icon), icon(PAGES[k].icon, { filled: true })), h('span', { class: 'nav-text' }, titleOf(k)));
  const more = h('button', { type: 'button', class: 'nav-item more', 'aria-haspopup': 'dialog', onclick: () => sheet(t('common.nav.more'), (close) => list(Object.keys(PAGES).filter((k) => !BOTTOM.includes(k)).map((k) => row(titleOf(k), introOf(k), { href: `#${k}`, onclick: close, leading: icon(PAGES[k].icon), trailing: icon('chevron_right'), class: k === S.page ? 'selected' : '' }))), { class: 'short' }) },
    h('span', { class: 'nav-icon' }, icon('more_horiz'), icon('more_horiz')), h('span', { class: 'nav-text' }, t('common.nav.more')));
  nav = h('nav', { class: 'nav', 'aria-label': t('common.nav.label') },
    h('a', { class: 'brand', href: '#overview' }, logo({ image: ownLogo() }), h('span', {}, S.saved.appearance.name)), Object.keys(PAGES).map(item), more);
  title = h('h1', { tabIndex: -1 }); intro = h('p'); status = h('div', { class: 'status' }); banners = h('div', { id: 'banners' }); content = h('div', { id: 'page' });
  const label = (busy) => t(busy ? 'common.saveBar.saving' : 'common.saveBar.save'), count = h('span', { role: 'status' });
  const saveButton = button(label(), { icon: 'check', kind: 'filled', onclick: async () => { saveButton.lastChild.textContent = label(true); saveButton.setAttribute('aria-busy', 'true'); await save(); saveButton.lastChild.textContent = label(); saveButton.removeAttribute('aria-busy'); showSaveBar(); } });
  saveBar = h('div', { class: 'save-bar', hidden: true, role: 'region', 'aria-label': t('common.saveBar.label') }, count, button(t('common.saveBar.discard'), { kind: 'text', onclick: discard }), saveButton);
  saveBar.count = count;
  document.title = S.saved.appearance.name; pref('logo', ownLogo() ? 'uploaded' : 'miner');
  $app.className = 'shell';
  $app.replaceChildren(nav, h('main', {}, h('header', { class: 'top-bar' }, h('div', { class: 'top-bar-text' }, title, intro), status), banners, content), saveBar);
}
function showSaveBar() {
  const n = changes().length, errors = Object.keys(S.errors).length;
  if (n) saveBar.count.textContent = errors ? t('common.saveBar.errors', { count: errors }) : t('common.saveBar.changes', { count: n });
  saveBar.hidden = !n; $app.classList.toggle('has-save-bar', n > 0);
}
function showStatus() {
  const st = S.state, isNew = !S.saved.username && st.status === 'error', [text, tone] = isNew ? [t('common.status.setUp'), 'warning'] : st.login_problem && st.status === 'running' ? [t('common.status.signInNeeded'), 'error'] : statusOf(st.status), paused = st.status === 'paused';
  patch(status, [text, paused], () => {
    if (paused) return button(t('common.miner.start'), { icon: 'play_arrow', kind: 'filled', onclick: () => control('start', t('common.miner.starting')) });
    const arrow = iconButton('expand_more', t('common.miner.menu'), { kind: 'tonal', class: 'split-end', 'aria-haspopup': 'menu', onclick: () => menu(arrow, [{ text: t('system.update.search.action'), icon: 'sync', onclick: searchUpdate }, null, { text: t('common.miner.restart'), icon: 'restart_alt', onclick: restart }, { text: t('common.miner.stop'), icon: 'stop', danger: true, onclick: stop }]) });
    return h('div', { class: 'split-btn' }, h('span', { class: `status-pill status-${tone}`, role: 'status' }, h('i'), h('span', {}, text)), arrow);
  });
  const banner = (tone2, image, head, text2, action) => h('section', { class: `banner banner-${tone2}` }, image, h('div', {}, h('b', {}, head), text2 && h('div', {}, text2)), action);
  const T = (key, params) => t(`common.banner.${key}`, params), sign = (name) => icon(name, { filled: true });
  const done = loadedCount(), found = (st.streamers ?? []).length, expired = st.status === 'login' && Boolean(st.login_expires) && st.now > st.login_expires, rejected = st.login_problem === true && st.status !== 'login';
  const open = S.page === 'system' && ['', 'health'].includes(S.part), sick = open || st.status === 'offline' ? [] : healthProblems().filter((c) => c.key !== 'login'); // offline and login have a banner of their own
  const [updateKey, update] = updateBanner(), updating = ['waiting', 'running'].includes(st.update?.progress); // the panel itself is away for a moment then
  patch(banners, [S.saved.username, st.status, st.progress, st.status === 'loading' && [done, found], st.pending, st.waiting, st.login_code, st.error, expired, rejected, sick, updateKey, updating], () => [
    expired && banner('primary', sign('key'), T('codeExpired.title'), T('codeExpired.text'), button(T('codeExpired.action'), { kind: 'filled', icon: 'restart_alt', onclick: signInToTwitch })),
    rejected && banner('error', sign('key'), T('rejected.title'), T('rejected.text'), button(T('rejected.action'), { kind: 'filled', onclick: signInToTwitch })),
    st.status === 'login' && !expired && banner('primary', sign('key'), T('signIn.title'), [rich('common.banner.signIn.text', { link: h('a', { href: 'https://www.twitch.tv/activate', target: '_blank', rel: 'noreferrer' }, 'twitch.tv/activate') }), h('output', { class: 'code' }, st.login_code)],
      iconButton('content_copy', T('signIn.copy'), { kind: 'filled', onclick: async () => { try { await navigator.clipboard.writeText(st.login_code); toast(T('signIn.copied')); } catch { toast(T('signIn.copyFailed')); } } })),
    st.status === 'loading' && banner('quiet', loader(T('loading.name'), 's'), T('loading.title', { percent: st.progress }), [`${done ? T('loading.done', { done, total: st.total }) : T('loading.step', { found, total: st.total })} ${T('loading.next')}`, wave(st.progress / 100, { text: T('loading.name') })]),
    !S.saved.username && banner('primary', sign('person'), T('setUp.title'), T('setUp.text'), button(T('setUp.action'), { kind: 'filled', href: '#system/account' })),
    S.saved.username && st.status === 'error' && banner('error', sign('error'), T('cannotStart'), st.error),
    st.status === 'offline' && !updating && banner('error', sign('cloud_off'), T('offline.title'), T('offline.text')),
    sick.length > 0 && banner(sick.some((c) => c.state === 'error') ? 'error' : 'quiet', sign('warning'), T('health.title', { count: sick.length }), sick.map((c) => `${t(`system.health.check.${c.key}`)}: ${c.text}`).join(' '), button(T('health.action'), { href: '#system/health' })),
    st.waiting && banner('quiet', sign('hourglass_top'), T('waiting.title'), T('waiting.text')),
    st.pending?.length > 0 && !paused && banner('quiet', icon('restart_alt'), T('pending.title', { list: st.pending.join(', ') }), T('pending.text'), button(t('common.miner.restart'), { onclick: restart })),
    update(banner),
  ]);
}

// --- Changing pages -------------------------------------------------------------
let shown = '';
/** Builds the page and scrolls to y. */
function buildPage(y = 0) {
  const page = PAGES[S.page];
  title.textContent = titleOf(S.page); intro.textContent = introOf(S.page); intro.hidden = !intro.textContent;
  content.className = `page page-${S.page}`; content.replaceChildren(...[page.build({ part: S.part, rest: S.rest })].flat(9).filter(Boolean));
  for (const a of nav.querySelectorAll('.nav-item')) { const here = a.dataset.page === S.page || (a.classList.contains('more') && !BOTTOM.includes(S.page)); if (here) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); }
  showStatus(); showSaveBar(); page.update?.(); emit('page');
  scrollTo(0, y);
}
// The page is built again after saving or discarding. Focus and position should stay, so the panel remembers how to recognize a control.
const signature = (el) => ({ tag: el.tagName, path: el.closest('[data-path]')?.dataset.path, name: el.getAttribute('aria-label') || el.textContent.trim().slice(0, 80) });
let lastUsed = null; // the last control on the page: focus returns there after "Save", because the bar is gone then
$app.addEventListener('focusin', (e) => { if (content?.contains(e.target)) lastUsed = signature(e.target); });
function focusOn(wanted) {
  const all = [...$app.querySelectorAll(wanted.tag)].filter((el) => el.closest('[data-path]')?.dataset.path === wanted.path), el = all.find((x) => signature(x).name === wanted.name) ?? (wanted.path ? all[0] : null);
  const typing = el?.matches('input:not([type=checkbox], [type=radio], [type=range]), textarea') && matchMedia('(pointer: coarse)').matches; // otherwise the keyboard would open on phones
  (el && !typing && !el.disabled ? el : title).focus({ preventScroll: true });
}
/** Addresses of earlier versions, so that bookmarks keep working */
const OLD_PAGES = { uebersicht: 'overview', kanaele: 'channels', wetten: 'bets', sammeln: 'rules', meldungen: 'alerts', protokoll: 'log' };
const OLD_PARTS = {
  overview: { tage: 'daily', verlauf: 'history', liste: 'channels' }, channels: { liste: 'favorites', gefolgt: 'followed', ignoriert: 'ignored' },
  bets: { bilanz: 'results', einsatz: 'strategy', hoehe: 'stake', zeitpunkt: 'timing' }, rules: { vorrang: 'priority', was: 'collect' },
  system: { aussehen: 'appearance', konto: 'account', sicherung: 'backup', protokoll: 'logs', mehr: 'more' },
};
function route() {
  let [page, part = '', rest = ''] = location.hash.slice(1).split('/').map((s) => { try { return decodeURIComponent(s); } catch { return ''; } }); // a lone "%" is not a valid address
  const was = `${page}/${part}`; page = OLD_PAGES[page] ?? page; part = OLD_PARTS[page]?.[part] ?? part;
  if (`${page}/${part}` !== was) history.replaceState(null, '', `#${[page, part, rest].filter(Boolean).map(encodeURIComponent).join('/')}`);
  S.page = PAGES[page] ? page : 'overview'; S.part = part; S.rest = rest;
  if (!S.meta) return;
  const same = shown === S.page, first = !shown; shown = S.page; if (!same) lastUsed = null;
  if (same || first || !document.startViewTransition || matchMedia('(prefers-reduced-motion: reduce)').matches) buildPage(same ? scrollY : 0);
  else { const move = document.startViewTransition(() => buildPage()); move.ready.catch(() => {}); move.finished.catch(() => {}); } // interrupted transitions are harmless
  refresh();
}
addEventListener('hashchange', route);
on('state', () => { showStatus(); PAGES[S.page].update?.(); });
on('draft', showSaveBar);
/** Builds everything again, after saving or discarding and as soon as another language is chosen. */
function rebuild() {
  const y = scrollY, active = document.activeElement, focus = saveBar.contains(active) ? lastUsed ?? signature(title) : $app.contains(active) ? signature(active) : null; // before buildFrame(): the page is empty for a moment then
  const { appearance } = S.draft; setLang(appearance.language); applyColors(appearance); buildFrame(); shown = S.page; buildPage(y);
  if (focus) focusOn(focus);
}
on('saved', rebuild); on('language', rebuild);
addEventListener('beforeunload', (e) => { if (S.meta && changes().length) e.preventDefault(); });

async function start() {
  await load(); setLang(S.saved.appearance.language); applyColors(S.saved.appearance); buildFrame(); route(); sayUpdated();
}
onSignedOut(() => { S.meta = null; shown = ''; login($app, start); });
onColors((look) => showTabIcon(ownLogo(), look)); applyStoredColors();
$app.replaceChildren(h('div', { class: 'splash' }, pref('logo') && logo({ image: ownLogo(), size: 128, mood: 'awake' }), loader(t('common.starting'), pref('logo') ? 'm' : 'l')));
(async () => {
  try {
    const me = await api('me'); S.name = me.name; if (!me.logged_in) S.logo = await uploadedLogo();
    setLang(me.language); applyColors(me); document.title = me.name;
    if (me.logged_in) await start(); else login($app, start);
  } catch (e) { if (e.status !== 401) $app.replaceChildren(h('div', { class: 'splash' }, h('p', {}, t('common.error.unreachable')), button(t('common.action.retry'), { icon: 'restart_alt', onclick: () => location.reload() }))); }
})();
setInterval(refresh, 5000); watchEvents();
document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
