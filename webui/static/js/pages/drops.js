// Drops: what is running and being watched, what can still be had, the drop hunter, and what is already there.
import { api, groupBy, h, svg, patch } from '../dom.js';
import { date, dateTime, duration, has, lang, listOf, minutesText, num, rich, t, time } from '../i18n.js';
import { S, changed, dropProgress, findChannel, watchedMinutes } from '../store.js';
import { field, track } from '../fields.js';
import { button, chip, empty, icon, iconButton, list, menu, notice, row, searchField, section, select, tag, toast } from '../ui.js';
import { loader, shapeOf, shapePath, wave } from '../shapes.js';
import { avatar } from '../avatar.js';
import { jumpTo } from '../navigation.js';

const INVENTORY = 'https://www.twitch.tv/drops/inventory', CAMPAIGNS = 'https://www.twitch.tv/drops/campaigns';
let data = null, loadedAt = 0, loadedRev, failed = false, jumpWhenLoaded = '', nowBox, alsoBox, openBox, gamesBox, languagesBox, suggestBox, codesBox, earnedBox, live = [], openLive = [];
const filter = { text: '', game: '' };

async function load() {
  loadedAt = Date.now(); loadedRev = S.rev;
  try { data = await api('drops'); failed = false; } catch { failed = true; }
  draw();
  if (jumpWhenLoaded && data) { document.getElementById(`part-${jumpWhenLoaded}`)?.scrollIntoView(); jumpWhenLoaded = ''; }
}
const NEW_TAB = { target: '_blank', rel: 'noreferrer' };
const external = (text, href, more = {}) => button(text, { href, ...NEW_TAB, icon: 'open_in_new', ...more });
const channelLink = (name) => h('a', { href: `https://www.twitch.tv/${encodeURIComponent(name)}`, ...NEW_TAB }, name);

let count = 0;
/** Picture of a drop in an M3 shape. Without a picture, or if it fails to load, the gift stays. */
function dropImage(d, size = 'm', shape = shapeOf(d.name)) {
  const id = `drop${++count}`, path = shapePath(shape);
  return h('span', { class: `drop-image drop-image-${size}`, 'aria-hidden': 'true' }, svg('svg', { viewBox: '0 0 100 100' }, svg('path', { d: path })), icon('redeem', { filled: true }),
    d.image && svg('svg', { viewBox: '0 0 100 100' }, svg('defs', {}, svg('clipPath', { id }, svg('path', { d: path }))), svg('path', { d: path }), svg('image', { href: d.image, width: 100, height: 100, preserveAspectRatio: 'xMidYMid slice', 'clip-path': `url(#${id})`, onerror: (e) => e.target.parentElement.remove() })));
}
/** "8 days left, until 4 January", in the last two days with the time */
function timeLeft(at) {
  if (!at) return '';
  const seconds = at - Date.now() / 1000, hours = Math.floor(seconds / 3600), when = { date: date(at * 1000, { day: 'numeric', month: 'long' }), time: time(at * 1000) };
  if (seconds <= 0) return t('drops.left.over');
  if (hours >= 48) return t('drops.left.days', { count: Math.floor(hours / 24), date: when.date });
  return hours > 1 ? t('drops.left.hours', { count: hours, ...when }) : t('drops.left.soon', when);
}
const lines = (parts) => parts.filter(Boolean).flatMap((x, i) => (i ? [h('br'), x] : [x]));

// --- Why it does or does not move ---------------------------------------------------
const CHECK_TONES = { ok: 'good', tight: 'warning', you: 'warning', unsure: 'quiet', late: 'error' };
const when = (at) => dateTime(at * 1000);
const checkState = (c) => (c.state === 'ok' && c.fits === 'tight' ? 'tight' : c.state);
function reasonText(r) {
  if (r.key === 'choose') return [r.channels > 0 && t('drops.check.reason.tried', { count: r.channels }), t('drops.check.reason.choose', { name: r.name })].filter(Boolean).join(' ');
  return r.key === 'nothing' ? t('drops.check.reason.nothing', { count: r.channels }) : has(`drops.check.reason.${r.key}`) ? t(`drops.check.reason.${r.key}`) : '';
}
/** What Twitch reports for a drop, and until when it can still work out */
function checkFacts(c) {
  const numbers = { day: c.day, days: c.days, minutes: c.minutes, required: c.required };
  return [c.counts && t('drops.check.counts', { name: c.counts }),
    c.minutes == null ? !c.reasons.some((r) => r.key === 'subscription') && t('drops.check.none') : c.days ? t(c.again ? 'drops.check.dayDone' : 'drops.check.days', numbers) : t('drops.check.minutes', numbers),
    c.again && t('drops.check.again', { when: when(c.again) }), c.fits === 'tight' && c.start_by && t('drops.check.startBy', { when: when(c.start_by) })].filter(Boolean).join(' ');
}
/** What has to be the same for a row to stay as it is. The numbers move on without building it again. */
const checkKey = (c) => c && [checkState(c), c.reasons];
/** The short answer, the reasons with what to do about them, and what Twitch reports. find() returns the entry with its latest numbers, queue holds what is refreshed.
    brief: the numbers stand right above already, so they are left out while everything is fine. */
