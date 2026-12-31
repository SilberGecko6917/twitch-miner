// Bets: main switch, results and the rules for predictions.
import { api, clone, get, h, patch, put, same } from '../dom.js';
import { date, dateTime, listOf, num, rich, short, signed, t } from '../i18n.js';
import { S, changed, findChannel } from '../store.js';
import { betSheet, missedText, statsSheet } from '../bet-sheet.js';
import { field, track } from '../fields.js';
import { betFields, conditionName, filterFields, strategyName } from '../labels.js';
import { button, channelPill, empty, icon, list, notice, row, section, segmented, tag, toast } from '../ui.js';
import { iconShape, loader } from '../shapes.js';
import { avatar } from '../avatar.js';
import { jumpTo } from '../navigation.js';

const bet = () => S.draft.defaults.bet, isOn = () => S.draft.defaults.make_predictions === true;
const amount = (n) => num(n ?? 0), percent = (n) => t('bets.percent', { n: amount(n) }), imageOf = (name) => findChannel(name)?.avatar;

// --- Main switch -----------------------------------------------------------------
const channels = (fits) => S.draft.streamers.filter((s) => s.enabled && fits(s.overrides)).map((s) => s.username);
function head() {
  const exception = (title, text, who) => track(h('div', { class: 'row bet-exception' }), (el) => {
    const names = who(); el.hidden = !names.length;
    patch(el, names.map((n) => [n, imageOf(n)]), () => [h('span', { class: 'content' }, h('span', { class: 'title' }, title), h('span', { class: 'text' }, text)), h('span', { class: 'below chips' }, names.map((n) => channelPill(n, { image: imageOf(n), href: `#channels/favorites/${n}` })))]);
  });
  const main = field('defaults', { key: 'make_predictions', label: t('bets.main.label'), hint: t('bets.main.hint'), type: 'bool', icon: 'casino' });
  main.classList.add('bet-switch');
  return list([main,
    exception(t('bets.exception.on.title'), t('bets.exception.on.text'), () => (isOn() ? [] : channels((o) => o.make_predictions === true))),
    exception(t('bets.exception.off.title'), t('bets.exception.off.text'), () => (isOn() ? channels((o) => o.make_predictions === false) : [])),
    exception(t('bets.exception.rules.title'), t('bets.exception.rules.text'), () => channels((o) => Object.keys(o.bet ?? {}).length && (o.make_predictions ?? isOn())))]);
}

