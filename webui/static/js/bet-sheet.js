// Why a bet went the way it did, and how bets do on a channel. Sheets of the page "bets", numbers from webui/bet_analysis.py.
import { h } from './dom.js';
import { dateTime, listOf, num, percent, signed, t } from './i18n.js';
import { S, customizeChannel } from './store.js';
import { conditionName, measureName, strategyName } from './labels.js';
import { button, notice, sheet, tag } from './ui.js';
import { dataTable } from './charts.js';

const part = (title, ...content) => h('section', { class: 'cs-part' }, h('h3', {}, title), ...content);
const fact = (name, value) => h('div', {}, h('dt', {}, name), h('dd', {}, value));
const tone = (n) => (n > 0 ? 'plus' : n < 0 ? 'minus' : '');
const known = (s) => S.meta.strategies.includes(s);

/** Why nothing was staked, as a sentence */
export function missedText(r) {
  if (r.status === 'filter' && r.filter) return t('bets.missed.filter', { measure: measureName(r.filter.by), condition: conditionName(r.filter.where), limit: r.filter.limit, value: Math.round(r.filter.value * 100) / 100 });
  if (r.status === 'refused') return r.error === 'no_answer' ? t('bets.missed.noAnswer') : t('bets.missed.refused', { error: r.error });
  if (r.status === 'poor') return t('bets.missed.poor', { points: r.balance ?? 0, minimum: r.minimum ?? 0 });
  return t(`bets.missed.${{ small: 'small', late: 'late', offline: 'offline' }[r.status] ?? 'late'}`);
}
/** Why a bet ended like this, as sentences */
export function whyText(r) {
  const chance = percent(r.chance ?? 0);
  if (r.reason === 'favorite') return t('bets.why.favorite', { chance, lost: percent(100 - (r.chance ?? 0)) });
  if (r.reason === 'underdog') return t('bets.why.underdog', { chance, odds: r.odds });
  if (r.reason === 'flipped') return t('bets.why.flipped', { odds: r.odds, final: r.answers.find((a) => a.picked)?.final ?? 0 });
  return r.reason ? t(`bets.why.${{ blind: 'blind', canceled: 'canceled', refunded: 'refunded' }[r.reason]}`) : '';
}

/** One bet, placed or not */
export function betSheet(r) {
  const placed = Boolean(r.result), why = placed ? whyText(r) : missedText(r), others = (r.right ?? []).filter((s) => s !== r.strategy);
  const headline = placed ? t(`bets.detail.${r.result}`, { points: Math.abs(r.points) }) : t('bets.detail.missed');
  const answers = r.answers ?? [], full = answers.some((a) => a.chance !== undefined);
  return sheet(r.title, () => [
    h('div', { class: 'bs-head' }, h('p', { class: `bs-result ${placed ? tone(r.points) : ''}` }, headline), h('p', { class: 'quiet' }, `${r.streamer} · ${dateTime(r.t * 1000)}`)),
    why && part(t(placed ? 'bets.detail.why' : 'bets.detail.whyMissed'), h('p', {}, why),
      r.would !== undefined && h('p', {}, t(r.would > 0 ? 'bets.detail.wouldWin' : r.would < 0 ? 'bets.detail.wouldLose' : 'bets.detail.wouldEven', { points: Math.abs(r.would) }))),
    answers.length > 0 && part(t('bets.detail.answers'), h('ul', { class: 'bs-answers' }, answers.map((a) => h('li', { class: a.won ? 'won' : '' },
      h('div', { class: 'bs-answer' }, h('b', {}, a.title), a.won && tag(t('bets.detail.won'), 'good', 'check'), a.picked && tag(t(placed ? 'bets.detail.yours' : 'bets.detail.planned'), 'primary')),
      full && h('span', { class: 'bs-bar', 'aria-hidden': 'true', vars: { '--share': (a.chance ?? 0) / 100 } }, h('i')),
      full && h('p', { class: 'quiet' }, t('bets.detail.numbers', { chance: percent(a.chance ?? 0), voters: percent(a.voters ?? 0), odds: a.odds }), a.final !== undefined && a.final !== a.odds && ` ${t('bets.detail.final', { odds: a.final })}`)))),
    full && h('p', { class: 'quiet small' }, t('bets.detail.moment'))),
    (r.stake || r.strategy) && part(t('bets.detail.yourBet'), h('dl', { class: 'bs-facts' },
      r.stake > 0 && fact(t('bets.detail.stake'), num(r.stake)), r.pick && fact(t('bets.detail.pick'), r.pick), r.odds > 0 && fact(t('bets.detail.odds'), num(r.odds)), r.strategy && fact(t('bets.detail.strategy'), strategyName(r.strategy))),
    others.length > 0 && r.result === 'LOSE' && h('p', {}, t('bets.detail.others', { names: listOf(others.map(strategyName)) })),
    r.result === 'LOSE' && r.right?.length === 0 && h('p', {}, t('bets.detail.nobody'))),
    placed && !answers.length && notice(t('bets.detail.old')),
  ].filter(Boolean), { class: 'bet-sheet' });
}