function checkLines(c, find, queue, brief = false) {
  if (!c) return null;
  const facts = !(brief && checkState(c) === 'ok') && h('span', { class: 'check-facts' });
  if (facts) queue.push(() => { const text = checkFacts(find()?.check ?? c); if (facts.textContent !== text) facts.textContent = text; });
  const state = checkState(c);
  return h('span', { class: 'drop-check' }, h('span', { class: 'check-head' }, tag(t(`drops.check.${state}`), CHECK_TONES[state]), facts),
    c.reasons.map((r) => h('span', { class: 'check-reason' }, icon(r.key === 'late' ? 'error' : r.key === 'nothing' ? 'help' : 'warning', { filled: true }), h('span', {}, reasonText(r)),
      r.url && external(t('drops.check.link'), r.url, { kind: 'text', size: 'xs' }))));
}
/** When Twitch last answered, or that it refuses to */
const answerNote = () => (data?.twitch?.refused ? notice(t('drops.check.refused'), { tone: 'warning' }) : data?.twitch?.at ? h('p', { class: 'quiet drop-note' }) : null);

// --- Running now -----------------------------------------------------------------
const sameDrop = (a, b) => a.name === b.name && a.campaign === b.campaign;
/** What /api/drops knows about the drop of a slot. For guests it is among the rewards that can still be had. */
function known(drop) {
  const active = data?.active.find((a) => sameDrop(a, drop)), open = data?.available?.find((a) => a.reward === drop.name && a.campaign === drop.campaign);
  return active ?? (open ? { image: open.image, ends_at: open.ends_at, check: open.check } : {});
}
/** What the slots are watching for a drop right now */
const inSlots = () => (S.state.status === 'running' ? S.state.slots ?? [] : []).filter((s) => s.drop).map((s) => {
  const k = known(s.drop);
  return { ...k, ...s.drop, game: k.game ?? s.game, channel: s.name, avatar: s.avatar, guest: Boolean(s.guest), counted: s.guest && s.drop.minutes != null, minutes: s.guest ? null : s.drop.minutes ?? k.minutes ?? null };
});
const claims = () => S.draft.defaults.claim_drops, hasRule = () => S.draft.priority.includes('DROPS'), hunts = () => S.draft.hunt.enabled;
/** What it takes to get drops: [is it so?, title, text, where to change it] */
const needs = () => [
  claims() ? [true, t('drops.need.collect.on'), t('drops.need.collect.textOn'), '#rules/collect/claim_drops'] : [false, t('drops.need.collect.off'), t('drops.need.collect.textOff'), '#rules/collect/claim_drops'],
  hasRule() ? [true, t('drops.need.rule.on', { place: S.draft.priority.indexOf('DROPS') + 1 }), t('drops.need.rule.textOn'), '#rules/priority/DROPS'] : [false, t('drops.need.rule.off'), t('drops.need.rule.textOff'), '#rules/priority/DROPS'],
];
const missing = () => needs().filter(([ok]) => !ok).map(([, title, text, href]) => notice([h('b', {}, `${title}. `), text], { tone: 'warning', action: button(t('drops.need.go'), { href, kind: 'text' }) }));
const guestTag = () => h('span', { class: 'drop-guest', title: t('drops.guestHint') }, tag(t('drops.guest'), 'quiet', 'person'));