// --- Strategy --------------------------------------------------------------------
const STRATEGIES = [['SMART', 'auto_awesome'], ['MOST_VOTED', 'groups'], ['PERCENTAGE', 'percent'], ['HIGH_ODDS', 'trending_up'], ['SMART_MONEY', 'paid']];
/** A made-up prediction that shows how every strategy chooses. The numbers are picked so that the strategies differ. */
const GAP = 24;
const answers = () => [t('bets.example.yes'), t('bets.example.no')];
const exampleRows = () => ({
  voters: [t('bets.example.voters'), percent(62), percent(38)], points: [t('bets.example.points'), num(330000), num(170000)],
  odds: [t('bets.example.odds'), num(1.52), num(2.94)], highest: [t('bets.example.highest'), num(12000), num(50000)],
});
/** What the strategy would choose there: [column, row that decides, reason] */
function choice(b) {
  const number = Number(b.strategy.match(/^NUMBER_(\d)$/)?.[1]), limit = b.percentage_gap ?? 0;
  if (number) return number <= 2 ? [number - 1, null, t('bets.example.why.number', { number })] : [0, null, t('bets.example.why.numberMissing', { number })];
  return {
    SMART: () => (GAP < limit ? [1, 'odds', t('bets.example.why.close', { gap: GAP, limit })] : [0, 'voters', t('bets.example.why.clear', { gap: GAP, limit })]),
    MOST_VOTED: () => [0, 'voters', t('bets.example.why.MOST_VOTED')], PERCENTAGE: () => [0, 'points', t('bets.example.why.PERCENTAGE')],
    HIGH_ODDS: () => [1, 'odds', t('bets.example.why.HIGH_ODDS')], SMART_MONEY: () => [1, 'highest', t('bets.example.why.SMART_MONEY', { points: 50000 })],
  }[b.strategy]?.() ?? [0, null, ''];
}
function example() {
  const cell = (i, content, props = {}, tagName = 'td') => h(tagName, { dataset: { column: i }, ...props }, content), reason = h('p', { 'aria-live': 'polite' });
  const el = h('div', { class: 'card bet-example' }, h('table', {}, h('caption', {}, t('bets.example.title')),
    h('thead', {}, h('tr', {}, h('td'), answers().map((a, i) => cell(i, [icon('check'), h('span', {}, a)], { scope: 'col' }, 'th')))),
    h('tbody', {}, Object.entries(exampleRows()).map(([k, [text, ...values]]) => h('tr', { dataset: { k } }, h('th', { scope: 'row' }, text), values.map((v, i) => cell(i, h('span', {}, v))))))), reason);
  return track(el, () => {
    const [column, k, text] = choice(bet()); reason.replaceChildren(h('b', {}, t('bets.example.pick', { answer: answers()[column] })), ' ', text);
    for (const c of el.querySelectorAll('[data-column]')) { const chosen = c.dataset.column === String(column); c.classList.toggle('selected', chosen); c.classList.toggle('decides', chosen && c.parentElement.dataset.k === k); }
  });
}
function strategy(f) {
  const set = (v) => { bet().strategy = v; changed(); }, isNumber = () => /^NUMBER_/.test(bet().strategy), possible = (k) => S.meta.strategies.includes(k);
  const option = (k, i, title) => row(title, t(`bets.about.${k}`), { leading: icon(i), trailing: icon('check', { class: 'bet-check' }), role: 'radio', dataset: { value: k }, onclick: () => (k === 'NUMBER' ? isNumber() || set('NUMBER_1') : set(k)) });
  const box = list([...STRATEGIES.filter(([k]) => possible(k)).map(([k, i]) => option(k, i, strategyName(k))), possible('NUMBER_1') && option('NUMBER', 'format_list_numbered', t('bets.plan.same'))].filter(Boolean),
    { class: 'bet-strategies', role: 'radiogroup', 'aria-label': t('bets.plan.title'), onkeydown: (e) => {
      const by = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key]; if (!by) return;
      e.preventDefault(); const all = [...box.children], target = all[(all.indexOf(document.activeElement) + by + all.length) % all.length]; target.focus(); target.click();
    } });
  track(box, () => { for (const el of box.children) { const on = el.dataset.value === (isNumber() ? 'NUMBER' : bet().strategy); el.classList.toggle('selected', on); el.setAttribute('aria-checked', String(on)); el.tabIndex = on ? 0 : -1; } });
  const answer = segmented(t('bets.plan.number'), [1, 2, 3, 4, 5, 6, 7, 8].map((n) => [`NUMBER_${n}`, String(n)]), bet().strategy, set, { class: 'fill' });
  const which = row(t('bets.plan.which'), t('bets.plan.whichHint'), { below: answer });
  return part('strategy', t('bets.plan.title'), t('bets.plan.text'), [box,
    track(list([track(which, (el) => { el.hidden = !isNumber(); answer.set(bet().strategy); }), field('defaults.bet', { ...f.percentage_gap, when: () => bet().strategy === 'SMART' })]), (el) => { el.hidden = !isNumber() && bet().strategy !== 'SMART'; }),
    example()]);
}