/** What came back, where it came from and why bets were lost. For all channels or for one. Below 10 bets no verdict on the choice. */
export function statsParts(d) {
  const reasons = Object.entries(d.reasons ?? {}).sort((a, b) => b[1] - a[1]), range = (r) => (r.to === null ? t('bets.stats.above', { from: r.from }) : r.from ? t('bets.stats.between', { from: r.from, to: r.to }) : t('bets.stats.below', { to: r.to }));
  return [
    d.known > 0 && part(t('bets.stats.back.title'), h('p', {}, h('b', { class: `bs-big ${tone(d.back - 100)}` }, num(d.back)), ` ${t('bets.stats.back.text')}`),
      d.known >= 10 && h('p', { class: 'quiet' }, t(d.hits >= d.expected ? 'bets.stats.luckier' : 'bets.stats.unluckier', { hits: percent(d.hits), expected: percent(d.expected), count: d.known }))),
    d.ranges?.length > 0 && part(t('bets.stats.odds.title'), dataTable([t('bets.stats.odds.column'), t('bets.stats.wonColumn'), t('bets.stats.netColumn')], d.ranges.map((r) => [range(r), t('bets.stats.wonOf', { won: r.won, played: r.played }), signed(r.net)]), 1)),
    reasons.length > 0 && part(t('bets.stats.reasons.title'), h('ul', { class: 'bs-reasons' }, reasons.map(([k, n]) => h('li', {}, h('b', {}, num(n)), h('span', {}, t(`bets.stats.reasons.${k}`)))))),
    d.strategies?.length > 0 && part(t('bets.stats.strategies.title'), h('p', { class: 'quiet' }, t('bets.stats.strategies.text', { count: d.replayed })),
      dataTable([t('bets.stats.strategies.column'), t('bets.stats.wonColumn'), t('bets.stats.netColumn')], d.strategies.filter((s) => known(s.strategy)).map((s) => [s.current ? h('b', {}, t('bets.stats.strategies.current', { name: strategyName(s.strategy) })) : strategyName(s.strategy), t('bets.stats.wonOf', { won: s.won, played: s.played }), signed(s.net)]), 1)),
  ].filter(Boolean);
}
export function statsSheet(title, d, { channel, advice = [] } = {}) {
  const { box, close } = sheet(title, () => {
    const played = d.WIN + d.LOSE;
    return [h('div', { class: 'bs-head' }, h('p', { class: `bs-result ${tone(d.net)}` }, t('bets.stats.net', { points: signed(d.net) })), h('p', { class: 'quiet' }, d.REFUND ? t('bets.history.wonRefunded', { won: d.WIN, played, refunded: d.REFUND }) : t('bets.history.won', { won: d.WIN, played }))),
      advice, statsParts(d), !d.known && !d.replayed && notice(t('bets.stats.nothing')),
      channel && button(t('bets.stats.rules'), { icon: 'tune', onclick: () => { close(); customizeChannel(channel); } })];
  }, { class: 'bet-sheet' });
  return box;
}
