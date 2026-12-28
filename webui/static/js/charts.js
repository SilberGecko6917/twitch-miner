// Charts: points per day (stacked bars), history of a channel (line with marks) and the bar of sources. Looks: css/charts.css.
// All of them follow with .set(data) without being built again: focus, tooltip and the chosen spot survive.
import { h, svg, patch } from './dom.js';
import { date, dateTime, num, signed, t, time } from './i18n.js';
import { SOURCES, sources, reasonName } from './labels.js';
import { icon, iconButton } from './ui.js';
import { pref } from './prefs.js';

export const total = (by) => Object.values(by ?? {}).reduce((a, v) => a + v[0], 0);
const amount = (n) => h('span', { class: n < 0 ? 'negative' : '' }, signed(n));

// --- Sources of points ----------------------------------------------------------
/** One connected bar: every part is a source, its name is inside if it fits. Losses are only in the list below.
 *  .set({ watch: [points, times], … }) moves the parts. */
export function sourceBar() {
  const parts = Object.fromEntries(sources().map(([k, name]) => [k, h('span', { class: `source-part src-${k}`, hidden: true }, h('i'), h('span', {}, name))]));
  const el = h('div', { class: 'source-bar', role: 'img' }, Object.values(parts));
  el.set = (by) => {
    for (const k of SOURCES) { const n = Math.max(0, by?.[k]?.[0] ?? 0); parts[k].hidden = !n; parts[k].style.flexGrow = n; }
    const texts = sources().filter(([k]) => by?.[k]?.[0]).map(([k, name]) => `${name} ${signed(by[k][0])}`);
    el.classList.toggle('is-empty', !SOURCES.some((k) => by?.[k]?.[0] > 0)); el.setAttribute('aria-label', texts.length ? t('common.chart.sources', { list: texts.join(', ') }) : t('common.chart.noSources'));
  };
  return el;
}
/** List for the bar: color, name, points. With counts also how often. */
export function sourceList({ counts = false } = {}) {
  const el = h('ul', { class: `source-list ${counts ? 'with-counts' : ''}` });
  el.set = (by) => patch(el, by ?? {}, () => sources().filter(([k]) => by?.[k]?.[0] || (counts && by?.[k]?.[1])).map(([k, name, hint]) => h('li', { title: `${hint} (${t('common.chart.times', { count: by[k][1] })})` },
    h('i', { class: `swatch src-${k} ${by[k][0] < 0 ? 'minus' : ''}` }), h('span', { class: 'name' }, name), counts && h('span', { class: 'quiet' }, by[k][1] ? t('common.chart.times', { count: by[k][1] }) : ''), h('b', {}, amount(by[k][0])))));
  return el;
}

// --- Common ---------------------------------------------------------------------
/** Table instead of a chart, same height. Columns from `from` on are aligned to the right. */
export function dataTable(head, rows, from) {
  const line = (tag, values) => h('tr', {}, values.map((v, i) => h(tag, { class: i >= from ? 'end' : '', scope: tag === 'th' ? 'col' : undefined }, v)));
  return h('div', { class: 'table chart-table', tabIndex: 0, role: 'region', 'aria-label': t('common.chart.table') }, h('table', {}, h('thead', {}, line('th', head)), h('tbody', {}, rows.map((r) => line('td', r)))));
}
/** Like patch(), but a table stays scrolled to the same place while it follows. */
export function patchTable(box, key, build) { const top = box.querySelector('.chart-table')?.scrollTop; if (patch(box, key, build) && top) box.querySelector('.chart-table').scrollTop = top; }
/** Switches between chart and table. */
export function tableToggle(on, onchange) {
  const el = iconButton('table_rows', t('common.chart.showTable'), { pressed: on, onclick: () => { on = !on; el.setAttribute('aria-pressed', String(on)); onchange(on); } });
  return el;
}
function niceStep(range) {
  const raw = Math.max(range, 4) / 5, power = 10 ** Math.floor(Math.log10(raw));
  return Math.max(1, [1, 2, 2.5, 5, 10].find((m) => m * power >= raw && (m !== 2.5 || power > 1)) * power);
}
/** Left margin that the numbers of the axis need */
const marginLeft = (lo, hi) => Math.max(num(lo).length, num(hi).length) * 7 + 12;
/** Horizontal lines with their numbers */
const grid = (lo, hi, step, L, W, Y) => Array.from({ length: Math.round((hi - lo) / step) + 1 }, (_, i) => lo + i * step).flatMap((v) => [
  svg('line', { class: `chart-grid ${v === 0 && lo < 0 ? 'zero' : ''}`, x1: L, x2: W, y1: Math.round(Y(v)) + .5, y2: Math.round(Y(v)) + .5 }), svg('text', { class: 'tabular', x: L - 10, y: Y(v), dy: '.35em', 'text-anchor': 'end' }, num(v))]);