function hero(d) {
  const next = data.active.filter((a) => a.campaign === d.campaign && !sameDrop(a, d)).sort((a, b) => a.required - b.required);
  const box = h('div', { class: 'drop-progress' }), text = h('b'), hidden = h('p'), bar = wave(0, { text: t('drops.progressOf', { name: d.name }) }), face = avatar(d.channel, { image: d.avatar ?? findChannel(d.channel)?.avatar, streak: findChannel(d.channel)?.streak });
  live.push(() => {
    const slot = S.state.slots?.find((s) => s.name === d.channel), minutes = slot ? watchedMinutes(slot) : 0, p = dropProgress(d.counted ? { ...d, minutes: slot?.drop?.minutes ?? 0, guess: slot?.drop?.guess ?? d.guess } : d, slot);
    patch(box, [Boolean(p), p?.estimated], () => (!p ? hidden : [h('p', {}, text), bar, p.estimated && h('p', { class: 'drop-estimate' }, t('drops.now.estimated'))]));
    if (p) { text.textContent = p.text; bar.set(p.share); } else hidden.textContent = minutes >= 1 ? t('drops.now.hiddenSince', { time: duration(minutes * 60) }) : t('drops.now.hidden');
    face.set({ image: slot?.avatar ?? findChannel(d.channel)?.avatar, streak: findChannel(d.channel)?.streak });
  });
  return h('article', { class: 'card tone-primary drop-hero' }, dropImage(d, 'xl', 'cookie9'), h('header', {}, h('h3', {}, d.name), h('p', {}, d.game ? t('drops.now.campaignIn', { campaign: d.campaign, game: d.game }) : t('drops.now.campaign', { campaign: d.campaign }))), h('div', { class: 'drop-rest' },
    h('ul', { class: 'drop-facts' }, h('li', {}, face, h('span', {}, rich('drops.on', { channel: channelLink(d.channel) })), d.guest && guestTag()),
      h('li', {}, icon('timer'), h('span', {}, t('drops.watchFor', { time: minutesText(d.required) }))), d.ends_at && h('li', {}, icon('schedule'), h('span', {}, timeLeft(d.ends_at)))),
    box, checkLines(d.check, () => known(d), live, true),
    next.length > 0 && h('div', { class: 'drop-next' }, h('p', {}, t('drops.now.next')), h('ul', {}, next.map((a) => h('li', {}, dropImage(a, 's'), h('span', {}, h('b', {}, a.name), h('span', {}, minutesText(a.required)))))))));
}
const accountNote = () => h('p', { class: 'quiet drop-note' }, rich('drops.account', { link: h('a', { href: CAMPAIGNS, ...NEW_TAB }, 'twitch.tv/drops') }));
function campaign(drops) {
  const [a] = drops, open = drops.sort((x, y) => x.required - y.required);
  return list([row(a.campaign, lines([a.game, a.channel && rich('drops.on', { channel: channelLink(a.channel) }), timeLeft(a.ends_at)]), { class: 'drop-campaign' }),
    ...open.map((d) => row(d.name, d.minutes === null ? t('drops.watchFor', { time: minutesText(d.required) }) : t('drops.also.done', { minutes: d.minutes, required: d.required }), { leading: dropImage(d), below: [d.minutes !== null && wave(d.minutes / d.required, { text: t('drops.progressOf', { name: d.name }), moving: false }), checkLines(d.check, () => d, { push: (fn) => fn() }, true)] }))]);
}
const howTo = () => list([
  ...[...needs(), hunts() ? [true, t('drops.need.hunter.on'), t('drops.need.hunter.textOn'), '#drops/hunt'] : [false, t('drops.need.hunter.off'), t('drops.need.hunter.textOff'), '#drops/hunt']]
    .map(([ok, title, text, href]) => row(title, text, { leading: icon(ok ? 'check' : 'warning', { filled: true, class: ok ? 'is-ok' : 'is-missing' }), href, trailing: icon('chevron_right') })),
  !hunts() && row(t('drops.need.channel.title'), t('drops.need.channel.text'), { href: CAMPAIGNS, ...NEW_TAB, leading: icon('sports_esports'), trailing: icon('open_in_new') }),
  row(t('drops.need.account.title'), t('drops.need.account.text'), { leading: icon('key') }),
]);

function drawActive() {
  const now = inSlots(), running = S.state.status === 'running', active = data?.active ?? [], shown = new Set(now.map((d) => d.campaign));
  const groups = Object.values(groupBy(active.filter((a) => !shown.has(a.campaign)), (a) => a.campaign)).sort((a, b) => (a[0].ends_at ?? Infinity) - (b[0].ends_at ?? Infinity));
  const hour = Math.floor(Date.now() / 3600000), settings = [claims(), S.draft.priority, hunts()];
  const still = ({ check, ...d }) => [d, checkKey(check)]; // its numbers move without building the card again
  patch(nowBox, [Boolean(data), failed, now.map(still), active.filter((a) => shown.has(a.campaign)).map(still), hour, !now.length && [running, active.length > 0, stillOpen().length > 0, settings]], () => {
    live = [];
    if (!data) return failed ? notice(t('drops.failed'), { tone: 'error', action: button(t('drops.retry'), { kind: 'text', onclick: load }) }) : h('div', { class: 'drop-loading' }, loader(t('drops.loading')));
    if (now.length) return section(t('drops.now.title'), t('drops.now.text'), now.map(hero));
    if (active.length) return [...missing(), !running ? notice(t('drops.now.notRunningBefore')) : !missing().length && notice(t('drops.now.noSlot'), { action: button(t('drops.now.toPriority'), { href: '#rules/priority', kind: 'text' }) })];
    if (stillOpen().length) return [notice(running ? t('drops.now.noneLive') : t('drops.now.notRunning')), ...missing()];
    return h('div', { class: 'drop-empty' }, empty('redeem', t('drops.empty.title'), running ? t('drops.empty.text') : t('drops.empty.textStopped')), section(t('drops.need.title'), '', howTo()));
  });
  patch(alsoBox, [groups, hour, now.length > 0], () => groups.length > 0 && section(now.length ? t('drops.also.title') : t('drops.also.titleOnly'), now.length ? t('drops.also.text') : '', [...groups.map(campaign), accountNote()]));
  nowBox.parentElement.classList.toggle('two', now.length > 0 && groups.length > 0);
  for (const fn of live) fn();
}

