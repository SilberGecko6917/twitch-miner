// Shared state: what the server says, what is saved and what is being edited.
import { api, clone, get, put, same } from './dom.js';
import { listOf, t } from './i18n.js';
import { toast } from './ui.js';

export const S = {
  meta: null, protected: true, name: 'Twitch Miner',
  state: {},                                  // /api/state, new every 5 seconds
  saved: null, draft: null, rev: null,        // settings: saved / being edited
  errors: {},                                 // path → error text from the server
  page: 'overview', part: '', rest: '',       // from the address: #page/part/rest
};

// --- Events: 'state' (news from the server), 'draft' (a setting was changed), 'saved' (saved, discarded or language switched), 'page' (page was built) ---
const listeners = {};
/** Adds a listener, returns a function that removes it. */
export function on(name, fn) { (listeners[name] ??= new Set()).add(fn); return () => listeners[name].delete(fn); }
export const emit = (name) => listeners[name]?.forEach((fn) => { try { fn(); } catch (e) { console.error(e); } });

/** Sets a new saved state and puts the user's own changes back on top. Returns the paths that were changed elsewhere as well. */
function rebase({ settings, rev }) {
  const before = S.saved, own = before ? changes().map((p) => [p, get(S.draft, p)]) : [];
  Object.assign(S, { saved: settings, draft: clone(settings), rev });
  for (const [p, v] of own) put(S.draft, p, v);
  return own.filter(([p]) => !same(get(before, p), get(settings, p))).map(([p]) => p);
}
/** Loads everything. Unsaved changes are still there after signing in again. */
export async function load() {
  const [meta, settings, state, me] = await Promise.all([api('meta'), api('settings'), api('state'), api('me')]);
  rebase(settings); Object.assign(S, { meta, state, errors: {}, protected: me.protected });
}
let saving = false;
export async function refresh() {
  if (!S.meta || document.hidden) return;
  try { S.state = await api('state'); } catch (e) { if (e.status === 401 || !S.meta) return; S.state = { ...S.state, status: 'offline' }; }
  emit('state'); await catchUp();
}
/** If something was saved elsewhere, it arrives here too. Not in the middle of own changes, while typing or dragging, or behind an open window. */
async function catchUp() {
  const free = () => S.meta && !saving && !changes().length && !document.querySelector('dialog[open], .menu, .dragging, #app :is(textarea, select, input:not([type=checkbox], [type=radio], [type=range])):focus');
  if (!S.state.saved_rev || S.state.saved_rev === S.rev || !free()) return;
  try { const news = await api('settings'); if (news.rev !== S.rev && free()) { rebase(news); S.errors = {}; emit('saved'); } } catch { /* again with the next state */ }
}

/** Call after every change to the draft: updates fields and the save bar. */
export const changed = () => emit('draft');
/** Paths of all changed values; a list counts as one change. */
export function changes(a = S.saved, b = S.draft, path = '') {
  if (same(a, b)) return [];
  const plain = (v) => v && typeof v === 'object' && !Array.isArray(v);
  if (!plain(a) || !plain(b)) return [path];
  return [...new Set([...Object.keys(a), ...Object.keys(b)])].flatMap((k) => changes(a[k], b[k], path ? `${path}.${k}` : k));
}
/** Where to find a setting: [page, part]. */
export function whereIs(path) {
  const [a, b, c] = path.split('.');
  if (['streamers', 'blacklist'].includes(a) || a.startsWith('followers')) return ['channels', { streamers: 'favorites', blacklist: 'ignored' }[a] ?? 'followed'];
  if (a === 'defaults' && b === 'bet') return ['bets', c === 'filter' ? 'filter' : 'strategy'];
  if (a === 'hunt') return ['drops', 'hunt'];
  if (a === 'defaults' || a === 'claim_drops_startup' || a === 'priority') return ['rules', a === 'priority' ? 'priority' : 'collect'];
  if (a === 'notifications') return ['alerts', b];
  return ['system', { appearance: 'appearance', username: 'account', logger: 'logs' }[a] ?? 'more'];
}
export function discard() { S.draft = clone(S.saved); S.errors = {}; emit('saved'); }
/** Something was saved elsewhere in the meantime: fetch it, keep the own changes and say so. */
async function merge() {
  const both = rebase(await api('settings')).filter((p) => ['streamers', 'blacklist', 'priority'].includes(p));
  S.errors = {}; emit('saved');
  if (!changes().length) return toast(t('common.conflict.updated'));
  toast([t('common.conflict.kept'), both.length > 0 && t('common.conflict.both', { lists: listOf(both.map((p) => t(`common.conflict.${p}`))) })].filter(Boolean).join(' '), null, 15000);
}
/** Saves the draft or the given settings; whatever differs from them then stays in the draft.
 *  Input errors end up in S.errors and the page with the first one opens. */
