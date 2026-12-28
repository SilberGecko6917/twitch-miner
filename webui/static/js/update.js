// A newer version on GitHub: banner on the overview, what is new, and how to get it.
import { h, api, patch } from './dom.js';
import { ago, t } from './i18n.js';
import { S, changes, emit, now, on, refresh } from './store.js';
import { button, iconButton, icon, notice, section, sheet, toast } from './ui.js';
import { loader } from './shapes.js';
import { pref } from './prefs.js';

export const HOME = 'https://github.com/SilberGecko6917/twitch-miner';
const COMMAND = './update.sh';
const busy = (u) => ['waiting', 'running'].includes(u?.progress);

async function start(close) {
  try { await api('update', 'POST', {}); close?.(); refresh(); } catch (e) { toast(e.message); }
}
async function copy() {
  try { await navigator.clipboard.writeText(COMMAND); toast(t('system.update.copied')); } catch { toast(t('system.update.copyFailed')); }
}
/** Asks GitHub now instead of waiting for the next look. If there is something new, it opens right away. */
export async function searchUpdate() {
  toast(t('system.update.searching'));
  try {
    const { result, update } = await api('update/search', 'POST', {});
    S.state = { ...S.state, update }; if (update.available) pref('updateLater', ''); emit('state');
    if (result !== 'ok') return toast(t(`system.update.search.${result}`));
    if (!update.available) return toast(t('system.update.search.nothing'));
    document.getElementById('toast').classList.remove('shown'); updateSheet();
  } catch (e) { toast(e.message); }
}
const effect = (u) => t(`system.update.${u.available.restart ? 'restart' : 'keepsRunning'}`);

/** What is new and how to get it */
export function updateSheet() {
  const u = S.state.update;
  if (!u?.available) return;
  const { count, changes: titles, restart, newest } = u.available, more = count - titles.length;
  sheet(t('system.update.available'), (close) => [
    notice(effect(u), { tone: restart ? 'info' : 'good' }),
    u.progress === 'failed' && notice([t('system.update.failed.text'), h('pre', { class: 'update-output' }, u.message)], { tone: 'error' }),
    u.progress === 'stuck' && notice(t('system.update.stuck.text'), { tone: 'warning' }),
    u.button && button(t('system.update.action'), { kind: 'filled', size: 'm', icon: 'download', onclick: () => start(close) }),
    section(t(u.button ? 'system.update.byHand' : 'system.update.howTitle'), t('system.update.command'), [
      h('div', { class: 'update-command' }, h('code', {}, COMMAND), iconButton('content_copy', t('system.update.copy'), { onclick: copy })),
      !u.button && h('p', { class: 'quiet' }, t('system.update.buttonHint'), ' ', h('code', {}, 'sudo ./update.sh --button on'))]),
    section(t('system.update.news'), null, [
      h('ul', { class: 'update-news' }, titles.map((title) => h('li', {}, title))),
      more > 0 && h('p', { class: 'quiet' }, t('system.update.more', { count: more })),
      h('p', {}, h('a', { href: `${HOME}/compare/${u.commit}...${newest}`, target: '_blank', rel: 'noreferrer' }, t('system.update.github')))]),
  ]);
}

/** For the banners of the frame: [key, build(banner)]. Only on the overview, the page System always shows the state. */
export function updateBanner() {
  const u = S.state.update, a = u?.available;
  if (S.page !== 'overview' || (!busy(u) && (!a || (pref('updateLater') === a.newest && !u.progress)))) return [null, () => null];
  return [[u.progress, a], (banner) => {
    if (busy(u)) return banner('quiet', loader(t('system.update.running.title'), 's'), t('system.update.running.title'), t('system.update.running.text'));
    const sign = icon('download', { filled: true }), details = button(t(`system.update.${u.button ? 'details' : 'how'}`), { kind: u.button ? 'text' : 'filled', onclick: updateSheet });
    if (u.progress) return banner('error', sign, t(`system.update.${u.progress}.title`), t(`system.update.${u.progress}.short`), details);
    const later = button(t('system.update.later'), { kind: 'text', onclick: () => { pref('updateLater', a.newest); refresh(); } });
    return banner('primary', sign, t('system.update.available'), `${t('system.update.changes', { count: a.count })} ${effect(u)}`,
      [later, details, u.button && button(t('system.update.action'), { kind: 'filled', onclick: () => start() })]);
  }];
}

/** Value for the row on the page System */
export function updateState(box) {
  const u = S.state.update, a = u?.available, checked = u?.checked && ago(u.checked, now());
  patch(box, [u?.progress, a, checked, u?.commit], () => (busy(u) ? t('system.update.running.title')
    : a ? button(t('system.update.show', { count: a.count }), { icon: 'download', onclick: updateSheet })
      : [t(u?.checked ? 'system.update.current' : 'system.update.unknown', { ago: checked || '' }), button(t('system.update.search.action'), { icon: 'sync', onclick: searchUpdate })]));
}

// After an update the page still runs the old scripts. It loads itself again, but not while somebody is typing or has unsaved changes.
let build;
on('state', () => {
  const { commit } = S.state.update ?? {};
  if (!commit) return;
  build ??= commit;
  if (build === commit || changes().length || document.querySelector('dialog[open], .menu, #app :is(textarea, select, input:not([type=checkbox], [type=radio], [type=range])):focus')) return;
  pref('updated', commit); location.reload();
});
/** Once after the page has loaded itself again */
export function sayUpdated() {
  if (pref('updated') && pref('updated') === S.state.update?.commit) toast(t('system.update.done'));
  pref('updated', '');
}