// --- Still to get ------------------------------------------------------------------
const MOST = 6;
let showAll = false;
/** What can still be had, without what already stands above as running. The server has sorted it. */
const stillOpen = () => (data?.available ?? []).filter((a) => !data.active.some((x) => x.campaign === a.campaign && x.name === a.reward));
const listed = (streamers, name) => streamers.some((s) => s.enabled && s.username === name.toLowerCase());
/** 'missing': none of its channels is in the own list, 'added': only since the last saving, '' otherwise */
function channelState(a) {
  if (!a.channels?.length || a.followed || a.channels.some((n) => listed(S.saved.streamers, n))) return '';
  return a.channels.some((n) => listed(S.draft.streamers, n)) ? 'added' : 'missing';
}
/** What the hunter does for a reward. The server answers for the saved settings, changes that are not saved yet are put on top. */
function huntState(a) {
  const { state } = a.hunt ?? {}, skip = S.draft.hunt.skip;
  if (!state) return '';
  if (a.id && skip.includes(a.id)) return 'skipped';
  if (!hunts()) return 'off';
  if (!claims() || !hasRule()) return 'blocked';
  if (state === 'skipped') return S.saved.hunt.skip.includes(a.id) ? 'pending' : 'searching';
  return state === 'off' ? (loadedRev === S.rev ? 'pending' : 'searching') : state;
}
/** Puts channels at the end of the favorites. The bar at the bottom saves them. */
function addChannels(names) {
  names = [...new Set(names.map((n) => n.toLowerCase()))];
  for (const n of names) {
    const there = S.draft.streamers.find((s) => s.username === n);
    if (there) there.enabled = true; else S.draft.streamers.push({ username: n, enabled: true, overrides: {} });
    S.draft.blacklist = S.draft.blacklist.filter((x) => x !== n);
  }
  changed(); toast(t('drops.open.addedNow', { count: names.length, name: names[0] }));
}
/** After a change the row is a new one: back to its last button, skip or hunt again. */
const focusRow = (key) => [...openBox.querySelectorAll('.drop-reward')].find((e) => e.dataset.key === key)?.querySelector('.trailing button:last-of-type')?.focus();
function setSkip(a, skip) {
  S.draft.hunt.skip = S.draft.hunt.skip.filter((id) => id !== a.id); if (skip) S.draft.hunt.skip.push(a.id);
  changed(); focusRow(rowKey(a));
}
const rowKey = (a) => a.id ?? `${a.campaign}/${a.reward}`;
function where(a) {
  if (a.channels?.length) {
    const links = a.channels.slice(0, 3).flatMap((n, i) => [i > 0 && ', ', channelLink(n)]), rest = a.channels.length - 3, all = rest > 0 ? rich('drops.open.andMore', { channels: links, count: rest }) : links;
    return h('span', {}, a.channels.length > 1 ? rich('drops.open.onlyOnThese', { channels: all }) : rich('drops.open.onlyOn', { channels: all }));
  }
  const games = (a.categories ?? []).filter((g) => g !== a.game);
  return games.length ? h('span', {}, t('drops.open.categories', { games: listOf(games) })) : a.text && !a.categories?.length && h('span', { class: 'drop-text' }, a.text);
}
const HUNT_ICONS = { watching: 'visibility', waiting: 'schedule', searching: 'search', paused: 'pause', resting: 'check', skipped: 'block', paid: 'schedule', off: 'visibility_off', blocked: 'warning', impossible: 'help', pending: 'save' };
function huntLine(a, state) {
  const { channel, until } = a.hunt, many = a.channels?.length > 1;
  const text = {
    watching: () => rich('drops.hunt.state.watching', { channel: channelLink(channel) }),
    waiting: () => (many ? t('drops.hunt.state.waitingAny') : a.channels?.length ? t('drops.hunt.state.waitingFor', { channel: a.channels[0] }) : t('drops.hunt.state.waiting')),
    searching: () => t('drops.hunt.state.searching'), paused: () => (until ? t('drops.hunt.state.paused', { when: dateTime(until * 1000) }) : t('drops.hunt.state.pausedOnly')), resting: () => t('drops.hunt.state.resting', { when: dateTime(until * 1000) }), skipped: () => t('drops.hunt.state.skipped'), paid: () => t('drops.hunt.state.paid'),
    off: () => t('drops.hunt.state.off'), blocked: () => t('drops.hunt.state.blocked'), impossible: () => t('drops.hunt.state.impossible'), pending: () => t('drops.hunt.state.pending'),
  }[state];
  if (!text) return null;
  const line = h('span', { class: `hunt-line hunt-${state}` }, icon(HUNT_ICONS[state], { filled: true }), h('span', {}, text()));
  if (state !== 'watching') return line;
  const bar = wave(0, { text: t('drops.progressOf', { name: a.reward }) }), text2 = h('b');
  openLive.push(() => {
    const slot = S.state.slots?.find((s) => s.name === channel && s.drop?.name === a.reward), p = dropProgress({ required: a.required, minutes: slot?.drop.minutes ?? a.hunt.minutes ?? 0, guess: slot?.drop.guess ?? true });
    text2.textContent = p?.text ?? t('drops.now.hidden'); bar.hidden = !p; if (p) bar.set(p.share);
  });
  line.append(text2);
  return [line, bar];
}
function reward(a) {
  const own = channelState(a), many = a.channels?.length > 1, state = huntState(a), key = rowKey(a);
  const add = (name) => { addChannels([name]); focusRow(key); };
  const plus = own === 'missing' && button(many ? t('drops.open.addOne') : t('drops.open.add'), { icon: 'add', kind: 'text', 'aria-haspopup': many ? 'menu' : undefined, 'aria-label': many ? undefined : t('drops.open.addName', { name: a.channels[0] }),
    onclick: () => (many ? menu(plus, a.channels.slice(0, 12).map((n) => ({ text: n, icon: 'add', onclick: () => add(n) }))) : add(a.channels[0])) });
  const skipping = state === 'skipped', skip = a.id && !['', 'impossible', 'off', 'blocked'].includes(state)
    && button(skipping ? t('drops.open.again') : t('drops.open.skip'), { kind: skipping ? 'tonal' : 'outlined', 'aria-label': skipping ? t('drops.open.againName', { name: a.reward }) : t('drops.open.skipName', { name: a.reward }), onclick: () => setSkip(a, !skipping) });
  const facts = [a.game ?? a.campaign, a.required && t('drops.watchFor', { time: minutesText(a.required) }), timeLeft(a.ends_at)].filter(Boolean).join(', ');
  return row(a.reward, [h('span', {}, facts), where(a)], {
    class: `drop-reward ${skipping ? 'is-skipped' : ''}`, dataset: { key }, leading: dropImage({ name: a.reward, image: a.image }), below: [state && huntLine(a, state), state !== 'skipped' && !(state === 'impossible' && a.check?.state === 'ok') && checkLines(a.check, () => data?.available?.find((x) => rowKey(x) === key), openLive)],
    trailing: (skip || plus || own === 'added') && [own === 'added' && tag(t('drops.open.added'), 'good', 'star'), plus, skip] });
}
function drawOpen() {
  const all = stillOpen(), absent = [...new Set(all.filter((a) => channelState(a) === 'missing').map((a) => a.channels[0].toLowerCase()))].filter((n) => !S.draft.blacklist.includes(n));
  const still = ({ hunt, check, ...a }) => [a, hunt?.channel, hunt?.until, checkKey(check)]; // the minutes move without building the row again
  patch(openBox, [all.map(still), all.map(huntState), all.map(channelState), absent, showAll, data?.active.length > 0, Boolean(data?.twitch?.at), data?.twitch?.refused, Math.floor(Date.now() / 3600000)], () => {
    openLive = [];
    const answer = answerNote();
    if (answer?.tagName === 'P') openLive.push(() => { const text = t('drops.check.answered', { when: when(data.twitch.at) }); if (answer.textContent !== text) answer.textContent = text; });
    return all.length > 0 && section(t('drops.open.title'), t('drops.open.text'), [
      list(all.slice(0, showAll ? undefined : MOST).map(reward)),
      all.length > MOST && !showAll && button(t('drops.open.showMore', { count: all.length - MOST }), { icon: 'expand_more', class: 'drop-more', onclick: () => { showAll = true; drawOpen(); openBox.querySelectorAll('.drop-reward')[MOST]?.querySelector('a, button')?.focus(); } }),
      answer, !data.active.length && accountNote(),
    ], { id: 'part-open', actions: absent.length > 1 && !hunts() && button(t('drops.open.addAll', { count: absent.length }), { icon: 'add', title: listOf(absent), onclick: () => addChannels(absent) }) });
  });
  openBox.parentElement?.classList.toggle('two', all.length > 0);
  for (const fn of openLive) fn();
}

