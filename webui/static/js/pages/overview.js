// Overview: the two slots, today's points, history and the list of channels.
import { h, api, patch, download, same } from '../dom.js';
import { t, rich, lang, num, signed, duration, ago, date, dayKey } from '../i18n.js';
import { S, dropProgress, loadedCount, watchedMinutes, now, channelInfo } from '../store.js';
import { sources, PERIODS, periodName, periods } from '../labels.js';
import { icon, button, iconButton, segmented, chip, tag, select, searchField, section, card, menu } from '../ui.js';
import { iconShape, shapePath, shapeOf, loader, wave } from '../shapes.js';
import { avatar, inDanger, streakCount } from '../avatar.js';
import { logo } from '../logo.js';
import { pref } from '../prefs.js';
import { sourceBar, sourceList, total, dailyBars, dataTable, tableToggle, patchTable } from '../charts.js';
import { channelSheet, channelHistory, loadError, pacer } from '../channel-sheet.js';
import { control } from '../app.js';

const BONUS = 15 * 60, CHUNK = 60; // seconds between two bonuses; this many channels enter the list at once
if (pref('zeitraum')) { pref('period', pref('period') || pref('zeitraum')); pref('zeitraum', ''); } // the name of earlier versions
/** What was chosen on the page and what was loaded last. Both survive a change of pages. */
const view = { days: '14', daysTable: false, history: { days: '7', table: false }, channel: '', period: PERIODS.includes(pref('period')) ? pref('period') : 'today', query: '', filter: 'all', sort: 'live', down: true, count: CHUNK };
const data = { daily: null, points: null }; // range and period say what the data belongs to; dailyFailed and pointsFailed that there is none for the choice
let el = {};