export async function save(what = S.draft) {
  if (saving) return false;
  // The page accepts nothing while the answer is on its way: it would be overwritten by the new state.
  const app = document.getElementById('app'), focus = document.activeElement;
  let res, error;
  saving = true; app.inert = true;
  try { res = await api('settings', 'PUT', { settings: what, rev: S.rev }); } catch (e) { error = e; }
  saving = false; app.inert = false;
  if (focus?.isConnected) focus.focus({ preventScroll: true });
  if (res) {
    if (what === S.draft) Object.assign(S, { saved: res.settings, draft: clone(res.settings), rev: res.rev }); else rebase(res);
    S.errors = {}; emit('saved'); toast(t('common.saveBar.done')); setTimeout(refresh, 2500);
    return true;
  }
  if (error.status === 409) { try { await merge(); } catch (e) { toast(e.message); } return false; }
  toast(error.message);
  if (error.data?.fields) {
    S.errors = error.data.fields;
    const [page, part] = whereIs(Object.keys(S.errors)[0]);
    if (page !== S.page) location.hash = `${page}/${part}`; else emit('saved');
    setTimeout(() => document.querySelector('[aria-invalid=true]')?.focus(), 400);
  }
  return false;
}

/** While loading, channels arrive first, then points and status one after the other. This many are complete. */
export function loadedCount() {
  const all = S.state.streamers ?? [];
  return S.state.status === 'loading' ? all.findLastIndex((s) => s.points > 0 || s.online) + 1 : all.length;
}
/** What the health check complains about right now */
export const healthProblems = () => (S.state.health?.checks ?? []).filter((c) => c.state === 'warning' || c.state === 'error');
export const findChannel = (name) => S.state.streamers?.find((s) => s.name === name);
/** Like findChannel(), but also knows guests: channels the miner only watches for a drop. They are in the slot, not in the list. */
export function channelInfo(name) {
  const slot = S.state.slots?.find((s) => s.name === name && s.guest);
  return findChannel(name) ?? (slot && { name, title: slot.title, game: slot.game, viewers: slot.viewers, avatar: slot.avatar, streak: null, online: true, guest: true });
}
let shift = 0, seen;
/** Time of the server in seconds: the clock of the device may be wrong. */
export const now = () => { if (S.state.now && S.state.now !== seen) { seen = S.state.now; shift = seen - Date.now() / 1000; } return Date.now() / 1000 + shift; };
/** Minutes the miner has been watching in this slot, keeps running between two states. */
export const watchedMinutes = (slot) => (slot.minutes ?? 0) + Math.max(0, now() - S.state.now) / 60;
/** How far a drop is: { minutes, share, text, estimated }. If Twitch does not tell, the minutes in this stream or the
 *  count of the drop hunter (guess) are a rough estimate.
 *  null if even that says nothing any more: they are above the target and it still is not done. */
export function dropProgress({ required, minutes, guess }, slot) {
  const estimated = minutes == null || Boolean(guess), done = Math.floor(minutes == null ? slot ? watchedMinutes(slot) : Infinity : minutes);
  return estimated && done >= required ? null : { minutes: done, estimated, share: Math.min(1, done / required), text: t(estimated ? 'common.drop.about' : 'common.drop.progress', { minutes: done, required }) };
}

/** Makes a channel a favourite and opens its own settings. */
export function customizeChannel(name) {
  if (!S.draft.streamers.some((s) => s.username === name)) {
    S.draft.streamers.push({ username: name, enabled: true, overrides: {} });
    S.draft.blacklist = S.draft.blacklist.filter((n) => n !== name); changed();
  }
  location.hash = `channels/favorites/${name}`;
}
export function ignoreChannel(name) {
  S.draft.streamers = S.draft.streamers.filter((s) => s.username !== name);
  if (!S.draft.blacklist.includes(name)) S.draft.blacklist.push(name);
  changed();
}
/** Takes a channel off the ignore list. If it was a favourite before, it returns to the same place with its settings. */
export function unignoreChannel(name) {
  S.draft.blacklist = S.draft.blacklist.filter((n) => n !== name);
  const i = S.saved.streamers.findIndex((s) => s.username === name);
  if (i >= 0 && !S.draft.streamers.some((s) => s.username === name)) S.draft.streamers.splice(i, 0, clone(S.saved.streamers[i]));
  changed();
}