// --- Drop hunter -------------------------------------------------------------------
const fold = (name) => name.trim().toLowerCase();
const GAME_TONES = { open: 'good', nothing: 'quiet', not_found: 'warning', unknown: 'quiet', pending: 'primary' };
/** State of a game. Those that are not saved yet do not have one. */
function gameState(name) {
  if (!S.saved.hunt.games.some((g) => fold(g) === fold(name))) return 'pending';
  const { state } = data?.games?.find((g) => fold(g.name) === fold(name)) ?? {};
  return state in GAME_TONES ? state : 'unknown';
}
function drawGames() {
  const { games } = S.draft.hunt, problems = games.map((_, i) => S.errors[`hunt.games.${i}`] ?? '');
  patch(gamesBox, [games, games.map(gameState), problems], () => {
    if (!games.length) return h('p', { class: 'quiet hunt-none' }, t('drops.hunt.games.empty'));
    return list(games.map((name, i) => {
      const state = gameState(name);
      return row(name, problems[i] ? h('span', { class: 'error-text' }, problems[i]) : state === 'not_found' && t('drops.hunt.games.notFoundHint'), {
        class: 'hunt-game', role: 'listitem', tabIndex: problems[i] ? -1 : undefined, 'aria-invalid': problems[i] ? 'true' : undefined,
        trailing: [tag(t(`drops.hunt.games.${state}`), GAME_TONES[state]), iconButton('close', t('drops.hunt.games.remove', { name }), { onclick: () => removeGame(i) })] });
    }), { role: 'list', 'aria-label': t('drops.hunt.games.title') });
  });
}
function removeGame(i) {
  const [name] = S.draft.hunt.games.splice(i, 1);
  for (const path of Object.keys(S.errors)) if (path.startsWith('hunt.games')) delete S.errors[path];
  changed();
  toast(t('drops.hunt.games.removed', { name }));
  (gamesBox.querySelectorAll('.hunt-game button')[Math.min(i, S.draft.hunt.games.length - 1)] ?? document.querySelector('.hunt-add input'))?.focus();
}
/** Languages of streams on Twitch that can be chosen, in the spelling of Twitch. Others that are saved stay in the list. */
const STREAM_LANGUAGES = ['ar', 'bg', 'ca', 'cs', 'da', 'de', 'el', 'en', 'es', 'fi', 'fr', 'hi', 'hu', 'id', 'it', 'ja', 'ko', 'ms', 'nl', 'no', 'pl', 'pt', 'ro', 'ru', 'sk', 'sv', 'th', 'tl', 'tr', 'uk', 'vi', 'zh', 'zh_hk'], MOST_LANGUAGES = 10;
function languageName(code) {
  try { return new Intl.DisplayNames([lang()], { type: 'language' }).of(code.replace('_', '-')); } catch { return code; }
}
/** Which languages the hunter prefers, the first one most. */
function drawLanguages() {
  const { languages } = S.draft.hunt, problem = S.errors['hunt.languages'] ?? '';
  const edit = (change, focus) => { change(); delete S.errors['hunt.languages']; changed(); (languagesBox.querySelectorAll('.hunt-language button:not(:disabled)')[focus] ?? languagesBox.querySelector('select'))?.focus(); };
  patch(languagesBox, [languages, problem], () => {
    const free = STREAM_LANGUAGES.filter((c) => !languages.includes(c)).map((c) => [c, languageName(c)]).sort((a, b) => a[1].localeCompare(b[1], lang()));
    return [
      languages.length > 0 && list(languages.map((code, i) => {
        const name = languageName(code);
        return row(name, '', { class: 'hunt-game hunt-language', role: 'listitem', leading: h('b', { class: 'tabular' }, i + 1), trailing: [
          i > 0 && iconButton('arrow_upward', t('drops.hunt.languages.up', { name }), { onclick: () => edit(() => languages.splice(i - 1, 2, code, languages[i - 1]), Math.max(0, 2 * (i - 1) - 1)) }),
          iconButton('close', t('drops.hunt.languages.remove', { name }), { onclick: () => edit(() => languages.splice(i, 1), Math.max(0, 2 * i - 1)) })] });
      }), { role: 'list', 'aria-label': t('drops.hunt.languages.title') }),
      languages.length < MOST_LANGUAGES && select([['', t('drops.hunt.languages.add')], ...free], '', (code) => { if (code) edit(() => languages.push(code), Infinity); }, { 'aria-label': t('drops.hunt.languages.add') }),
      problem && h('p', { class: 'error-text', role: 'alert' }, problem)];
  });
}
const MOST_SUGGESTED = 12;
let allSuggested = false;
/** Games with drops right now, to be added with one click. The miner asks Twitch about once an hour. */
function drawSuggestions() {
  const { suggest, games } = S.draft.hunt, news = S.saved.hunt.suggest ? data?.suggestions : null;
  const open = (news?.games ?? []).filter((n) => !games.some((g) => fold(g) === fold(n)));
  patch(suggestBox, [suggest, S.saved.hunt.suggest, news?.state, news?.at, open, allSuggested], () => suggest && [
    news?.state === 'failed' && notice(t('drops.hunt.suggest.failed'), { tone: 'warning' }),
    news?.at ? h('p', { class: 'quiet' }, t(open.length ? 'drops.hunt.suggest.found' : 'drops.hunt.suggest.nothing', { time: dateTime(news.at * 1000) }))
      : news?.state !== 'failed' && h('p', { class: 'quiet' }, t(S.saved.hunt.suggest ? 'drops.hunt.suggest.waiting' : 'drops.hunt.suggest.pending')),
    open.length > 0 && h('div', { class: 'chips', role: 'group', 'aria-label': t('drops.hunt.suggest.label') }, open.slice(0, allSuggested ? undefined : MOST_SUGGESTED).map((name, i) => chip(name, { icon: 'add', class: 'hunt-suggestion', 'aria-label': t('drops.hunt.suggest.add', { name }), onclick: () => {
      games.push(name); changed();
      const chips = suggestBox.querySelectorAll('.hunt-suggestion'); (chips[Math.min(i, chips.length - 1)] ?? document.querySelector('.hunt-add input'))?.focus();
    } }))),
    open.length > MOST_SUGGESTED && !allSuggested && button(t('drops.hunt.suggest.more', { count: open.length - MOST_SUGGESTED }), { kind: 'text', icon: 'expand_more', onclick: () => { allSuggested = true; drawSuggestions(); suggestBox.querySelectorAll('.hunt-suggestion')[MOST_SUGGESTED]?.focus(); } }),
  ]);
}
function hunter() {
  const input = h('input', { name: 'game', maxLength: 100, autocomplete: 'off', spellcheck: false, placeholder: t('drops.hunt.games.placeholder'), 'aria-label': t('drops.hunt.games.label'), 'aria-describedby': 'hunt-problem', oninput: () => { problem.textContent = ''; } });
  const problem = h('p', { class: 'error-text', id: 'hunt-problem', role: 'alert' });
  const add = (e) => {
    e.preventDefault();
    const name = input.value.trim(), { games } = S.draft.hunt;
    if (!name) return input.focus();
    if (games.some((g) => fold(g) === fold(name))) { problem.textContent = t('drops.hunt.games.twice', { name }); return input.focus(); }
    games.push(name); input.value = ''; changed(); input.focus();
  };
  gamesBox = track(h('div'), drawGames); languagesBox = track(h('div', { class: 'stack tight' }), drawLanguages); suggestBox = track(h('div', { class: 'stack tight' }), drawSuggestions);
  return section(t('drops.hunt.title'), t('drops.hunt.text'), [
    list([field('hunt', { key: 'enabled', label: t('drops.hunt.enabled.label'), hint: t('drops.hunt.enabled.hint'), type: 'bool', icon: 'route' })]),
    track(h('div', { class: 'hunt-games' }, h('div', { class: 'hunt-games-head' }, h('h3', {}, t('drops.hunt.games.title')), h('p', { class: 'quiet' }, t('drops.hunt.games.text'))), gamesBox,
      h('form', { class: 'hunt-add', onsubmit: add }, h('span', { class: 'field' }, input), h('button', { class: 'btn btn-tonal btn-s' }, icon('add'), h('span', {}, t('drops.hunt.games.add')))), problem,
      list([field('hunt', { key: 'suggest', label: t('drops.hunt.suggest.title'), hint: t('drops.hunt.suggest.hint'), type: 'bool' })]), suggestBox),
    (el) => { el.classList.toggle('is-idle', !hunts()); if (S.errors['hunt.games']) problem.textContent = S.errors['hunt.games']; }),
    track(h('div', { class: 'hunt-games' }, h('div', { class: 'hunt-games-head' }, h('h3', {}, t('drops.hunt.languages.title')), h('p', { class: 'quiet' }, t('drops.hunt.languages.text'))), languagesBox),
    (el) => el.classList.toggle('is-idle', !hunts())),
  ], { id: 'part-hunt' });
}