/**
 * Plot that adapts to its size and can be explored with mouse, finger and keys.
 * x: where the pointer finds a spot, at: where it is on the line if that is somewhere else.
 * draw(data, width, height) → { image, spots: [{ x, at, value, text, tip: () => nodes, reach }], stops: [index, …], show(spot | null) }
 */
function plot(name, draw) {
  const image = h('div', { class: 'chart-plot' }), tip = h('div', { class: 'chart-tip', hidden: true });
  const el = h('div', { class: 'chart', tabIndex: 0, role: 'slider', 'aria-label': t('common.chart.keys', { name }), 'aria-valuemin': 0 }, image, tip);
  let data, d, chosen = null; // chosen: the value of the chosen spot, it survives new data
  const announce = (i) => { el.setAttribute('aria-valuenow', i); el.setAttribute('aria-valuetext', d.spots[i].text); };
  const hide = () => { if (chosen === null) return; chosen = null; tip.hidden = true; d?.show(null); };
  const show = (i) => {
    const s = d?.spots[i]; if (!s) return hide();
    if (s.value !== chosen || tip.hidden) { tip.replaceChildren(...[s.tip()].flat(9).filter(Boolean)); tip.hidden = false; }
    chosen = s.value; d.show(s); announce(i);
    const W = el.clientWidth, w = tip.offsetWidth, x = s.at ?? s.x; tip.style.left = `${Math.max(0, Math.min(W - w, x > W / 2 ? x - w - 16 : x + 16))}px`;
  };
  const nearest = (distance) => d.spots.reduce((best, s, i) => { const n = distance(s); return n < best[1] ? [i, n] : best; }, [0, Infinity])[0];
  const under = (e) => { const x = e.clientX - el.getBoundingClientRect().left; return nearest((s) => Math.abs(s.x - x) - (s.reach ?? 0)); };
  const paint = () => {
    const W = el.clientWidth, H = el.clientHeight; if (!data || !W || !H) return;
    d = draw(data, W, H); image.replaceChildren(d.image); el.setAttribute('aria-valuemax', d.spots.length - 1);
    if (chosen === null) return announce(d.spots.length - 1);
    const i = nearest((s) => Math.abs(s.value - chosen)); chosen = null; show(i);
  };
  el.addEventListener('pointermove', (e) => { if (d) show(under(e)); });
  el.addEventListener('pointerdown', (e) => {
    if (!d) return; show(under(e));
    if (e.pointerType !== 'mouse') { const away = (other) => { if (!el.contains(other.target)) { hide(); document.removeEventListener('pointerdown', away, true); } }; document.addEventListener('pointerdown', away, true); }
  });
  el.addEventListener('pointerleave', (e) => { if (e.pointerType === 'mouse') hide(); });
  el.addEventListener('pointercancel', hide);
  el.addEventListener('focus', () => { if (d && el.matches(':focus-visible') && chosen === null) show(d.spots.length - 1); });
  el.addEventListener('blur', hide);
  el.addEventListener('keydown', (e) => {
    if (!d) return;
    if (e.key === 'Escape' && chosen !== null) { e.stopPropagation(); e.preventDefault(); return hide(); }
    const at = chosen === null ? d.spots.length - 1 : nearest((s) => Math.abs(s.value - chosen)), s = d.stops;
    const before = s.findLastIndex((i) => i < at), after = s.findIndex((i) => i > at);
    const target = { ArrowLeft: s[Math.max(0, before)], ArrowRight: s[after < 0 ? s.length - 1 : after], PageUp: s[Math.max(0, before - 6)], PageDown: s[after < 0 ? s.length - 1 : Math.min(s.length - 1, after + 6)], Home: s[0], End: s.at(-1) }[e.key];
    if (target === undefined) return;
    e.preventDefault(); show(target);
  });
  // Watches the size only while the chart is on the page. set() switches it on again.
  let watching = false, seen = false;
  const observer = new ResizeObserver(() => { if (el.isConnected) { seen = true; paint(); } else if (seen) { observer.disconnect(); watching = seen = false; } });
  el.set = (news) => { data = news; if (!watching) { watching = true; observer.observe(el); } paint(); };
  return el;
}

