// Details of a channel as a sheet, and the points history of a channel. Any page can open the sheet: channelSheet(name).
import { h, api, patch } from './dom.js';
import { dateTime, duration, num, signed, t } from './i18n.js';
import { S, on, now, channelInfo, customizeChannel, findChannel, ignoreChannel, unignoreChannel, watchedMinutes } from './store.js';
import { periods, pointsIn, reasonName } from './labels.js';
import { button, segmented, tag, sheet, toast, notice } from './ui.js';
import { loader } from './shapes.js';
import { avatar, inDanger, streakText } from './avatar.js';
import { sourceBar, sourceList, total, historyLine, dataTable, patchTable, tableToggle, visibleMarks, markFilter, markText, originOf } from './charts.js';

/** Notice for something that could not be loaded at all. If only an update fails, the old numbers quietly stay. */
export const loadError = (text, again) => notice(text, { tone: 'error', action: button(t('common.action.retry'), { kind: 'text', onclick: again }) });

/** Tells with every new state whether to load again: twice after each change, because the diary and the history are written a few seconds
 *  after the balance, otherwise once a minute. signature() returns whatever may change. */
export function pacer(signature) {
  let before, again = false, last = 0;
  return () => {
    const s = signature(), at = Date.now(), fresh = s !== before;
    if (!fresh && !again && at - last < 60000) return false;
    before = s; again = fresh; last = at; return true;
  };
}

let remembered = {}; // the history shown last, so that nothing has to load when coming back
/**
 * Points history of a channel with period and table. Returns { el, actions, summary, set(name), update() }.
 * Call update() with every new state, it only loads when needed.
 */
export function channelHistory(name, { days = '7', table = false, onchange } = {}) {
  const line = historyLine(), summary = h('p', { class: 'quiet' }), box = h('div', { class: 'chart-box' });
  let data = null, shown = '', request = 0, failed = false;
  const due = pacer(() => `${name}/${findChannel(name)?.points}`), key = () => `${name}/${days}`;
  const message = (text) => h('div', { class: 'chart-empty' }, h('p', { class: 'quiet' }, text));
  const draw = () => {
    if (!name) return void patch(box, 'nobody', () => message(t('common.history.waiting')));
    if (failed) { summary.textContent = ''; return void patch(box, 'failed', () => h('div', { class: 'chart-empty' }, loadError(t('common.history.failed'), () => { failed = false; data = null; shown = ''; draw(); load(); }))); }
    if (!data) return void patch(box, 'loading', () => h('div', { class: 'chart-empty' }, loader(t('common.history.loading'))));
    const { points } = data, marks = visibleMarks(data.marks);
    summary.textContent = points.length > 1 ? t(`common.history.${{ 1: 'changeDay', 7: 'changeWeek', 30: 'changeMonth', 365: 'changeYear' }[days]}`, { change: signed(points.at(-1).y - points[0].y) }) : '';
    if (points.length < 2) return void patch(box, 'empty', () => message(t('common.history.tooFew')));
    if (table) return void patchTable(box, ['table', points, marks], () => {
      const all = [...points.map((p) => [p.x, originOf(p).map(([, name, n]) => `${name} ${signed(n)}`).join(', ') || reasonName(p.z), num(p.y)]), ...marks.filter((m) => ['win', 'lose', 'bet'].includes(m.kind)).map((m) => [m.x, markText(m), ''])].sort((a, b) => b[0] - a[0]);
      return dataTable([t('common.chart.column.time'), t('common.chart.column.reason'), t('common.chart.column.points')], all.slice(0, 500).map(([x, ...rest]) => [dateTime(x, { dateStyle: 'short', timeStyle: 'short' }), ...rest]), 2);
    });
    patch(box, ['line', [...new Set(data.marks.map((m) => m.kind))].sort()], () => [line, data.marks.length > 0 && markFilter(data.marks, draw)]);
    line.set({ points, marks, until: now() * 1000 });
  };
  const load = async () => {
    const nr = ++request, wanted = key(); box.classList.toggle('is-loading', wanted !== shown && Boolean(data));
    try {
      const news = await api(`history/${encodeURIComponent(name)}?days=${days}`); if (nr !== request) return;
      data = { points: news.points, marks: news.marks ?? [] }; shown = wanted; remembered = { shown, data }; failed = false; draw();
    } catch { if (nr === request) { failed = shown !== wanted; draw(); } } finally { if (nr === request) box.classList.remove('is-loading'); }
  };
  const begin = () => { if (name) due(); if (!data && remembered.shown === key()) ({ shown, data } = remembered); if (!data || shown === key()) draw(); if (name) load(); };
  begin();
  return {
    el: box, summary, set(other) { if (other === name) return; name = other; begin(); },
    actions: [segmented(t('common.history.period'), [['1', t('common.history.day')], ['7', t('common.history.week')], ['30', t('common.history.month')], ['365', t('common.history.year')]], days, (v) => { days = v; onchange?.({ days, table }); load(); }), tableToggle(table, (v) => { table = v; onchange?.({ days, table }); draw(); })],
    update() { if (name && due()) load(); },
  };
}