// --- Already there -----------------------------------------------------------------
const isOver = (e) => Boolean(e.ends_at && e.ends_at < Date.now() / 1000);
/** Rewards with a code are only completed: the miner cannot redeem them. Once they are ticked off or the deadline is over they move to the others. */
const toPickUp = (e) => e.kind !== 'drop' && !e.redeemed && !isOver(e);
/** Twitch does not tell whether a code was redeemed, so you tick it off yourself. Applies right away, without the save bar. */
async function setRedeemed(e, redeemed) {
  try { await api('drops/redeemed', 'POST', { key: e.key, redeemed }); } catch (error) { toast(error.message); return; }
  for (const x of data?.earned ?? []) if (x.key === e.key) x.redeemed = redeemed;
  draw();
  if (redeemed) toast(t('drops.codes.marked', { name: e.name }), { text: t('drops.codes.undo'), onclick: () => setRedeemed(e, false) }); else toast(t('drops.codes.unmarked', { name: e.name }));
}
/** "Watched on a (23 min) and b (4 min)": where the drop hunter earned a reward, by its own count */
const watchedOn = (e) => e.watched?.length > 0 && t('drops.codes.watched', { channels: listOf(e.watched.map((w) => t('drops.codes.watchedFor', { channel: w.channel, time: minutesText(w.minutes) }))) });
function drawCodes() {
  const codes = (data?.earned ?? []).filter(toPickUp);
  patch(codesBox, [codes, new Date().toDateString()], () => codes.length > 0 && section(t('drops.codes.title'), t('drops.codes.text'),
    list(codes.map((c) => row(c.name, lines([c.campaign, c.ends_at ? timeLeft(c.ends_at) : c.at && t('drops.codes.done', { date: date(c.at * 1000, { day: 'numeric', month: 'long' }) }), watchedOn(c)]), { class: 'drop-code', leading: dropImage(c), trailing: [c.key && button(t('drops.codes.mark'), { kind: 'text', icon: 'check', 'aria-label': t('drops.codes.markName', { name: c.name }), onclick: () => setRedeemed(c, true) }), c.url && c.url !== INVENTORY && external(t('drops.codes.redeem'), c.url, { kind: 'outlined' })] }))), { actions: external(t('drops.codes.inventory'), INVENTORY, { kind: 'filled' }) }));
}
/** Heading a drop stands under: the last 7 days, then by month */
function period(at) {
  if (!at) return t('drops.earned.noDate');
  const d = new Date(at * 1000), day = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate()), age = Math.round((day(new Date()) - day(d)) / 86400000);
  return age < 7 ? t('drops.earned.week') : date(d, { month: 'long', year: 'numeric' });
}
const tile = (d) => h('li', { class: 'drop-tile', title: [d.campaign, watchedOn(d), d.at && dateTime(d.at * 1000, { dateStyle: 'long', timeStyle: 'short' })].filter(Boolean).join(', ') || undefined }, dropImage(d, 'l'), h('b', {}, d.name), h('span', {}, d.kind === 'drop' ? d.game : t(d.redeemed ? 'drops.earned.redeemed' : 'drops.earned.deadline')), d.at && h('time', { dateTime: new Date(d.at * 1000).toISOString() }, date(d.at * 1000, { day: 'numeric', month: 'short' })),
  d.watched?.length > 0 && h('span', {}, t('drops.codes.watchedFor', { channel: d.watched[0].channel, time: minutesText(d.watched[0].minutes) })),
  d.redeemed && !isOver(d) && button(t('drops.codes.unmark'), { kind: 'text', size: 'xs', 'aria-label': t('drops.codes.unmarkName', { name: d.name }), onclick: () => setRedeemed(d, false) }));