// --- Stake and timing --------------------------------------------------------------
/** What would be staked with this balance: [points, reason]. Calculates like the miner. */
function stakeAt(balance, b) {
  const minimum = b.minimum_points ?? 0, raw = Math.floor(balance * ((b.percentage ?? 0) / 100)), most = b.max_points ?? 0, points = Math.min(raw, most);
  if (balance <= minimum) return [0, t('bets.stake.minimum', { points: minimum })];
  if (points < 10) return [0, t('bets.stake.tooSmall')];
  return [points, raw > most ? t('bets.stake.capped', { percent: percent(b.percentage), points: raw }) : t('bets.stake.share', { percent: percent(b.percentage) })];
}
const math = () => h('div', { class: 'card bet-math' }, h('h3', {}, t('bets.stake.math')), h('ul', {}, [1e4, 1e5, 1e6].map((balance) => {
  const stake = h('b'), reason = h('span', { class: 'quiet' }), bar = h('span', { class: 'bet-share', 'aria-hidden': 'true' }, h('i'));
  return track(h('li', {}, h('span', {}, t('bets.stake.at', { balance })), stake, bar, reason), (el) => {
    const [points, text] = stakeAt(balance, bet());
    stake.textContent = !points ? t('bets.stake.none') : bet().stealth_mode ? t('bets.stake.most', { points }) : num(points);
    reason.textContent = text; el.classList.toggle('no-bet', !points); bar.style.setProperty('--share', points / balance);
  });
})), track(h('p', { class: 'quiet' }, t('bets.stake.stealth')), (el) => { el.hidden = !bet().stealth_mode; }));

let remembered = 6; // seconds, in case somebody switches to "share of the duration" for a moment and back
function timing(f) {
  const mode = () => bet().delay_mode, clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  let before = mode();
  const switched = (v) => { const b = bet(); if (v === 'PERCENTAGE' && b.delay > 1) { remembered = b.delay; b.delay = 0.5; } else if (before === 'PERCENTAGE' && v !== before && b.delay <= 1) b.delay = remembered; before = v; };
  const delay = field('defaults.bet', { ...f.delay, unit: t('bets.seconds') }), [label, hint, unit] = ['.title', '.text', '.unit'].map((k) => delay.querySelector(k));
  track(label, () => { label.textContent = t(`bets.timing.${mode()}.label`); hint.firstChild.data = t(`bets.timing.${mode()}.hint`); unit.textContent = mode() === 'PERCENTAGE' ? t('bets.timing.share') : t('bets.seconds'); });
  return part('timing', t('bets.timing.title'), t('bets.timing.text'), [
    list([field('defaults.bet', f.delay_mode, { onchange: switched }), delay]),
    track(h('p', { class: 'bet-note' }), (el) => {
      const d = bet().delay ?? 0, after = { FROM_START: Math.min(d, 120), FROM_END: Math.max(120 - d, 0), PERCENTAGE: 120 * Math.min(d, 1) }[mode()];
      el.textContent = t('bets.timing.example', { time: clock(after) });
    })]);
}

// --- Filter --------------------------------------------------------------------------
function filterPart() {
  const f = () => bet().filter, path = 'defaults.bet.filter';
  return part('filter', t('bets.only.title'), t('bets.only.text'), list([
    field(path, { key: 'enabled', label: t('bets.only.enabled'), hint: t('bets.only.enabledHint'), type: 'bool', icon: 'filter_list' }),
    track(h('div', { class: 'row bet-sentence' }, h('div', { class: 'bet-blanks' }, rich('bets.only.sentence', Object.fromEntries(filterFields().map((x, i) => [['measure', 'condition', 'value'][i], field(path, x)]))).map((x) => (typeof x === 'string' ? h('span', {}, x) : x))),
      track(h('p', { class: 'quiet' }), (el) => { const { by, where, value } = f(); el.textContent = !(value >= 0) || value === null ? t('bets.only.noLimit') : t(`bets.only.skips.${by}`, { limit: t(`bets.only.opposite.${where}`, { n: value }) }); }),
      track(h('p', { class: 'error-text', role: 'alert' }), (el) => { el.textContent = S.errors[`${path}.value`] ?? ''; })), (el) => { el.hidden = !f().enabled; }),
  ]));
}