// --- Points per day ---------------------------------------------------------------
/** .set({ days: [{ date: Date, by: { watch: [points, times], … }, known }], kinds: ['watch', …] }) */
export const dailyBars = () => plot(t('common.chart.daily'), ({ days, kinds }, W, H) => {
  const TOP = 12, BOTTOM = 28, heightOf = (day, sign) => kinds.reduce((a, k) => a + Math.max(0, sign * (day.by[k]?.[0] ?? 0)), 0);
  let hi = Math.max(...days.map((day) => heightOf(day, 1))), lo = -Math.max(...days.map((day) => heightOf(day, -1)));
  const step = niceStep(hi - lo); hi = Math.max(step, Math.ceil(hi / step) * step); lo = Math.floor(lo / step) * step || 0;
  const L = marginLeft(lo, hi), Y = (v) => TOP + (1 - (v - lo) / (hi - lo)) * (H - TOP - BOTTOM), band = (W - L) / days.length, wide = Math.max(2, Math.min(24, band * .72));
  const back = svg('rect', { class: 'chart-band', y: TOP - 6, width: Math.max(band, wide + 6), height: H - TOP - BOTTOM + 12, rx: 8, visibility: 'hidden' });
  const every = Math.ceil(days.length / Math.max(2, Math.floor((W - L) / 56))), children = [];
  const spots = days.map((day, i) => {
    const middle = L + band * (i + .5), x = middle - wide / 2;
    for (const sign of [1, -1]) {
      const parts = kinds.map((k) => [k, sign * (day.by[k]?.[0] ?? 0)]).filter(([, n]) => n > 0); let sum = 0;
      parts.forEach(([k, n], j) => {
        const from = Y(sign * sum) - (j ? 2 * sign : 0), to = Y(sign * (sum += n)), tall = Math.max(1, Math.abs(to - from)), r = j === parts.length - 1 ? Math.min(4, wide / 2, tall) : 0, y1 = from - sign * tall;
        if (j && Math.abs(Y(sign * sum) - Y(sign * (sum - n))) < 2.5 && j < parts.length - 1) return; // thinner than the seam: it is in the tooltip and the table
        children.push(svg('path', { class: `chart-bar src-${k}`, d: `M${x} ${from}V${y1 + sign * r}Q${x} ${y1} ${x + r} ${y1}H${x + wide - r}Q${x + wide} ${y1} ${x + wide} ${y1 + sign * r}V${from}Z` })); // only the free end is round
      });
    }
    const back2 = days.length - 1 - i, today = t('common.chart.today');
    if (back2 % every === 0) children.push(svg('text', { class: back2 ? '' : 'chart-now', x: back2 ? middle : Math.min(middle, W - 16), y: H - 8, 'text-anchor': 'middle' }, back2 ? date(day.date) : today));
    const when = back2 ? date(day.date, { weekday: 'short', day: '2-digit', month: '2-digit' }) : today, parts = sources().filter(([k]) => day.by[k]?.[0]), points = t('common.chart.points', { points: signed(total(day.by)) });
    return { x: middle, value: day.date.getTime(), text: t('common.chart.pointAt', { when, what: day.known ? [points, ...parts.map(([k, name]) => `${name} ${signed(day.by[k][0])}`)].join(', ') : t('common.chart.noData') }),
      tip: () => [h('b', {}, day.known ? points : t('common.chart.noData')), h('span', { class: 'quiet' }, when),
        parts.length > 0 && h('div', { class: 'chart-tip-values' }, parts.map(([k, name]) => [h('i', { class: `swatch src-${k}` }), h('b', {}, amount(day.by[k][0])), h('span', {}, name)]))] };
  });
  return { image: svg('svg', { width: W, height: H, 'aria-hidden': 'true' }, back, grid(lo, hi, step, L, W, Y), children), spots, stops: spots.map((_, i) => i),
    show: (s) => { back.setAttribute('visibility', s ? 'visible' : 'hidden'); if (s) back.setAttribute('x', s.x - Math.max(band, wide + 6) / 2); } };
});

