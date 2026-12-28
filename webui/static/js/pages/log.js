// Log: running events as a timeline, newest on top. Follows live without moving what is being read.
import { h, api, download, patch } from '../dom.js';
import { date, dateTime, dayKey, lang, locale, num, t, time } from '../i18n.js';
import { S } from '../store.js';
import { LOG_KINDS, say } from '../labels.js';
import { icon, button, iconButton, chip, searchField, empty, notice } from '../ui.js';
import { iconShape, loader } from '../shapes.js';
import { avatar } from '../avatar.js';

const KEEP = 3000, STEP = 80, PAUSE = 30 * 60; // entries in memory; per loading step; longest gap within a combined entry
/** Everything stays when the page is left, afterwards only news are added. until: last entry that is shown. */
const L = { entries: [], last: 0, until: 0, kind: 'main', search: '', open: new Set(), limit: STEP, loaded: false, failed: false, busy: false, lang: null };

// --- Understanding entries ------------------------------------------------------
const CHANNEL = [
  /username=(\w+),/, /(?:^|: |→ |for |from )(\w+) \([\d.]+[kMB]? points\)/, /^\S+ at #?(\w+) wrote: /,
  /^Drop hunter: watching (\w+) for /, /^Drop hunter: (\w+) (?:is offline|now streams|does not take)/, /^Drop hunter: .*(?:playback of| minutes on) (\w+), /s,
  /^(\w+): Twitch does not hand out/, /^Stream playback of (\w+) recovered/, /^Streak of (\w+) /, /^Channel (?:removed|active again): (\w+)$/, /^Channel renamed: \w+ is now (\w+)$/,
];
const channelOf = (msg) => { for (const re of CHANNEL) { const m = re.exec(msg); if (m) return m[1]; } return null; };
/** Event → [color, icon, shape]. Only the highlights get a shape, everything else stays a small circle. */
const EVENTS = {
  GAIN_FOR_WATCH: ['watch', 'visibility'], GAIN_FOR_CLAIM: ['claim', 'toll'], BONUS_CLAIM: ['claim', 'toll'], MOMENT_CLAIM: ['claim', 'auto_awesome', 'flower'],
  GAIN_FOR_WATCH_STREAK: ['streak', 'local_fire_department', 'sunny'], GAIN_FOR_RAID: ['raid', 'groups'], JOIN_RAID: ['raid', 'groups'],
  BET_WIN: ['good', 'emoji_events', 'cookie9'], BET_LOSE: ['bets', 'casino'], BET_REFUND: ['bets', 'undo'], BET_FAILED: ['error', 'casino'],
  DROP_CLAIM: ['drop', 'redeem', 'clover4'], DROP_STATUS: ['drop', 'redeem'], CHAT_MENTION: ['chat', 'alternate_email', 'cookie4'], STREAMER_ONLINE: ['live', 'sensors'], STREAMER_OFFLINE: ['quiet', 'tv_off'],
  HEALTH_PROBLEM: ['error', 'warning', 'cookie4'], HEALTH_OK: ['good', 'verified', 'cookie9'],
};
/** Lines without an event, the first match counts. Older logs still hold the German lines of earlier versions. */
const LINES = [
  [/^(BET|Bet won't)|Reason: (PREDICTION|REFUND)\.$/, 'bets', 'casino'],
  [/^Drop hunter: watching/, 'drop', 'visibility'], [/^Drop hunter: .*pausing for/s, 'drop', 'pause'], [/^Drop hunter: .*(looking for|trying) another channel$/s, 'drop', 'search'],
  [/^(Watch-time drop found|Watchtime-Drop gefunden)/, 'drop', 'redeem'], [/\b([Ii]mages?|Bilder)\b/, 'quiet', 'image'], [/^(Drops?|Reward)\b/, 'quiet', 'redeem'],
  [/^Streak of \S+ saved/, 'streak', 'local_fire_department', 'sunny'], [/^Streaks?\b/, 'quiet', 'local_fire_department'],
  [/^Connection to Twitch dropped/, 'quiet', 'sync'], [/^Connection to Twitch|WebSocket|GQLOperations/, 'quiet', 'cloud_off'],
  [/^Twitch rejects the login|enter this code/, 'quiet', 'key'], [/: (message not sent|Nachricht nicht verschickt)/, 'quiet', 'notifications'],
  [/^(New channel|Neuer Kanal|Channel active again|Kanal wieder aktiv): /, 'quiet', 'add'], [/^(Channel removed|Kanal entfernt): /, 'quiet', 'close'], [/^(Channel renamed|Kanal umbenannt): /, 'quiet', 'edit'], [/^(Channel|Kanal) \S+ (does not exist|gibt es nicht)/, 'quiet', 'block'],
  [/^(Channel sync|Kanal-Sync|No channels yet|Follow|Load(ing data for)? \d)/, 'quiet', 'live_tv'], [/does not hand out the stream/, 'quiet', 'tv_off'], [/^Stream playback/, 'quiet', 'play_arrow'],
  [/^Start session/, 'good', 'play_arrow'], [/^CTRL\+C/, 'quiet', 'stop'], [/ IRC Chat/, 'quiet', 'chat'], [/^(New settings|Neue Einstellungen)/, 'quiet', 'tune'],
];
function lookOf(e) {
  if (EVENTS[e.event]) return EVENTS[e.event];
  const line = LINES.find(([re]) => re.test(e.msg) || re.test(e.event ?? '')), tone = /ERROR|CRITICAL/.test(e.level) ? 'error' : e.level === 'WARNING' ? 'warning' : null;
  return [tone ?? line?.[1] ?? 'quiet', line?.[2] ?? tone ?? 'info'];
}
/** These lines explain the one before (stake, reason, progress of a drop) and therefore stand with it. */
const CONTINUES = /^(Place \S+ channel points on|Bet won't be placed|Skip settings|Campaign: |Drop: |\|)/;
const COMBINE = { GAIN_FOR_WATCH: 'watch', GAIN_FOR_CLAIM: 'claim', BONUS_CLAIM: 'claim' };
const capital = (text) => text.charAt(0).toLocaleUpperCase(locale()) + text.slice(1);
function read(e) {
  const channel = channelOf(e.msg); let whole; try { whole = say(e); } catch { whole = e.msg; }
  whole = whole.replace(/: (.+) \(\1\)$/, ': $1'); // drop and benefit often have the same name
  return { id: e.id, at: e.t, e, channel, text: capital(channel && whole.startsWith(channel) ? whole.slice(channel.length).replace(/^:? /, '') : whole),
    points: Number(/^\+(\d+) /.exec(e.msg)?.[1] ?? 0), combine: COMBINE[e.event], day: dayKey(new Date(e.t * 1000)), find: `${whole}\n${e.msg}`.toLowerCase() };
}
const matching = (all = true) => {
  const q = L.search.trim().toLowerCase(), belongs = LOG_KINDS[L.kind];
  return L.entries.filter((x) => (all || x.id <= L.until) && belongs(x.e) && (!q || x.find.includes(q)));
};
let groups, groupsFor;
/** What is to be shown right now, combined. Keeps the result, because loading more does not change it. */
function current() {
  const key = [L.last, L.until, L.kind, L.search, L.lang].join('|');
  if (key !== groupsFor) { groupsFor = key; const entries = matching(false); groups = combine(entries); groups.total = entries.length; groups.first = entries[0]?.at; }
  return groups;
}
/** Combines, newest first: the same points of the same channel, and lines that belong together. */
function combine(entries) {
  const out = [], running = new Map(); let before;
  const open = (x) => { const g = { id: x.id, x, day: x.day, entries: [], below: [], from: x.at }; out.push(g); return g; };
  for (const x of entries) {
    let g;
    if (x.combine) {
      const key = `${x.channel}|${x.combine}`; g = running.get(key);
      if (!g || g.day !== x.day || x.at - g.at > PAUSE) { g = open(x); running.set(key, g); }
    } else if (before && !before.x.combine && CONTINUES.test(x.e.msg) && x.at - before.at < 5 && x.e.event?.slice(0, 4) === before.x.e.event?.slice(0, 4)) {
      g = before; g.below.push(x.text);
    } else if (before?.x.channel === x.channel && /^Skip betting/.test(x.e.msg) && /^Going to complete/.test(before.x.e.msg)) {
      g = before; g.x = x; // "deciding the bet now" and "skipped" right after it are one thing
    } else {
      if (x.channel) for (const kind of ['watch', 'claim']) running.delete(`${x.channel}|${kind}`); // what happens in between separates
      g = open(x);
    }
    g.entries.push(x); g.at = x.at; before = g;
  }
  return out.sort((a, b) => b.at - a.at || b.id - a.id);
}

// --- Drawing the timeline ---------------------------------------------------------
const clock = (at) => time(at * 1000);
/** Days between then and today: 0 today, 1 yesterday */
const daysAgo = (at) => Math.round((new Date().setHours(0, 0, 0, 0) - new Date(at * 1000).setHours(0, 0, 0, 0)) / 86400000);
const dayName = (at) => [t('log.day.today'), t('log.day.yesterday')][daysAgo(at)] ?? capital(date(at * 1000, { weekday: 'long', day: 'numeric', month: 'long' }));
let images, imagesFor;
/** Hash of the channel picture. Guests of the drop hunter only appear in the slots. */
function imageOf(name) {
  if (imagesFor !== S.state) { imagesFor = S.state; images = new Map([...(S.state.slots ?? []), ...(S.state.streamers ?? [])].map((s) => [s.name, s.avatar])); }
  return images.get(name);
}
/** If this changes, the entry is built again. */
const stampOf = (g) => `${g.entries.length}|${g.x.channel ? imageOf(g.x.channel) : ''}|${L.open.has(g.id) && L.search === g.x.channel}`;
function entry(g) {
  const { x, entries } = g, gains = entries.filter((y) => y.points), many = x.combine && gains.length > 1;
  const head = many ? t(`log.combined.${x.combine}`, { count: gains.length, points: gains.reduce((sum, y) => sum + y.points, 0) }) : (x.combine && gains[0] || x).text;
  const [color, i, shape] = lookOf(x.e), box = h('div', { class: 'log-more' }), since = () => h('span', { class: 'quiet log-since' }, t('log.combined.since', { time: clock(g.from) }));
  const el = h('details', { class: `log-entry ev-${color}`, dataset: { id: g.id, stamp: stampOf(g) }, open: L.open.has(g.id) },
    h('summary', {}, h('time', { dateTime: new Date(g.at * 1000).toISOString() }, clock(g.at)), h('span', { class: `log-dot ${shape ? 'big' : ''}` }, shape ? iconShape(shape, icon(i, { filled: true })) : icon(i, { filled: true })),
      h('span', { class: 'log-what' }, h('span', { class: 'log-head' }, head), many && since(), g.below.map((text) => h('span', { class: 'quiet' }, text))),
      h('span', { class: 'log-who' }, x.channel && [avatar(x.channel, { image: imageOf(x.channel) }), h('span', { class: 'truncate' }, x.channel), many && since()]), icon('expand_more', { class: 'arrow' })), box);
  const fill = () => {
    if (!box.firstChild) box.append(...[h('p', { class: 'quiet' }, entries.length > 1 ? t('log.original.many') : t('log.original.one', { level: t(`log.original.level.${x.e.level}`) })),
      h('ol', {}, [...entries].reverse().map((y) => h('li', {}, h('time', {}, time(y.at * 1000, { timeStyle: 'medium' })), h('span', {}, y.e.msg)))),
      x.channel && L.search !== x.channel && button(t('log.only', { channel: x.channel }), { icon: 'filter_list', onclick: () => { UI.input.value = L.search = x.channel; restart(); } })].filter(Boolean));
  };
  if (el.open) fill();
  el.addEventListener('toggle', () => { if (el.open) { fill(); L.open.add(g.id); } else L.open.delete(g.id); });
  return el;
}
/** Gives box exactly these children without touching the ones already in place. */
function arrange(box, children) {
  children.forEach((el, i) => { if (box.children[i] !== el) box.insertBefore(el, box.children[i] ?? null); });
  while (box.children.length > children.length) box.lastChild.remove();
}
/** "1.204 entries since yesterday, 14:05" */
function countText(count, at) {
  if (!count) return t('log.count.none');
  const params = { count, time: clock(at), date: date(at * 1000) }, days = daysAgo(at);
  return days === 0 ? t('log.count.today', params) : days === 1 ? t('log.count.yesterday', params) : t('log.count.date', params);
}
let UI = {}, watcher;
function draw(live = false) {
  if (!L.loaded) return patch(UI.timeline, L.failed, () => (L.failed ? notice(t('log.unreachable'), { tone: 'warning' }) : h('div', { class: 'empty' }, loader(t('log.loading')))));
  if (UI.timeline.dataset.key) { delete UI.timeline.dataset.key; UI.timeline.replaceChildren(); }
  const all = current(), days = new Map(), present = new Map([...UI.timeline.querySelectorAll('.log-entry')].map((el) => [Number(el.dataset.id), el]));
  const focus = document.activeElement?.closest?.('.log-entry')?.dataset.id;
  for (const g of all.slice(0, L.limit)) {
    let el = present.get(g.id);
    if (el?.dataset.stamp !== stampOf(g)) { el = entry(g); if (live) el.classList.add('fresh'); }
    if (!days.has(g.day)) days.set(g.day, []);
    days.get(g.day).push([g, el]);
  }
  arrange(UI.timeline, [...days].map(([day, items]) => {
    const el = [...UI.timeline.children].find((s) => s.dataset.day === day) ?? h('section', { class: 'log-day', dataset: { day } }, h('h2'), h('div'));
    el.firstChild.textContent = dayName(items[0][0].at); arrange(el.lastChild, items.map((x) => x[1])); return el;
  }));
  if (focus && !document.activeElement?.closest?.('.log-entry')) UI.timeline.querySelector(`[data-id="${focus}"] > summary`)?.focus({ preventScroll: true });
  const complete = all.length <= L.limit, kind = t(`log.kind.${L.kind}`);
  patch(UI.end, [complete, all.length > 0, L.kind, L.search, L.entries.length > 0], () => (!complete ? loader(t('log.older'), 's') : all.length ? h('p', { class: 'quiet' }, t(S.saved.logger.save ? 'log.endFiles' : 'log.end'))
    : L.entries.length ? empty('search', t('log.nothing.title'), L.search ? t('log.nothing.search', { search: L.search, kind }) : t('log.nothing.kind', { kind }), button(t('log.nothing.action'), { onclick: () => { L.kind = 'all'; UI.input.value = L.search = ''; restart(); } }))
      : empty('receipt_long', t('log.empty.title'), t('log.empty.text'))));
  watcher.unobserve(UI.end); watcher.observe(UI.end); // reports again even if the end has stayed visible
  UI.count.textContent = countText(all.total, all.first);
  UI.save.disabled = !all.total;
}
/** After changing the filter or the search: start at the top and take along everything that was waiting. */
function restart() {
  L.until = L.last; L.limit = STEP; for (const [k, el] of UI.chips) el.setAttribute('aria-pressed', String(k === L.kind));
  draw(); showWaiting();
  if (UI.start.getBoundingClientRect().top < 0) scrollTo(0, 0);
}
const isReading = () => UI.start.getBoundingClientRect().top < 0 || (getSelection()?.type === 'Range' && UI.timeline.contains(getSelection().anchorNode));
function showWaiting() {
  const count = L.last > L.until ? matching().filter((x) => x.id > L.until).length : 0;
  UI.fresh.hidden = !count; UI.fresh.lastChild.textContent = t('log.fresh.short', { count }); UI.fresh.setAttribute('aria-label', t('log.fresh.label', { count }));
}
function advance() { // show what is new, unless somebody is reading further down
  if (L.last > L.until && !isReading()) { const first = !L.until; L.until = L.last; draw(!first); }
  showWaiting();
}
async function fetchNew() {
  if (L.busy) return;
  L.busy = true;
  try {
    const news = (await api(`events?after=${L.last}`)).filter((e) => e.id > L.last).map(read), before = L.loaded;
    L.loaded = true; L.failed = false;
    if (news.length) { L.entries = [...L.entries, ...news].slice(-KEEP); L.last = news.at(-1).id; }
    if (!UI.timeline?.isConnected) return;
    if (!before) { L.until = L.last; draw(); } else if (news.length) advance();
  } catch (e) { if (e.status !== 401 && !L.loaded) { L.failed = true; if (UI.timeline?.isConnected) draw(); } } finally { L.busy = false; }
}
const saveFile = () => download(t('log.download.file', { date: dayKey() }), matching().map(({ e }) => `${dateTime(e.t * 1000, { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit' })}  ${e.level}  ${e.msg}`).join('\n'), 'text/plain');

export default {
  icon: 'receipt_long',
  build: ({ part }) => {
    if (LOG_KINDS[part]) L.kind = part; // e.g. #log/drops
    if (L.lang !== lang()) { L.lang = lang(); L.entries = L.entries.map((x) => read(x.e)); } // the texts are in the language they were read in
    L.until = L.last; L.limit = STEP;
    let timer;
    const search = searchField(t('log.search'), L.search, (v) => { L.search = v; clearTimeout(timer); timer = setTimeout(restart, 120); });
    const chips = Object.keys(LOG_KINDS).map((k) => [k, chip(t(`log.kind.${k}`), { on: k === L.kind, onclick: () => { L.kind = k; restart(); } })]);
    const fresh = button('', { icon: 'arrow_upward', kind: 'filled', hidden: true, onclick: () => { L.until = L.last; draw(true); showWaiting(); scrollTo({ top: 0, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }); } });
    UI = { input: search.querySelector('input'), chips, fresh, count: h('p', { class: 'quiet' }), save: iconButton('download', t('log.download.label'), { kind: 'tonal', onclick: saveFile }), start: h('div', { class: 'log-start' }), timeline: h('div', { class: 'log-timeline' }), end: h('div', { class: 'log-end' }) };
    watcher?.disconnect();
    watcher = new IntersectionObserver((hits) => { for (const hit of hits) {
      if (!hit.isIntersecting || !UI.timeline.isConnected) continue;
      if (hit.target === UI.start) advance(); else if (L.loaded && current().length > L.limit) { L.limit += STEP; draw(); }
    } }, { rootMargin: '0px 0px 1200px 0px' });
    watcher.observe(UI.start); draw();
    const twelve = new Intl.DateTimeFormat(locale(), { hour: 'numeric' }).resolvedOptions().hour12; // times with AM and PM need more room
    return h('div', { class: `log ${twelve ? 'twelve' : ''}` }, h('div', { class: 'log-tools' }, h('div', { class: 'log-search' }, search, UI.save), h('div', { class: 'chips', role: 'group', 'aria-label': t('log.filter') }, chips.map((c) => c[1])), UI.count),
      h('div', { class: 'log-body' }, UI.start, h('div', { class: 'log-fresh' }, fresh), UI.timeline, UI.end));
  },
  update: fetchNew,
};