// --- Results --------------------------------------------------------------------------
const RESULT_ICONS = { WIN: 'check', LOSE: 'close', REFUND: 'undo' };
let data = null, loadedAt = 0, failed = false, results, advice, history, view = 'single', more = 0;
async function load() {
  loadedAt = Date.now();
  try { data = await api('bets'); failed = false; } catch { failed = true; }
  draw();
}
const tone = (n) => (n > 0 ? 'plus' : n < 0 ? 'minus' : '');

function draw() {
  if (!results) return;
  const d = data, n = (k) => d?.counts[k] ?? 0, { total, filtered } = d?.analysis ?? {};
  patch(results, [d && [d.since, d.net, d.counts, total, filtered], failed], () => {
    if (!d) return failed ? notice(t('bets.results.failed'), { tone: 'error', action: button(t('bets.retry'), { kind: 'text', onclick: load }) }) : h('div', { class: 'bet-loading' }, loader(t('bets.results.loading')));
    if (!d.since) return notice(t('bets.results.starting'));
    const played = n('WIN') + n('LOSE'), parts = ['WIN', 'LOSE', 'REFUND'].filter((k) => n(k)).map((k) => [k, t(`bets.counted.${k}`, { n: n(k) })]), since = { date: date(d.since * 1000, { day: 'numeric', month: 'long', year: 'numeric' }) };
    return list([
      h('div', { class: 'row bet-head' }, h('p', { class: `bet-net ${tone(d.net)}` }, netText(d.net)), h('p', {}, d.net > 0 ? t('bets.results.gain', since) : d.net < 0 ? t('bets.results.loss', since) : t('bets.results.even', since)),
        played > 0 && h('div', { class: 'bet-rate' }, h('p', {}, h('b', {}, t('bets.results.rate', { percent: percent(Math.round((n('WIN') / played) * 100)) })), t('bets.results.share', { won: n('WIN'), played })),
          h('div', { class: 'bet-bar', role: 'img', 'aria-label': parts.map(([, text]) => text).join(', ') }, parts.map(([k]) => h('i', { class: `result-${k}`, vars: { '--n': n(k) } }))),
          h('ul', { class: 'bet-legend' }, parts.map(([k, text]) => h('li', { class: `result-${k}` }, text))))),
      total.known > 0 && row(t('bets.results.back.title', { points: total.back }), t(total.back < 100 ? 'bets.results.back.loss' : 'bets.results.back.gain', { count: total.known }), { leading: icon('bar_chart'), trailing: icon('chevron_right'), onclick: () => statsSheet(t('bets.stats.title'), total) }),
      row(t('bets.results.skipped.title'), [t('bets.results.skipped.text'), filtered.count > 0 && ` ${t(filtered.net > 0 ? 'bets.results.skipped.missed' : 'bets.results.skipped.saved', { points: Math.abs(filtered.net), count: filtered.count })}`], { trailing: h('b', { class: 'bet-number' }, num(n('SKIPPED'))) }),
      row(t('bets.results.failedBets.title'), t('bets.results.failedBets.text'), { trailing: h('b', { class: 'bet-number' }, num(n('FAILED'))) })].filter(Boolean));
  });
  advice.hidden = !d?.since;
  patch(advice.querySelector('.bet-advice'), [d?.analysis.advice, total?.replayed], () => d && adviceList());
  const rows = d?.rows ?? [], all = view === 'missed' ? d?.missed ?? [] : rows;
  history.hidden = !d?.since;
  patch(history.querySelector('.bet-history'), [all[0]?.t, all.length, rows[0]?.t, view, more, view === 'channels' && [d?.analysis.channels, rows.map((r) => [imageOf(r.streamer), findChannel(r.streamer)?.streak])]], () => (view === 'missed'
    ? all.length ? missed(all) : empty('casino', t('bets.missed.empty.title'), t('bets.missed.empty.text'))
    : !rows.length ? empty('casino', t('bets.history.empty.title'), t('bets.history.empty.text')) : view === 'single' ? oneByOne(rows) : byChannel(d.analysis.channels)));
}