// --- Points history of a channel ------------------------------------------------------
/** Kind of mark → [color, icon, group in the filter]. The names are common.chart.mark.<kind>. */
export const MARKS = {
  streak: ['streak', 'local_fire_department', 'streak'], raid: ['raid', 'groups', 'raid'], win: ['bets', 'emoji_events', 'bets'], lose: ['bets', 'close', 'bets'], bet: ['bets', 'casino', 'bets'],
  bonus: ['claim', 'toll', 'bonus'], watch: ['watch', 'visibility', 'watch'], spent: ['other', 'paid', 'spent'],
};
/** The filter below the chart: group → [color, icon]. The names are common.chart.filter.<group>. */
const GROUPS = { streak: ['streak', 'local_fire_department'], raid: ['raid', 'groups'], bets: ['bets', 'casino'], bonus: ['claim', 'toll'], watch: ['watch', 'visibility'], spent: ['other', 'paid'] };
const QUIET = ['bonus', 'watch', 'spent']; // frequent ones: off at first and in lanes of their own, so they never cover the others
export const markName = (kind) => t(`common.chart.mark.${kind}`);
let chosen;
/** The groups shown in all histories, remembered on this device */
const shownGroups = () => (chosen ??= new Set((pref('marks') || 'streak,raid,bets').split(',')));
/** One chip per group that occurs, also the legend. onchange() after every click. */
export function markFilter(marks, onchange) {
  const there = new Set(marks.map((m) => MARKS[m.kind]?.[2]));
  return h('div', { class: 'chart-filter', role: 'group', 'aria-label': t('common.chart.filter.label') }, Object.entries(GROUPS).filter(([k]) => there.has(k)).map(([k, [color, sign]]) => {
    const el = h('button', { type: 'button', class: 'chip', 'aria-pressed': String(shownGroups().has(k)), onclick: () => {
      const on = !shownGroups().has(k); if (on) chosen.add(k); else chosen.delete(k);
      pref('marks', [...chosen].join() || 'none'); el.setAttribute('aria-pressed', String(on)); onchange();
    } }, h('span', { class: `mark-icon src-${color}` }, icon(sign, { filled: true })), h('span', {}, t(`common.chart.filter.${k}`)));
    return el;
  }));
}
/** Only the kinds the chart can draw and that are switched on. A stake whose result follows shortly after is not shown twice. */
export const visibleMarks = (marks) => marks.filter((m) => shownGroups().has(MARKS[m.kind]?.[2])).filter((m, i, all) => m.kind !== 'bet' || !all.slice(i + 1, i + 8).some((n) => ['win', 'lose'].includes(n.kind) && n.text === m.text && n.x - m.x < 2 * 3600e3));