let gallery, filterBox;
function drawEarned() {
  const all = (data?.earned ?? []).filter((e) => !toPickUp(e)), games = Object.entries(groupBy(all.filter((d) => d.game), (d) => d.game)).sort((a, b) => b[1].length - a[1].length);
  if (!games.some(([g]) => g === filter.game)) filter.game = '';
  earnedBox.hidden = !data;
  // A filter only pays off with a row of drops; with many games the chips become a drop-down
  patch(filterBox, [all.length > 8 && games.length > 1, games.map(([g, l]) => [g, l.length]), filter.game], () => all.length > 8 && games.length > 1 && [
    all.length > 20 && searchField(t('drops.earned.search'), filter.text, (v) => { filter.text = v; drawEarned(); }),
    games.length > 7 ? select([['', t('drops.earned.allGames')], ...games.map(([g, l]) => [g, `${g} (${num(l.length)})`])], filter.game, (v) => { filter.game = v; drawEarned(); }, { 'aria-label': t('drops.earned.game') })
      : h('div', { class: 'chips', role: 'group', 'aria-label': t('drops.earned.filter') }, games.map(([g, l]) => chip(`${g} ${num(l.length)}`, { on: filter.game === g, onclick: () => { filter.game = filter.game === g ? '' : g; drawEarned(); [...filterBox.querySelectorAll('.chip')].find((c) => c.textContent.startsWith(g))?.focus(); } })))]);
  const word = filter.text.trim().toLowerCase(), found = all.filter((d) => (!filter.game || d.game === filter.game) && (!word || [d.name, d.game, d.campaign].some((x) => x?.toLowerCase().includes(word))));
  patch(gallery, [found, new Date().toDateString(), all.length], () => {
    if (!all.length) return empty('stars', t('drops.earned.empty.title'), t('drops.earned.empty.text'), null, 'clover4');
    if (!found.length) return h('p', { class: 'quiet' }, t('drops.earned.noMatch'));
    return Object.entries(groupBy(found, (d) => period(d.at))).map(([title, drops]) => h('section', { class: 'drop-period', vars: { '--n': drops.length } }, h('h3', {}, title), h('ul', {}, drops.map(tile))));
  });
}
function draw() {
  if (!nowBox) return;
  drawActive(); drawOpen(); drawGames(); drawLanguages(); drawSuggestions(); drawCodes(); drawEarned();
}

export default {
  icon: 'redeem',
  build({ part, rest }) {
    showAll = allSuggested = false; jumpWhenLoaded = data ? '' : part;
    nowBox = h('div', { class: 'stack' }); alsoBox = h('div', { class: 'stack' }); openBox = h('div', { class: 'drop-open' }); codesBox = h('div', { class: 'drop-codes' }); gallery = h('div', { class: 'drop-gallery' }); filterBox = h('div', { class: 'drop-filter' });
    earnedBox = section(t('drops.earned.title'), t('drops.earned.text'), [filterBox, gallery]);
    const middle = h('div', { class: 'drop-middle' }, openBox, hunter());
    track(openBox, drawOpen); jumpTo(part, rest);
    return [h('div', { class: 'drop-top' }, nowBox, alsoBox), middle, codesBox, earnedBox];
  },
  update() { draw(); if (Date.now() - loadedAt > 60000 || loadedRev !== S.rev) load(); },
};