/** Opens the details of a channel. */
export function channelSheet(name) {
  let period = 'today', points = null, loaded = '', failed = false; // loaded: the period `points` belongs to
  const due = pacer(() => findChannel(name)?.points);
  const face = avatar(name, { size: 'l' }), who = h('div', { class: 'cs-who' }), balance = h('p', { class: 'cs-balance' }), actions = h('div', { class: 'cs-actions' }), sum = h('p', { class: 'cs-sum' }), info = h('div'), problem = h('div');
  const bar = sourceBar(), breakdown = sourceList({ counts: true }), history = channelHistory(name);
  const load = async () => {
    const wanted = period;
    try { const news = await api(`points/${wanted}`); if (wanted !== period) return; points = news.rows[name] ?? {}; loaded = wanted; failed = false; showPoints(); } catch { if (wanted !== period) return; failed = loaded !== wanted; if (failed) points = null; showPoints(); }
  };
  const showPoints = () => {
    patch(problem, [failed], () => failed && loadError(t('common.channel.sourcesFailed'), () => { failed = false; showPoints(); load(); }));
    bar.set(points); bar.hidden = failed; breakdown.set(points);
    sum.replaceChildren(h('b', {}, points ? signed(total(points)) : '–'), h('span', { class: 'quiet' }, ` ${pointsIn(period)}`));
  };
  const show = () => {
    const s = channelInfo(name), slot = S.state.status === 'running' && S.state.slots?.find((p) => p.name === name), watching = Boolean(slot), watched = slot && duration(watchedMinutes(slot) * 60), loading = S.state.status === 'loading' && s && !s.online && !s.points;
    face.set({ image: s?.avatar, streak: s?.streak });
    patch(who, [s?.online, s?.title, s?.game, s?.viewers, watched, loading, !s, s?.guest, s?.streak], () => [
      h('div', { class: 'chips' }, s?.online ? tag(t('common.channel.live'), 'live', 'sensors') : tag(t(`common.channel.${!s ? 'unknown' : loading ? 'loading' : 'offline'}`)), watching && tag(t('common.channel.watchingFor', { time: watched }), 'primary', 'visibility'), s?.guest && tag(t('common.channel.guest'), 'quiet', 'person')),
      s?.online && s.title && h('p', {}, s.title), s?.online && h('p', { class: 'quiet' }, [s.game, s.viewers != null && t('common.channel.viewers', { count: s.viewers })].filter(Boolean).join(' · ')),
      s?.streak?.count > 0 && h('p', { class: inDanger(s.streak) ? 'negative' : 'quiet' }, streakText(s.streak)),
      s?.guest && h('p', { class: 'quiet' }, t('common.channel.guestText')), !s && h('p', { class: 'quiet' }, t('common.channel.unknownText'))]);
    balance.hidden = !s || Boolean(s.guest); balance.replaceChildren(h('b', {}, s?.points != null && !loading ? num(s.points) : '–'), h('span', { class: 'quiet' }, ` ${t('common.channel.balance')}`));
    const ignored = S.draft.blacklist.includes(name);
    patch(actions, [ignored, s?.guest], () => [
      button(t('common.channel.openTwitch'), { icon: 'open_in_new', href: `https://www.twitch.tv/${encodeURIComponent(name)}`, target: '_blank', rel: 'noreferrer' }),
      s?.guest ? button(t('common.channel.favorite'), { icon: 'star', title: t('common.channel.favoriteHint'), onclick: () => { close(); customizeChannel(name); } }) : button(t('common.channel.customize'), { icon: 'tune', title: t('common.channel.customizeHint'), onclick: () => { close(); customizeChannel(name); } }),
      ignored ? button(t('common.channel.unignore'), { icon: 'undo', kind: 'outlined', onclick: () => { unignoreChannel(name); close(); toast(t('common.channel.unignoredNow', { name })); } })
        : !s?.guest && button(t('common.channel.ignore'), { icon: 'block', kind: 'outlined', title: t('common.channel.ignoreHint'), onclick: () => { ignoreChannel(name); close(); toast(t('common.channel.ignoredNow', { name })); } })]);
    patch(info, [ignored], () => ignored && notice(t('common.channel.ignored')));
    if (due()) load(); history.update();
  };
  const { box, close } = sheet(name, () => [
    h('div', { class: 'cs-head' }, face, who), info, balance, actions,
    h('section', { class: 'cs-part' }, h('h3', {}, t('common.channel.sources')), segmented(t('common.channel.sourcesPeriod'), periods(), period, (v) => { period = v; load(); }, { class: 'fill' }), sum, problem, bar, breakdown),
    h('section', { class: 'cs-part' }, h('div', { class: 'cs-row' }, h('h3', {}, t('common.chart.history')), history.summary), h('div', { class: 'cs-row' }, history.actions), history.el),
  ], { class: 'channel-sheet', onclose: () => off.forEach((fn) => fn()) });
  const off = [on('state', show), on('draft', show)];
  showPoints(); show();
  return box;
}