/** Even points in time for the axis, aligned to local time. */
function timeTicks(from, to, most) {
  const HOUR = 3600e3, range = to - from, d = new Date(from), out = []; d.setHours(0, 0, 0, 0);
  if (range > 120 * 24 * HOUR) {
    const months = Math.ceil(range / (30.4 * 24 * HOUR) / most);
    for (d.setDate(1); d <= to; d.setMonth(d.getMonth() + months)) out.push([d.getTime(), date(d, d.getMonth() ? { month: 'short' } : { month: 'short', year: '2-digit' })]);
  } else {
    const step = [.25, .5, 1, 2, 3, 6, 12, 24, 48, 72, 168, 336, 672, 1344].find((n) => range / (n * HOUR) <= most) ?? 1344;
    while (d <= to) { out.push([d.getTime(), step >= 24 || !(d.getHours() + d.getMinutes()) ? date(d) : time(d)]); if (step >= 24) d.setDate(d.getDate() + step / 24); else d.setTime(d.getTime() + step * HOUR); }
  }
  return out.filter(([at]) => at >= from);
}
/** One lane for the important marks and one for each frequent kind, so that these stay in pieces of one color. */
const lanesOf = (marks) => [marks.filter((m) => !QUIET.includes(m.kind)), ...QUIET.map((k) => marks.filter((m) => m.kind === k))].filter((l) => l.length);
/** Where the points of a step came from: [[source, name, points], …] */
export const originOf = (p) => sources().filter(([k]) => p.from?.[k]).map(([k, name]) => [k, name, p.from[k]]);
/** A mark in words: "Bonus +500 (10×)", "Bet won +1,200: Who wins?" */
export function markText(m) {
  const amounts = m.amount ?? (/^[+-]\d+$/.test(m.text) ? Number(m.text) : null), question = m.text && !/^[+-]\d+$/.test(m.text);
  return `${markName(m.kind)}${amounts ? ` ${signed(amounts)}` : ''}${m.count > 1 ? ` (${t('common.chart.times', { count: m.count })})` : ''}${question ? `: ${m.text}` : ''}`;
}
/** .set({ points: [{ x, y, z, from }], marks: [{ x, text, kind, amount, count }], until: time in ms }) A balance stays until it changes, hence the steps. */
const drawHistory = () => plot(t('common.chart.history'), ({ points, marks, until }, W, H) => {
  const lanes = lanesOf(marks), lane = lanes.length && lanes.length * 26 + 4, TOP = 12, BOTTOM = 28 + lane, GROUND = H - BOTTOM, RIGHT = 6, x0 = points[0].x, x1 = Math.max(until, points.at(-1).x, x0 + 1);
  let lo = Infinity, hi = -Infinity; for (const p of points) { lo = Math.min(lo, p.y); hi = Math.max(hi, p.y); }
  const step = niceStep(hi - lo); lo = Math.floor(lo / step) * step; hi = Math.max(lo + step, Math.ceil(hi / step) * step);
  const L = marginLeft(lo, hi), X = (at) => L + ((at - x0) / (x1 - x0)) * (W - L - RIGHT), Y = (v) => TOP + (1 - (v - lo) / (hi - lo)) * (GROUND - TOP);
  const balanceAt = (at) => points[Math.max(0, points.findLastIndex((p) => p.x <= at))].y, inPoints = (v) => t('common.chart.points', { points: v });
  const line = `${points.map((p, i) => (i ? `H${X(p.x).toFixed(1)}V${Y(p.y).toFixed(1)}` : `M${X(p.x).toFixed(1)} ${Y(p.y).toFixed(1)}`)).join('')}H${X(x1).toFixed(1)}`;

  // Marks below the line. Whatever would overlap in a lane becomes one piece with a number.
  const SIZE = 22, alike = (g) => g.marks.every((m) => m.kind === g.marks[0].kind), sizeOf = (g) => g.marks.reduce((a, m) => a + (m.count ?? 1), 0), digits = (g) => String(sizeOf(g)).length * 7;
  const widthOf = (g) => (sizeOf(g) > 1 ? (alike(g) ? Math.max(38, 24 + digits(g)) : Math.max(28, 14 + digits(g))) : SIZE);
  const groups = lanes.flatMap((list, row) => {
    const all = list.filter((m) => m.x >= x0 && m.x <= x1).map((m) => ({ marks: [m], x: X(m.x) }));
    for (let i = 1; i < all.length;) {
      const a = all[i - 1], b = all[i];
      if (b.x - a.x >= (widthOf(a) + widthOf(b)) / 2 + 2) { i++; continue; }
      const both = [...a.marks, ...b.marks]; all.splice(i - 1, 2, { marks: both, x: (X(both[0].x) + X(both.at(-1).x)) / 2 }); i = Math.max(1, i - 1);
    }
    return all.map((g) => ({ ...g, y: GROUND + 16 + row * 26, x: Math.max(L + widthOf(g) / 2, Math.min(W - widthOf(g) / 2, g.x)) }));
  });
  const badges = groups.map((g) => {
    const [color, sign] = MARKS[g.marks[0].kind], single = alike(g), w = widthOf(g), n = sizeOf(g), image = icon(sign, { filled: true }), left = g.x - w / 2;
    for (const [k, v] of Object.entries({ x: n > 1 ? left + 4 : g.x - 7, y: g.y - 7, width: 14, height: 14 })) image.setAttribute(k, v);
    return svg('g', { class: `chart-mark ${single ? `src-${color}` : 'mixed'}` }, svg('rect', { x: left, y: g.y - SIZE / 2, width: w, height: SIZE, rx: SIZE / 2 }), single && image, n > 1 && svg('text', { x: single ? left + (w + 14) / 2 : g.x, y: g.y, dy: '.35em', 'text-anchor': 'middle' }, n));
  });
  const most = W < 480 ? 4 : 6, markRow = (m) => { const [color, sign] = MARKS[m.kind]; return h('div', { class: 'chart-tip-mark' }, h('span', { class: `mark-icon src-${color}` }, icon(sign, { filled: true })), h('span', {}, markText(m))); };

  const spots = [
    ...points.map((p) => {
      const from = originOf(p), why = from.length ? '' : reasonName(p.z);
      return { x: X(p.x), y: Y(p.y), value: p.x, text: t('common.chart.pointAt', { when: dateTime(p.x), what: [inPoints(p.y), ...from.map(([, name, n]) => `${name} ${signed(n)}`)].join(', ') }),
        tip: () => [h('b', {}, inPoints(p.y)), h('span', { class: 'quiet' }, [dateTime(p.x), why].filter(Boolean).join(' · ')), from.length > 0 && h('div', { class: 'chart-tip-values' }, from.map(([k, name, n]) => [h('i', { class: `swatch src-${k}` }), h('b', {}, amount(n)), h('span', {}, name)]))] };
    }),
    ...groups.map((g) => { const at = g.marks.at(-1).x, n = g.marks.length, balance = inPoints(balanceAt(at)); return { x: g.x, at: X(at), y: Y(balanceAt(at)), value: at, reach: 10, mark: true, text: t('common.chart.pointAt', { when: dateTime(at), what: [balance, ...g.marks.map(markText)].join(', ') }),
      tip: () => [h('b', {}, balance), h('span', { class: 'quiet' }, n > 1 ? t('common.chart.range', { from: dateTime(g.marks[0].x), to: dateTime(at) }) : dateTime(at)), g.marks.slice(-most).map(markRow), n > most && h('span', { class: 'quiet' }, t('common.chart.before', { count: n - most }))] }; }),
    { x: X(x1), y: Y(points.at(-1).y), value: x1, text: t('common.chart.pointAt', { when: t('common.chart.now'), what: inPoints(points.at(-1).y) }), tip: () => [h('b', {}, inPoints(points.at(-1).y)), h('span', { class: 'quiet' }, t('common.chart.now'))] },
  ].sort((a, b) => a.x - b.x);
  const stops = []; let last = -Infinity;
  spots.forEach((s, i) => { if (s.mark || s.x - last >= W / 24 || i === spots.length - 1) { stops.push(i); last = s.x; } });

  const thread = svg('line', { class: 'chart-cursor', y1: TOP, y2: GROUND + (lane ? 4 : 0) }), dot = svg('circle', { class: 'chart-dot', r: 5 }), pointer = svg('g', { visibility: 'hidden' }, thread, dot);
  const ticks = timeTicks(x0, x1, Math.max(2, Math.floor((W - L) / 56))).filter(([at]) => X(at) < W - 52 && X(at) > L + 12);
  return { spots, stops, image: svg('svg', { width: W, height: H, 'aria-hidden': 'true' }, grid(lo, hi, step, L, W, Y), ticks.map(([at, text]) => svg('text', { x: X(at), y: H - 8, 'text-anchor': 'middle' }, text)), svg('text', { class: 'chart-now', x: W, y: H - 8, 'text-anchor': 'end' }, t('common.chart.now')),
    svg('path', { class: 'chart-area', d: `${line}V${GROUND}H${L}Z` }), svg('path', { class: 'chart-line', d: line }), svg('circle', { class: 'chart-end', cx: X(x1), cy: Y(points.at(-1).y), r: 4 }), badges, pointer),
  show: (s) => { pointer.setAttribute('visibility', s ? 'visible' : 'hidden'); if (!s) return; const x = s.at ?? s.x; thread.setAttribute('x1', x); thread.setAttribute('x2', x); dot.setAttribute('cx', x); dot.setAttribute('cy', s.y); } };
});
/** The chart grows with its lanes, so the line keeps its height. */
export function historyLine() {
  const el = drawHistory(), set = el.set;
  el.set = (news) => { el.style.setProperty('--chart-extra', `${Math.max(0, lanesOf(news.marks).length - 1) * 26}px`); set(news); };
  return el;
}