// --- The two slots ----------------------------------------------------------------
const REASONS = { streak: 'local_fire_department', drops: 'redeem', order: 'format_list_numbered', points: 'savings', subscribed: 'star' };
/** Why nobody is watched: state → icon, '' shows the loader. Texts are overview.rest.<state>. */
const REST = { loading: '', starting: '', stopping: '', login: 'key', error: 'error', paused: 'pause', offline: 'cloud_off', nobody: 'tv_off', choosing: '', rejected: 'key', new: 'live_tv' };
/** Moods of the little miner. With an uploaded logo the icons from above stay. */
const MOODS = { nobody: 'awake', paused: 'asleep' };
const calm = matchMedia('(prefers-reduced-motion: reduce)');
/** Turns the shape of one avatar into the shape of the next channel. */
function morph(face, from, to) {
  if (calm.matches || from === to) return;
  const numbers = (shape) => shapePath(shape).match(/[\d.]+/g).map(Number), a = numbers(from), b = numbers(to), paths = face.querySelectorAll(':scope > svg path'), start = performance.now();
  const step = (at) => {
    const k = Math.min(1, Math.max(0, at - start) / 650), f = k === 1 ? 1 : 1 - Math.exp(-6 * k) * Math.cos(7 * k), p = [];
    for (let i = 0; i < a.length; i += 2) p.push(`${(a[i] + (b[i] - a[i]) * f).toFixed(2)} ${(a[i + 1] + (b[i + 1] - a[i + 1]) * f).toFixed(2)}`);
    for (const x of paths) x.setAttribute('d', `M${p.join('L')}Z`);
    if (k < 1 && face.isConnected) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}
const write = (e, text) => { if (e.textContent !== text) e.textContent = text; };
/** One card. set(slot | null) only swaps what has changed; tick() runs every second. */
function slotCard() {
  const box = h('article', { class: 'ov-slot' });
  let slot, name, parts = {}, bonus = null;
  const taken = () => {
    const face = avatar(name, { size: 'xl' }), time = h('span'), bonusText = h('span', { class: 'ov-slot-bonus' }), bar = wave(0, { text: t('overview.slot.bonusBar') }), dropBar = wave(0, { text: t('overview.slot.dropBar'), moving: false });
    parts = { face, streak: h('span', { class: 'ov-slot-streak' }), title: h('p', { class: 'truncate' }), game: h('p', { class: 'truncate ov-slot-game' }), reason: h('div', { class: 'ov-slot-reason' }), drop: h('div', { class: 'ov-slot-drop' }), dropBar, dropText: h('span'), time, bonusText, bar };
    return [h('div', { class: 'ov-slot-head' }, face, h('div', { class: 'ov-slot-text' }, h('h2', {}, h('button', { type: 'button', class: 'ov-slot-name', title: t('overview.detailsOf', { name }), onclick: () => channelSheet(name) }, name), parts.streak), parts.title, parts.game, parts.reason)),
      h('div', { class: 'ov-slot-foot' }, parts.drop, h('div', { class: 'ov-slot-line' }, time, bonusText), bar)];
  };
  box.set = (next) => {
    const before = name, first = slot === undefined; slot = next; name = next?.name;
    const other = first || name !== before;
    if (other) {
      box.classList.toggle('is-free', !next); bonus = null; box.replaceChildren(...(next ? taken() : [free()]));
      if (!first) { box.classList.remove('changed'); void box.offsetWidth; box.classList.add('changed'); }
    }
    if (!next) return void write(box.querySelector('.ov-free p'), freeText());
    const { avatar: image, streak } = channelInfo(name) ?? {};
    parts.face.set({ image, streak }); if (other && before) morph(parts.face, shapeOf(before), shapeOf(name));
    patch(parts.streak, [streak], () => streakCount(streak));
    parts.title.textContent = next.title || t('overview.slot.noTitle'); parts.title.title = next.title ?? '';
    parts.game.textContent = [next.game, next.viewers != null && t('common.channel.viewers', { count: next.viewers })].filter(Boolean).join(' · ');
    patch(parts.reason, [next.reason, next.guest], () => {
      const known = REASONS[next.reason], why = tag(t(known ? `overview.reason.${next.reason}.name` : 'overview.watching'), 'quiet', known ?? 'visibility'); if (known) why.title = t(`overview.reason.${next.reason}.why`);
      const guest = next.guest && tag(t('common.channel.guest'), 'quiet', 'person'); if (guest) guest.title = t('common.channel.guestText');
      return [why, guest];
    });
    if (next.next_bonus_at) bonus = next.next_bonus_at; else if (bonus && now() - bonus > 300) bonus = null; // due means: it is being collected right now
    box.tick();
  };
  box.tick = () => {
    if (!slot) return;
    const minutes = watchedMinutes(slot), left = bonus ? bonus - now() : null;
    patch(parts.time, duration(minutes * 60), () => rich('overview.slot.watched', { time: h('span', {}, duration(minutes * 60)) }).map((x) => (typeof x === 'string' ? h('span', { class: 'ov-word' }, x) : x)));
    const [key, count] = left === null ? [minutes < 15 ? 'bonusFirst' : 'bonusEvery'] : left <= 0 ? ['bonusDue'] : left > 60 ? ['bonusMinutes', Math.ceil(left / 60)] : ['bonusSeconds', Math.ceil(left)];
    patch(parts.bonusText, [key, count], () => rich(`overview.slot.${key}`, { count: h('span', { class: 'tabular' }, count ?? '') }));
    parts.bar.set(left === null ? (minutes < 15 ? minutes / 15 : 0) : 1 - left / BONUS);
    const d = slot.drop, progress = d && dropProgress(d, slot); parts.drop.hidden = !d;
    if (!d) return;
    patch(parts.drop, [d.name, d.campaign, d.required, progress?.estimated], () => [icon('redeem', { filled: true }), h('div', { class: 'ov-slot-line' }, h('b', { class: 'truncate', title: d.campaign }, d.name), parts.dropText), progress ? parts.dropBar : h('p', { class: 'small' }, t('overview.slot.dropHidden'))]);
    write(parts.dropText, progress?.text ?? t('overview.slot.dropNeeds', { count: d.required })); if (progress) parts.dropBar.set(progress.share);
    parts.dropText.title = progress?.estimated ? t('overview.slot.dropEstimated') : '';
  };
  return box;
}
const free = () => h('div', { class: 'ov-free' }, iconShape('clover4', icon('live_tv')), h('div', {}, h('h2', {}, t('overview.free.title')), h('p')));
/** Channels that are live and not being watched right now */
const waiting = () => { const on = new Set((S.state.slots ?? []).map((s) => s.name)); return (S.state.streamers ?? []).filter((s) => s.online && !on.has(s.name)).length; };
/** Why the slot is free. If somebody is still waiting, it is only empty for a moment. */
const freeText = () => { const count = waiting(); return count ? t('overview.free.waiting', { count }) : t('overview.free.nobody'); };
let placed = [null, null];
function showSlots() {
  const st = S.state, box = el.slots, state = !S.saved.username ? 'new' : st.login_problem && st.status === 'running' && !st.slots?.length ? 'rejected' : st.status !== 'running' || st.slots?.length ? st.status : waiting() ? 'choosing' : 'nobody';
  if (state !== 'running') {
    placed = [null, null]; box.classList.add('resting');
    const known = state in REST ? state : 'offline', i = REST[known], title = t(`overview.rest.${known}.title`);
    const text = state === 'offline' ? (st.heartbeat ? t('overview.rest.offline.text', { ago: ago(st.heartbeat, now()) }) : '') : state === 'choosing' ? t('overview.rest.choosing.text', { count: waiting() }) : t(`overview.rest.${known}.text`);
    patch(box, [state, text], () => h('div', { class: 'ov-rest' }, MOODS[state] && !S.saved.appearance.logo ? logo({ size: 128, mood: MOODS[state] }) : i ? iconShape(state === 'new' ? 'sunny' : 'cookie9', icon(i, { filled: true })) : loader(title, 'l'),
      h('div', {}, h('h2', {}, title), h('p', {}, text), state === 'paused' && button(t('overview.rest.paused.action'), { icon: 'play_arrow', kind: 'filled', size: 'm', onclick: () => control('start', t('common.miner.starting')) }))));
    return;
  }
  // Every channel keeps its card as long as it is watched. That way only the one that changes moves.
  const here = (st.slots ?? []).slice(0, 2), names = here.map((s) => s.name);
  placed = placed.map((n) => (names.includes(n) ? n : null));
  for (const n of names) if (!placed.includes(n)) placed[placed.indexOf(null)] = n;
  if (box.dataset.key !== 'running') { box.dataset.key = 'running'; box.classList.remove('resting'); box.replaceChildren(slotCard(), slotCard()); }
  [...box.children].forEach((k, i) => k.set(here.find((s) => s.name === placed[i]) ?? null));
}

// --- Today ------------------------------------------------------------------------
const today = () => { const by = {}, day = data.daily?.days[data.daily.today]; for (const [k] of sources()) if (day?.[k]) by[k] = day[k]; return data.daily && by; };
/** Counts a large number up to its new value. */
function countTo(target, value) {
  const old = target.value; target.value = value;
  if (old === value) return;
  if (old === undefined || calm.matches) { target.textContent = signed(value); return; }
  const start = performance.now(), step = (at) => { if (target.value !== value) return; const k = Math.min(1, Math.max(0, at - start) / 600); target.textContent = signed(Math.round(old + (value - old) * (1 - (1 - k) ** 3))); if (k < 1) requestAnimationFrame(step); };
  requestAnimationFrame(step);
}
function showToday() {
  el.charts.hidden = el.channels.hidden = !S.state.streamers?.length && !Object.keys(data.daily?.days ?? {}).length; // brand new: there is nothing to show yet
  const by = today(), st = S.state, all = st.streamers ?? [], loaded = loadedCount(), live = all.filter((s) => s.online).length, sum = all.reduce((a, s) => a + s.points, 0);
  if (by) { countTo(el.number, total(by)); el.bar.set(by); el.breakdown.set(by); el.nothing.hidden = Object.keys(by).length > 0; } else el.number.textContent = '–';
  patch(el.facts, [st.status, sum, live, loaded, st.uptime_since && Math.floor((now() - st.uptime_since) / 60)], () => {
    const fact = (key, value) => h('div', { title: t(`overview.facts.${key}.hint`) }, h('dt', {}, t(`overview.facts.${key}.name`)), h('dd', {}, value));
    return [fact('total', loaded ? num(sum) : '–'),
      fact('live', loaded && st.status !== 'offline' ? rich('overview.facts.liveOf', { live: h('span', {}, num(live)), total: num(loaded) }).map((x) => (typeof x === 'string' ? h('small', {}, x) : x)) : '–'),
      fact('uptime', st.uptime_since && ['running', 'loading'].includes(st.status) ? duration(now() - st.uptime_since) : '–')];
  });
}

// --- Points per day -----------------------------------------------------------------
async function loadDaily() {
  const n = view.days; el.daily.classList.toggle('is-loading', Boolean(data.daily) && data.range !== n);
  try {
    const news = await api(`daily?days=${n}`); if (n !== view.days) return;
    if (data.range === n && !data.dailyFailed && same(news, data.daily)) return;
    Object.assign(data, { daily: news, range: n, dailyFailed: false }); showToday(); showDaily();
  } catch { if (n === view.days) { data.dailyFailed = data.range !== n; showDaily(); } } finally { if (n === view.days) el.daily.classList.remove('is-loading'); }
}
function showDaily() {
  const box = (key, content) => void patch(el.daily, key, () => h('div', { class: 'chart-empty' }, content())), busy = () => box('loading', () => loader(t('overview.daily.loading')));
  if (data.dailyFailed) { el.dailySum.textContent = ''; return box('failed', () => loadError(t('overview.daily.failed'), () => { data.dailyFailed = false; busy(); loadDaily(); })); }
  if (!data.daily) return busy();
  const end = data.daily.today && new Date(`${data.daily.today}T12:00`), n = Number(data.range);
  const days = end ? Array.from({ length: n }, (_, i) => { const d = new Date(end); d.setDate(d.getDate() - (n - 1 - i)); const by = data.daily.days[dayKey(d)]; return { date: d, by: by ?? {}, known: Boolean(by) }; }) : [];
  const known = days.filter((x) => x.known), kinds = sources().filter(([k]) => known.some((x) => x.by[k]?.[0])), sum = known.reduce((a, x) => a + total(x.by), 0);
  el.dailySum.textContent = kinds.length ? t('overview.daily.sum', { count: known.length, sum: signed(sum), average: signed(Math.round(sum / known.length)) }) : '';
  if (!kinds.length) return box('empty', () => h('p', { class: 'quiet' }, t('overview.daily.empty')));
  if (view.daysTable) return void patchTable(el.daily, ['table', data.daily, n], () => dataTable([t('overview.daily.day'), t('overview.daily.total'), ...kinds.map(([, name]) => name)], [...known].reverse().map((x) => [date(x.date, {}), signed(total(x.by)), ...kinds.map(([k]) => signed(x.by[k]?.[0] ?? 0))]), 1));
  patch(el.daily, ['bars', kinds.map(([k]) => k)], () => [el.dailyChart, h('ul', { class: 'chart-legend' }, kinds.map(([k, name, hint]) => h('li', { title: hint }, h('i', { class: `swatch src-${k}` }), name)))]);
  el.dailyChart.set({ days, kinds: kinds.map(([k]) => k) });
}
/** The channel in the history: the chosen one, otherwise the first one being watched, otherwise the one with most points. */
function showHistory() {
  const slots = S.state.slots ?? [], loaded = (S.state.streamers ?? []).slice(0, loadedCount()), names = new Set([...slots, ...loaded].map((s) => s.name));
  if (!names.size) return;
  if (!names.has(view.channel)) view.channel = (slots.find((s) => !s.guest) ?? [...loaded].sort((a, b) => b.points - a.points)[0] ?? slots[0]).name;
  const image = channelInfo(view.channel)?.avatar;
  if (el.picker.dataset.channel !== view.channel || !el.picker.contains(document.activeElement)) patch(el.picker, [view.channel, slots.map((s) => s.name), [...names], image], () => {
    const first = slots.map((s) => s.name), rest = [...names].filter((n) => !first.includes(n)).sort((a, b) => a.localeCompare(b));
    return [avatar(view.channel, { image }), select([...first, ...rest].map((n) => [n, n]), view.channel, (n) => { view.channel = n; showHistory(); el.picker.querySelector('select')?.focus(); }, { 'aria-label': t('overview.history.channel') }), iconButton('info', t('overview.history.details'), { onclick: () => channelSheet(view.channel) })];
  });
  el.picker.dataset.channel = view.channel; el.history.set(view.channel);
}

// --- Channels -----------------------------------------------------------------------
const FILTERS = { all: () => true, live: (s) => s.online, offline: (s) => s.loaded && !s.online, loading: (s) => !s.loaded, streak: (s) => s.flames > 0, danger: (s) => inDanger(s.flame) };
const RARE = ['loading', 'danger']; // filters that are only there while they have channels
const sortNames = () => ({ live: t('overview.channels.sort.live'), name: t('overview.channels.sort.name'), points: t('overview.channels.balance'), sum: t(`overview.channels.pointsIn.${view.period}`), flames: t('overview.channels.sort.flames'), ...Object.fromEntries(sources().map(([k, name]) => [k, name])) });
const rows = new Map(); // channel → finished row. Only changed ones are filled again, the avatar stays.
let found = [], layout = '';
async function loadPoints() {
  const period = view.period; el.list.classList.toggle('is-loading', Boolean(data.points) && data.period !== period);
  try { const news = await api(`points/${period}`); if (period !== view.period) return; Object.assign(data, { points: news, period, pointsFailed: false }); showChannels(); } catch { if (period === view.period) { data.pointsFailed = data.period !== period; showChannels(); } } finally { if (period === view.period) el.list.classList.remove('is-loading'); }
}
/** Choosing one of the streak filters puts the longest streaks first, leaving them goes back to the usual order. */
function filterBy(k) {
  const streaks = (x) => ['streak', 'danger'].includes(x);
  if (streaks(k) && !streaks(view.filter)) Object.assign(view, { sort: 'flames', down: true }); else if (!streaks(k) && streaks(view.filter) && view.sort === 'flames') Object.assign(view, { sort: 'live', down: true });
  view.filter = k; view.count = CHUNK; showChannels();
}
/** First click: largest first, second: the other way round, third: live ones first again. */
function sortBy(k) {
  const down = k !== 'name';
  if (view.sort !== k) Object.assign(view, { sort: k, down }); else if (view.down === down && k !== 'live') view.down = !down; else Object.assign(view, { sort: 'live', down: true });
  showChannels();
}
const quantity = (n, times) => (n || times ? [h('span', { class: n < 0 ? 'negative' : '' }, signed(n)), times > 0 && h('small', {}, t('common.chart.times', { count: times }))] : h('span', { class: 'cl-zero' }, '0'));
const isIgnored = (s) => S.draft.blacklist.includes(s.name);
const whereabouts = (s) => (isIgnored(s) ? t('overview.channels.ignored') : s.guest ? t('overview.channels.guest') : s.online ? [s.game, s.viewers != null && t('common.channel.viewers', { count: s.viewers })].filter(Boolean).join(' · ') || t('common.channel.live') : t(`common.channel.${s.loaded ? 'offline' : 'loading'}`));
/** Table, wide table with the stream title or list, whatever fits. */
const fitting = () => { const w = el.list.parentElement.clientWidth; return w >= 1240 ? 'wide' : w >= 960 ? 'table' : 'list'; };
function showChannels() {
  const loaded = loadedCount(), watched = new Set((S.state.slots ?? []).map((s) => s.name)), points = data.pointsFailed ? null : data.points;
  patch(el.problem, [data.pointsFailed], () => data.pointsFailed && loadError(t('common.channel.sourcesFailed'), () => { data.pointsFailed = false; loadPoints(); }));
  const own = S.state.streamers ?? [], names = new Set(own.map((s) => s.name)), guests = (points?.guests ?? []).filter((n) => !names.has(n)).map((name) => ({ name, online: false, ...channelInfo(name), points: null, guest: true }));
  // The sources become columns of the row, so the watch streak needs another name than the source "streak".
  const all = [...own, ...guests].map((s, i) => { const by = points?.rows[s.name] ?? {}, z = { ...s, by, known: Boolean(points), loaded: s.guest || i < loaded, watched: watched.has(s.name), flame: s.streak, flames: s.streak?.count ?? 0, sum: 0 }; for (const [k] of sources()) { z[k] = by[k]?.[0] ?? 0; z.sum += z[k]; } return z; });
  const size = (k) => all.filter(FILTERS[k]).length;
  if (RARE.includes(view.filter) && !size(view.filter)) return filterBy('all');
  for (const [k, c] of Object.entries(el.filters)) { const count = size(k); c.hidden = RARE.includes(k) && !count; c.setAttribute('aria-pressed', String(view.filter === k)); write(c.lastChild, t(`overview.channels.filter.${k}`, { count })); }
  const q = view.query.trim().toLowerCase(), live = (a, b) => b.online - a.online || b.loaded - a.loaded || b.sum - a.sum || b.points - a.points;
  const order = view.sort === 'live' ? live : view.sort === 'name' ? (a, b) => b.name.localeCompare(a.name) : (a, b) => b[view.sort] - a[view.sort] || live(a, b);
  found = all.filter((s) => FILTERS[view.filter](s) && s.name.includes(q)).sort(view.down ? order : (a, b) => order(b, a));
  el.since.textContent = points?.since && view.period !== 'today' ? t('overview.channels.since', { date: date(points.since, {}) }) : t('overview.channels.intro');
  el.csv.disabled = !found.length || !points; el.sort.title = t('overview.channels.sortedBy', { name: sortNames()[view.sort] });
  el.empty.hidden = found.length > 0; el.list.hidden = !found.length;
  if (!found.length) { el.empty.textContent = t(own.length ? 'overview.channels.noMatch' : 'overview.channels.empty'); el.more.hidden = true; return; }

  const next = fitting();
  if (next !== layout || !el.body?.isConnected) { layout = next; rows.clear(); el.list.className = `cl as-${layout}`; el.list.replaceChildren(...(layout === 'list' ? buildList() : buildTable())); }
  const whole = (k) => found.reduce((a, s) => a + s[k], 0), times = (k) => found.reduce((a, s) => a + (s.by[k]?.[1] ?? 0), 0), count = t('overview.channels.count', { count: found.length });
  patch(el.sums, [layout, view.period, count, Boolean(points), whole('points'), whole('sum'), sources().map(([k]) => [whole(k), times(k)])], () => (layout === 'list'
    ? [h('span', { class: 'content' }, h('span', { class: 'title' }, count)), h('span', { class: 'trailing' }, h('span', { class: 'cl-values' }, h('b', {}, t(`overview.channels.sumIn.${view.period}`, { points: points ? signed(whole('sum')) : '–' })), h('span', { class: 'quiet' }, t('overview.channels.inAccount', { points: whole('points') }))))]
    : [h('th', { scope: 'row' }, count), layout === 'wide' && h('td'), h('td', {}, num(whole('points'))), h('td', {}, points ? quantity(whole('sum')) : '–'), sources().map(([k]) => h('td', {}, points ? quantity(whole(k), times(k)) : '–'))]));
  if (el.head) for (const th of el.head.children) { const k = th.dataset.sort, on = k === view.sort; if (!k) continue; if (on) th.setAttribute('aria-sort', view.down ? 'descending' : 'ascending'); else th.removeAttribute('aria-sort'); th.classList.toggle('up', on && !view.down); if (k === 'sum') th.querySelector('span').textContent = periodName(view.period); }

  const focus = document.activeElement, lines = found.slice(0, view.count).map(rowFor);
  lines.forEach((r, i) => { if (el.body.children[i] !== r) el.body.insertBefore(r, el.body.children[i] ?? null); });
  while (el.body.children.length > lines.length) el.body.lastChild.remove();
  if (focus !== document.activeElement && focus?.isConnected && el.body.contains(focus)) focus.focus({ preventScroll: true });
  const rest = found.length - lines.length; el.more.hidden = rest <= 0; el.more.lastChild.textContent = t('overview.channels.more', { next: Math.min(CHUNK, rest), rest });
}
function buildTable() {
  const th = (k, name, title) => h('th', { scope: 'col', title, dataset: k ? { sort: k } : {} }, k ? h('button', { type: 'button', onclick: () => sortBy(k) }, icon('arrow_downward'), h('span', {}, name)) : name);
  el.head = h('tr', { class: 'cl-head' }, th('name', t('overview.channels.channel')), layout === 'wide' && th('', t('overview.channels.stream')), th('points', t('overview.channels.balance'), t('overview.channels.balanceHint')), th('sum', periodName(view.period), t('overview.channels.sumHint')), sources().map(([k, name, title]) => th(k, name, title)));
  el.sums = h('tr', { class: 'cl-sums' }); el.body = h('tbody', { onclick: (e) => { const r = e.target.closest('tr'); if (r && !e.target.closest('button') && !getSelection().toString()) channelSheet(r.dataset.name); } });
  return [h('table', {}, h('caption', { class: 'sr-only' }, t('overview.channels.caption')), h('thead', {}, el.head, el.sums), el.body)];
}
function buildList() {
  el.head = null; el.sums = h('div', { class: 'row cl-sums' }); el.body = h('div', { class: 'list' });
  return [el.sums, el.body];
}
function rowFor(s) {
  let z = rows.get(s.name);
  if (!z) {
    const open = () => channelSheet(s.name);
    z = layout === 'list' ? h('button', { type: 'button', class: 'row clickable', onclick: open }) : h('tr', { dataset: { name: s.name } });
    z.face = avatar(s.name); z.image = h('span', { class: 'cl-face' }, z.face); z.name = h('button', { type: 'button', class: 'cl-name', onclick: open }, s.name); rows.set(s.name, z); // stays, so that the focus finds its way back after closing the details
  }
  const stream = whereabouts(s); z.image.classList.toggle('live', s.online); z.face.set({ image: s.avatar, streak: s.flame });
  const key = JSON.stringify([stream, s.watched, s.loaded, s.known, s.points, s.by, s.flame, layout === 'wide' && s.title, view.period]);
  if (z.dataset.key === key) return z;
  z.dataset.key = key;
  const points = s.loaded && s.points !== null ? num(s.points) : '–', eye = s.watched && icon('visibility', { filled: true, class: 'cl-eye' }), streak = streakCount(s.flame);
  if (layout === 'list') {
    const text = s.online && !isIgnored(s) && !s.guest ? [t(s.watched ? 'overview.watching' : 'common.channel.live'), s.game].filter(Boolean).join(' · ') : stream;
    z.replaceChildren(...[h('span', { class: 'leading' }, z.image), h('span', { class: 'content' }, h('span', { class: 'title' }, h('span', { class: 'truncate' }, s.name), streak, eye), h('span', { class: 'text truncate' }, text)), h('span', { class: 'trailing' }, h('span', { class: 'cl-values' }, h('b', { class: s.sum < 0 ? 'negative' : s.sum ? '' : 'cl-zero' }, s.sum ? signed(s.sum) : s.known ? '0' : '–'), h('span', { class: 'quiet' }, points)))]);
  } else {
    const focused = z.name === document.activeElement;
    z.replaceChildren(h('td', {}, h('div', { class: 'cl-channel' }, z.image, h('div', {}, h('div', { class: 'cl-title' }, z.name, streak, eye), h('div', { class: 'quiet small truncate' }, s.watched ? `${t('overview.watching')} · ${stream}` : stream)))),
      ...(layout === 'wide' ? [h('td', { class: 'cl-stream' }, h('div', { class: 'truncate', title: s.title ?? '' }, s.online ? s.title ?? '' : ''))] : []),
      h('td', {}, points), h('td', { class: 'cl-strong' }, s.known ? quantity(s.sum) : '–'), ...sources().map(([k]) => h('td', {}, s.known ? quantity(s[k], s.by[k]?.[1]) : '–')));
    if (focused) z.name.focus({ preventScroll: true });
  }
  return z;
}
function csv() {
  const head = [t('overview.csv.channel'), t('overview.csv.live'), t('overview.csv.points'), periodName(view.period), ...sources().flatMap(([, name]) => [name, t('overview.csv.times', { name })])];
  const lines = found.map((s) => [s.name, t(s.online ? 'overview.csv.yes' : 'overview.csv.no'), s.points ?? '', s.sum, ...sources().flatMap(([k]) => [s[k], s.by[k]?.[1] ?? 0])]);
  download(t('overview.csv.file', { date: dayKey() }), `﻿${[head, ...lines].map((r) => r.join(lang() === 'de' ? ';' : ',')).join('\r\n')}`, 'text/csv'); // Excel expects another separator in German
}

// --- Page ---------------------------------------------------------------------------
const measured = new ResizeObserver(() => { if (el.list?.isConnected && fitting() !== layout) showChannels(); });
const reached = new IntersectionObserver((e) => { if (e.some((x) => x.isIntersecting)) showMore(); }, { rootMargin: '600px' });
function showMore() { if (found.length <= view.count) return; view.count += CHUNK; showChannels(); }
const balances = () => `${S.state.status}/${(S.state.streamers ?? []).reduce((a, s) => a + s.points, 0)}`;
let dailyDue, pointsDue, clock;

function build({ part }) {
  el = {}; layout = ''; rows.clear(); placed = [null, null]; measured.disconnect(); reached.disconnect(); clearInterval(clock);
  el.slots = h('section', { class: 'ov-slots', 'aria-label': t('overview.watching') });
  clock = setInterval(() => { if (!el.slots.isConnected) return clearInterval(clock); if (!document.hidden && S.state.status === 'running') for (const k of el.slots.children) k.tick?.(); }, 1000);
  if (!S.saved.username) return el.slots;

  el.number = h('p', { class: 'ov-number' }); el.bar = sourceBar(); el.breakdown = sourceList(); el.nothing = h('p', { class: 'quiet', hidden: true }, t('overview.today.nothing')); el.facts = h('dl', { class: 'ov-facts' });
  const stage = h('div', { class: 'ov-stage' }, el.slots, h('section', { class: 'ov-today', 'aria-label': t('common.period.today') }, h('div', { class: 'ov-today-head' }, h('h2', {}, t('common.period.today')), el.number), h('div', { class: 'ov-sources' }, el.bar, el.breakdown, el.nothing), el.facts));

  el.dailyChart = dailyBars(); el.daily = h('div', { class: 'chart-box' }); el.dailySum = h('p', { class: 'quiet' });
  el.picker = h('div', { class: 'ov-picker' }); el.history = channelHistory('', { ...view.history, onchange: (v) => { view.history = v; } });
  el.charts = h('div', { class: 'ov-charts' },
    section(t('common.chart.daily'), null, card([h('div', { class: 'ov-chart-head' }, el.dailySum), el.daily]), { id: 'daily', actions: [segmented(t('overview.daily.range'), ['7', '14', '30', '90'].map((n) => [n, t('overview.daily.days', { count: Number(n) })]), view.days, (v) => { view.days = v; loadDaily(); }), tableToggle(view.daysTable, (on) => { view.daysTable = on; showDaily(); })] }),
    section(t('common.chart.history'), null, card([h('div', { class: 'ov-chart-head' }, el.picker, el.history.summary), el.history.el]), { id: 'history', actions: el.history.actions }));

  el.since = h('p'); el.csv = iconButton('download', t('overview.csv.save'), { kind: 'tonal', onclick: csv });
  el.sort = iconButton('swap_vert', t('overview.channels.sort.action'), { kind: 'tonal', class: 'cl-sort', 'aria-haspopup': 'menu', onclick: () => menu(el.sort, Object.entries(sortNames()).map(([k, text]) => ({ text, icon: view.sort === k ? (k === 'live' ? 'check' : view.down ? 'arrow_downward' : 'arrow_upward') : 'sort', onclick: () => sortBy(k) }))) });
  el.filters = Object.fromEntries(Object.keys(FILTERS).map((k) => [k, chip('', { on: view.filter === k, onclick: () => filterBy(k) })]));
  el.list = h('div', { class: 'cl' }); el.problem = h('div', { class: 'cl-problem' }); el.empty = h('p', { class: 'cl-empty quiet', hidden: true }); el.more = button('', { class: 'cl-more', hidden: true, onclick: showMore });
  el.channels = section(t('common.nav.channels.title'), null, [
    h('div', { class: 'cl-bar' }, searchField(t('overview.channels.search'), view.query, (v) => { view.query = v; view.count = CHUNK; showChannels(); }), h('div', { class: 'chips', role: 'group', 'aria-label': t('overview.channels.filter.label') }, Object.values(el.filters)), h('div', { class: 'cl-buttons' }, el.sort, el.csv)),
    el.problem, h('div', { class: 'cl-frame' }, el.list, el.empty), el.more], { id: 'channels', actions: segmented(t('common.channel.sourcesPeriod'), periods(), view.period, (v) => { view.period = pref('period', v); loadPoints(); }, { class: 'cl-period' }) });
  el.channels.querySelector('.head').append(el.since);

  measured.observe(el.list.parentElement); reached.observe(el.more);
  dailyDue = pacer(balances); pointsDue = pacer(balances);
  if (part) setTimeout(() => document.getElementById(part)?.scrollIntoView({ block: 'start' }));
  showDaily();
  return [stage, el.charts, el.channels];
}
function update() {
  showSlots();
  if (!S.saved.username) return;
  showToday(); showHistory(); showChannels();
  if (dailyDue()) loadDaily(); if (pointsDue()) loadPoints(); el.history.update();
}
export default { icon: 'dashboard', build, update };