// --- Suggestions ------------------------------------------------------------------------
/** What a suggestion changes: [path below the settings of the channel (or the defaults), value] */
const change = (a) => ({ strategy: ['bet.strategy', a.value], filter: ['bet.filter', a.value], delay: ['bet.delay', a.value], pause: ['make_predictions', false] })[a.kind];
const target = (a) => (a.streamer ? S.draft.streamers.find((s) => s.username === a.streamer)?.overrides : S.draft.defaults);
const applied = (a) => { const [path, value] = change(a), now = get(target(a) ?? {}, path); return now !== undefined && same(now, value); };
function apply(a) {
  if (a.streamer && !target(a)) { S.draft.streamers.push({ username: a.streamer, enabled: true, overrides: {} }); S.draft.blacklist = S.draft.blacklist.filter((n) => n !== a.streamer); }
  const [path, value] = change(a);
  put(target(a), path, clone(value)); changed(); toast(t('bets.advice.applied'));
}
function adviceRow(a) {
  const what = { strategy: () => t('bets.advice.strategy', { name: strategyName(a.value) }), filter: () => t('bets.advice.filter', { condition: conditionName(a.value.where), value: a.value.value }), delay: () => t('bets.advice.delay', { count: a.value }), pause: () => t('bets.advice.pause') }[a.kind]();
  const why = { delay: () => t('bets.advice.whyDelay', { late: a.count, tried: a.tried }), pause: () => t('bets.advice.whyPause', { count: a.count, points: Math.abs(a.now) }) }[a.kind]?.() ?? t('bets.advice.whyBetter', { count: a.count, now: signed(a.now), then: signed(a.then) });
  return row(what, why, { class: 'bet-suggestion', leading: a.streamer ? avatar(a.streamer, { image: imageOf(a.streamer) }) : icon('auto_awesome'), below: h('span', { class: 'bet-apply' }, h('span', { class: 'quiet' }, a.streamer ? t('bets.advice.for', { channel: a.streamer }) : t('bets.advice.forAll')),
    track(button(t('bets.advice.apply'), { onclick: () => apply(a) }), (el) => { const done = applied(a); el.disabled = done; el.lastChild.textContent = t(done ? 'bets.advice.done' : 'bets.advice.apply'); })) });
}
function adviceList() {
  const { advice: all, total, needed } = data.analysis;
  if (all.length) return [list(all.map(adviceRow)), h('p', { class: 'bet-note' }, t('bets.advice.note'))];
  return notice(total.replayed < needed ? t('bets.advice.waiting', { needed, count: total.replayed }) : t('bets.advice.none', { count: total.replayed }));
}

// --- History ------------------------------------------------------------------------------
const netText = (net) => rich('bets.results.points', { points: h('b', {}, signed(net)) });
/** The first rows with a button for more below. Fewer on phones, so that the rules are not too far away. */
function shortened(all) {
  const n = (innerWidth < 600 ? 4 : innerWidth < 1240 ? 8 : 14) + more, rest = all.length - n;
  return [list(all.slice(0, n).map((build) => build())), rest > 0 && button(t('bets.history.more', { n: Math.min(20, rest) }), { class: 'bet-more', icon: 'expand_more', onclick: () => {
    more += 20; draw(); const first = history.querySelectorAll('.bet-history .row')[n]; if (first) { first.tabIndex = -1; first.focus(); }
  } })];
}
const oneByOne = (rows) => shortened(rows.map((r) => () => row(r.title, t('bets.history.entry', { pick: r.pick, channel: r.streamer, when: dateTime(r.t * 1000) }), {
  class: `bet-entry result-${r.result}`, leading: iconShape('cookie9', icon(RESULT_ICONS[r.result]), 'bet-result'), below: r.result === 'LOSE' && r.reason && h('span', { class: 'bet-why' }, tag(t(`bets.reason.${r.reason}`))), onclick: () => betSheet(r),
  trailing: h('span', { class: `bet-gain ${tone(r.points)}` }, h('b', {}, r.result === 'REFUND' ? '±0' : short(r.gain)), h('span', {}, t(`bets.result.${r.result}`))) })));
const missed = (rows) => [h('p', { class: 'quiet' }, t('bets.missed.note')), shortened(rows.map((r) => () => row(r.title, `${r.streamer}, ${dateTime(r.t * 1000)}`, {
  class: 'bet-entry result-REFUND', leading: iconShape('cookie9', icon({ filter: 'filter_list', late: 'schedule', poor: 'savings', small: 'savings', offline: 'tv_off' }[r.status] ?? 'error'), 'bet-result'), below: h('span', { class: 'bet-why quiet' }, missedText(r)), onclick: () => betSheet(r),
  trailing: r.would !== undefined && h('span', { class: `bet-gain ${tone(r.would)}` }, h('b', {}, signed(r.would)), h('span', {}, t('bets.missed.would'))) })))];
/** Biggest wins and losses first */
function byChannel(channels) {
  const all = Object.entries(channels).filter(([, c]) => c.WIN + c.LOSE + c.REFUND).sort((a, b) => Math.abs(b[1].net) - Math.abs(a[1].net)), max = Math.abs(all[0]?.[1].net) || 1;
  return [h('p', { class: 'quiet' }, t('bets.history.note', { count: all.reduce((n, [, c]) => n + c.WIN + c.LOSE + c.REFUND, 0) })),
    shortened(all.map(([name, c]) => () => row(name, c.REFUND ? t('bets.history.wonRefunded', { won: c.WIN, played: c.WIN + c.LOSE, refunded: c.REFUND }) : t('bets.history.won', { won: c.WIN, played: c.WIN + c.LOSE }), { class: 'bet-channel', leading: avatar(name, { image: imageOf(name), streak: findChannel(name)?.streak }),
      onclick: () => statsSheet(name, c, { channel: name, advice: data.analysis.advice.filter((a) => a.streamer === name).map((a) => list([adviceRow(a)])) }),
      trailing: [h('span', { class: `bet-scale ${tone(c.net)}`, 'aria-hidden': 'true', vars: { '--share': Math.abs(c.net) / max } }, h('i')), h('span', { class: `bet-gain ${tone(c.net)}` }, h('b', {}, signed(c.net)))] })))];
}

// --- Page ------------------------------------------------------------------------------
/** Section with rules. If betting is off, it says so. */
const part = (id, title, text, content) => section(title, text, content, { id: `part-${id}`, actions: track(tag(t('bets.idle')), (el) => { el.hidden = isOn(); }) });

export default {
  icon: 'casino',
  build({ part: target, rest }) {
    const f = Object.fromEntries(betFields().map((x) => [x.key, x]));
    more = 0; results = h('div');
    advice = section(t('bets.advice.title'), t('bets.advice.text'), h('div', { class: 'bet-advice' }), { id: 'part-advice' });
    history = section(t('bets.history.title'), '', h('div', { class: 'bet-history' }), { actions: segmented(t('bets.history.view'), [['single', t('bets.history.single')], ['channels', t('bets.history.byChannel')], ['missed', t('bets.history.missed')]], view, (v) => { view = v; more = 0; draw(); }) });
    const rules = h('div', { class: 'stack bet-rules' },
      track(h('div', {}), (el) => {
        const still = channels((o) => o.make_predictions === true); el.hidden = isOn();
        patch(el, still, () => notice([t('bets.offNotice.text'), still.length > 0 && ` ${t('bets.offNotice.except', { count: still.length, names: listOf(still) })}`]));
      }),
      strategy(f),
      part('stake', t('bets.stake.title'), t('bets.stake.text'), [list([f.percentage, f.max_points, f.minimum_points, f.stealth_mode].map((x) => field('defaults.bet', x))), math()]),
      timing(f), filterPart());
    track(rules, (el) => el.classList.toggle('is-idle', !isOn()));
    jumpTo(target, rest);
    return [head(), h('div', { class: 'bet-columns' }, h('div', { class: 'stack' }, section(t('bets.results.title'), '', results, { id: 'part-results' }), advice, history), rules)];
  },
  update() { draw(); if (Date.now() - loadedAt > 60000) load(); },
};
