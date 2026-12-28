// Names for everything the miner and the server call by a constant: settings, events, sources of points, log lines.
import { has, num, short, t } from './i18n.js';
import { S } from './store.js';

/** Text for a constant. Values we do not know yet are shown as they are. */
const name = (group, key) => (has(`${group}.${key}`) ? t(`${group}.${key}`) : key);
export const strategyName = (key) => (/^NUMBER_\d$/.test(key) ? t('bets.strategy.NUMBER', { number: key.slice(-1) }) : name('bets.strategy', key));
export const delayModeName = (key) => name('bets.delayMode', key);
export const measureName = (key) => name('bets.measure', key);
export const conditionName = (key) => name('bets.condition', key);
export const chatName = (key) => name('rules.chat', key);
export const levelName = (key) => name('system.level', key);
export const colorName = (key) => name('system.color', key);
export const eventName = (key) => name('alerts.event', key);
/** Name and explanation of a priority rule */
export const priority = (key) => ({ name: name('rules.priority', `${key}.name`), hint: name('rules.priority', `${key}.hint`) });
/** [text, tone] for the status of the miner */
export const status = (key) => { const tones = { running: 'good', loading: 'warning', starting: 'warning', login: 'warning', stopping: 'warning', paused: 'quiet', error: 'error', offline: 'error' }; const k = key in tones ? key : 'offline'; return [t(`common.status.${k}`), tones[k]]; };
export const options = (keys, nameOf) => keys.map((k) => [k, nameOf(k)]);

// --- Form fields --------------------------------------------------------------
export const SWITCHES = ['make_predictions', 'follow_raid', 'claim_drops', 'claim_moments', 'watch_streak', 'community_goals'];
export const switchFields = () => SWITCHES.map((key) => ({ key, label: t(`rules.switch.${key}.label`), hint: t(`rules.switch.${key}.hint`), type: 'bool' }));
export const chatField = () => ({ key: 'chat', label: t('rules.chat.label'), hint: t('rules.chat.hint'), type: 'select', options: options(S.meta.chat, chatName) });
const betField = (key, more) => ({ key, label: t(`bets.field.${key}.label`), hint: t(`bets.field.${key}.hint`), ...more });
export const betFields = () => [
  betField('strategy', { type: 'select', options: options(S.meta.strategies, strategyName) }),
  betField('percentage_gap', { type: 'number', unit: '%', min: 0, max: 100, only: (b) => b.strategy === 'SMART' }),
  betField('percentage', { type: 'number', unit: '%', min: 1, max: 100 }),
  betField('max_points', { type: 'number', unit: t('common.unit.points'), min: 10, max: 250000 }),
  betField('minimum_points', { type: 'number', unit: t('common.unit.points'), min: 0 }),
  betField('stealth_mode', { type: 'bool' }),
  betField('delay_mode', { type: 'select', options: options(S.meta.delay_modes, delayModeName) }),
  betField('delay', { type: 'number', min: 0, max: 1800, step: 'any' }),
];
export const filterFields = () => [
  { key: 'by', label: t('bets.filter.measure'), type: 'select', options: options(S.meta.filter_keys, measureName) },
  { key: 'where', label: t('bets.filter.condition'), type: 'select', options: options(S.meta.conditions, conditionName) },
  { key: 'value', label: t('bets.filter.value'), type: 'number', min: 0, step: 'any' },
];

// --- Alerts -------------------------------------------------------------------
/** [key, name, fields] of every service that can carry alerts */
export const services = () => Object.entries({
  telegram: [{ key: 'token', secret: true, hint: true }, { key: 'chat_id', hint: true }, { key: 'disable_notification', type: 'bool' }],
  discord: [{ key: 'webhook_api', secret: true, hint: true }, { key: 'weekly', hint: true, type: 'bool' }],
  pushover: [{ key: 'userkey', secret: true }, { key: 'token', secret: true }, { key: 'priority', hint: true, type: 'number', min: -2, max: 1 }, { key: 'sound' }],
  gotify: [{ key: 'endpoint', secret: true, hint: true }, { key: 'priority', hint: true, type: 'number', min: 0, max: 10 }],
  matrix: [{ key: 'homeserver' }, { key: 'username' }, { key: 'password', secret: true }, { key: 'room_id' }],
  webhook: [{ key: 'endpoint', secret: true, hint: true }, { key: 'method', type: 'select', options: [['GET', 'GET'], ['POST', 'POST']] }],
}).map(([service, fields]) => [service, t(`alerts.service.${service}.name`), fields.map((f) => ({ ...f, label: t(`alerts.service.${service}.${f.key}.label`), hint: f.hint && t(`alerts.service.${service}.${f.key}.hint`) }))]);
export const USEFUL_EVENTS = ['BET_WIN', 'BET_LOSE', 'BET_FAILED', 'DROP_CLAIM', 'CHAT_MENTION', 'HEALTH_PROBLEM', 'HEALTH_OK'];
/** Events by topic: [name, icon, color, [event, …]] */
export const eventGroups = () => {
  const rest = [...S.meta.events], take = (re) => rest.filter((e) => re.test(e)).map((e) => rest.splice(rest.indexOf(e), 1)[0]);
  return [[t('alerts.group.drops'), 'redeem', 'drops', take(/^DROP/)], [t('alerts.group.bets'), 'casino', 'bets', take(/^BET/)], [t('alerts.group.points'), 'toll', 'claim', take(/^GAIN|CLAIM$|RAID/)], [t('alerts.group.channels'), 'live_tv', 'live', take(/^STREAMER/)], [t('alerts.group.health'), 'verified', 'good', take(/^HEALTH/)], [t('alerts.group.other'), 'chat', 'other', rest]].filter((g) => g[3].length);
};

// --- Sources of points ----------------------------------------------------------
export const SOURCES = ['watch', 'claim', 'streak', 'raid', 'bets', 'other'];
/** [key, name, explanation] */
export const sources = () => SOURCES.map((k) => [k, t(`common.source.${k}.name`), t(`common.source.${k}.hint`)]);
const PERIOD_KEYS = { today: 'today', 7: 'week', 30: 'month', all: 'all' };
export const PERIODS = ['today', '7', '30', 'all'];
export const periodName = (period) => t(`common.period.${PERIOD_KEYS[period]}`);
/** "points in 7 days", "points today" */
export const pointsIn = (period) => t(`common.channel.sum.${PERIOD_KEYS[period]}`);
/** For segmented(): [[value, text], …] */
export const periods = () => PERIODS.map((p) => [p, periodName(p)]);
/** Why the balance changed, as the miner writes it into its history files */
export const reasonName = (reason) => ({ Watch: t('common.source.watch.name'), Claim: t('common.source.claim.name'), Raid: t('common.source.raid.name'), 'Watch Streak': t('common.source.streak.name'), Spent: t('common.reason.spent'), Prediction: t('common.reason.bet') }[reason] ?? reason ?? '');

// --- Log ------------------------------------------------------------------------
export const isNoise = (e) => /^STREAMER_/.test(e.event) || /^(Join|Leave) IRC Chat/.test(e.msg);
/** Filters of the log: key → does this entry belong to it? The names are log.kind.<key>. */
export const LOG_KINDS = {
  main: (e) => !isNoise(e), all: () => true, points: (e) => /^GAIN|BONUS|MOMENT/.test(e.event) || /Reason: \w+\.$/.test(e.msg), bets: (e) => /^BET/.test(e.event),
  drops: (e) => /^DROP/.test(e.event) || /^(Drops?|Watch-time drop|Reward completed)\b/.test(e.msg), raids: (e) => /RAID/.test(e.event), live: (e) => /^STREAMER_/.test(e.event),
  chat: (e) => e.event === 'CHAT_MENTION', problems: (e) => /WARNING|ERROR|CRITICAL/.test(e.level) || /^HEALTH/.test(e.event),
};
/** Lines the miner writes itself: [pattern, text log.own.<key>, names of the groups]. The library's own lines are handled in say(). */
const OWN_LINES = [
  [/^Channel sync active: (\d+) channels, follow list is checked every (\d+) minutes/, 'sync', ['count', 'minutes']],
  [/^No channels yet:/, 'noChannels'],
  [/^New channel: (\S+) \((\d+) points\)/, 'channelNew', ['name', 'points']],
  [/^Channel removed: (\S+)$/, 'channelRemoved', ['name']],
  [/^Channel active again: (\S+)$/, 'channelBack', ['name']],
  [/^Channel renamed: (\S+) is now (\S+)$/, 'channelRenamed', ['name', 'to']],
  [/^Channel (\S+) does not exist or is banned$/, 'channelGone', ['name']],
  [/^Follow list could not be loaded/, 'followsFailed'],
  [/^Channel (\S+) could not be added/, 'channelFailed', ['name']],
  [/^Channel sync failed/, 'syncFailed'],
  [/^Stream playback of (\S+) recovered/, 'playbackBack', ['name']],
  [/^Drops filter: Twitch no longer knows one of the fields, the panel/, 'dropsNoAccount'],
  [/^Drops filter: Twitch no longer knows one of the fields/, 'dropsNoImages'],
  [/^Follow list not loaded, next attempt in (\d+) seconds/, 'followsRetry', ['count']],
  [/^New settings applied$/, 'settings'],
  [/^Watch-time drop found, gets priority: (.*)$/s, 'dropFound', ['campaign']],
  [/^Drop campaign without open watch-time drops, ignored: (.*)$/s, 'dropNothing', ['campaign']],
  [/^Drop makes no progress after (\d+) minutes, ignored: (.*)$/s, 'dropStuck', ['count', 'campaign']],
  [/^Drop received: (.*)$/s, 'dropReceived', ['drop']],
  [/^Reward completed, pick it up on Twitch: (.*)$/s, 'rewardDone', ['reward']],
  [/^Drop (.*) cannot be claimed, Twitch says: (.*?)\. Maybe your game account/s, 'dropRefused', ['drop', 'status']],
  [/^Drop hunter: watching (\S+) for (.*)$/s, 'hunterWatching', ['name', 'reward']],
  [/^Drop hunter: (\S+) is offline, looking/, 'hunterOffline', ['name']],
  [/^Drop hunter: (\S+) now streams something else, looking/, 'hunterOtherGame', ['name']],
  [/^Drop hunter: Twitch refuses the playback of (\S+), looking/, 'hunterBlocked', ['name']],
  [/^Drop hunter: Twitch stopped counting on (\S+) at (\d+) minutes, looking/, 'hunterStalled', ['name', 'count']],
  [/^Drop hunter: (\S+) does not take part any more, looking/, 'hunterNotPart', ['name']],
  [/^Drop hunter: (.*) not completed after (\d+) minutes on (\S+), trying another channel$/s, 'hunterNext', ['reward', 'count', 'name']],
  [/^Drop hunter: (.*) did not work out, pausing for (\d+) hours$/s, 'hunterPaused', ['reward', 'count']],
  [/^Drop hunter: (.*) is watched in full for now$/s, 'hunterRests', ['reward']],
  [/^(\w+): Twitch does not hand out the stream .*sits out for (\d+) minutes/, 'playbackRefused', ['name', 'count']],
  [/^Connection to Twitch dropped, reconnected after (\d+) s/, 'reconnected', ['count']],
  [/^Connection to Twitch has been down for (\d+) minutes, still trying \((.*)\)$/s, 'disconnectedWhy', ['count', 'reason']],
  [/^Connection to Twitch has been down for (\d+) minutes, still trying$/, 'disconnected', ['count']],
  [/^Twitch rejects the login\./, 'loginRejected'],
  [/^Streak counts: Twitch does not answer/, 'streaksOld'],
  [/^Streak of (\S+) saved, .* with a clip$/, 'streakSavedClip', ['name']],
  [/^Streak of (\S+) saved, .* with a video$/, 'streakSavedVideo', ['name']],
  [/^Streak of (\S+) at risk: Twitch does not count/, 'streakNotCounted', ['name']],
  [/^Streak of (\S+) at risk: there is no clip/, 'streakNoClip', ['name']],
  [/^Streak rescue: Twitch does not answer/, 'streakNoAnswer'],
  [/^Drops filter: Twitch refuses the request for drops/, 'dropsRefused'],
  [/^The miner has crashed: (.*)\. Restart in (\d+) seconds$/s, 'crashed', ['error', 'count']],
  [/^Health check: Watching has a problem\. The miner has stopped watching and is restarting itself now\.$/, 'healthRestart'],
  [/^Health check: Watching has a problem\. No stream is playing, and several automatic restarts did not help\./, 'healthRestartUseless'],
  [/^(\w+): message not sent \((\w+)\)$/, 'alertFailed', ['service', 'error']],
];
/** Lines of the health check name the check by its English name, which is the key in capitals. */
function sayHealth(text) {
  const [, name, broken, minutes] = text.match(/^Health check: (\w+) (?:(has a problem)|works again \(problem lasted (\d+) min\))/) ?? [], key = `system.health.check.${name?.toLowerCase()}`;
  return name && has(key) ? t(broken ? 'log.own.healthProblem' : 'log.own.healthOk', { check: t(key), count: Number(minutes) }) : null;
}
function sayOwn(text) {
  for (const [pattern, key, names = []] of OWN_LINES) {
    const m = text.match(pattern);
    if (m) return t(`log.own.${key}`, Object.fromEntries(names.map((n, i) => [n, ['count', 'minutes', 'points'].includes(n) ? Number(m[i + 1]) : m[i + 1]])));
  }
  return null;
}
/** A log line of the miner in the language of the panel; lines we do not know stay as they are. */
export function say(e) {
  const m = e.msg, at = (re) => m.match(re)?.slice(1), channel = at(/username=(\w+),/)?.[0] ?? at(/(?:^|: |→ |for |from )(\w+) \([\d.]+[kMB]? points\)/)?.[0];
  const bet = /EventPrediction/.test(m) ? at(/EventPrediction\(.*?\), title=(.*?)\)(?: - Decision: .*)?$/s)?.[0] ?? at(/EventPrediction: \w+ \(.*?\) - (.*?)(?: - Decision: .*)?$/s)?.[0] : null;
  const line = (key, params) => t(`log.say.${key}`, { channel, bet, ...params });
  const known = sayOwn(m) ?? sayHealth(m);
  if (known) return known;
  let r;
  if (channel) {
    if ((r = at(/^\+(\d+) .*Reason: (\w+)\.$/s))) return line('gain', { count: Number(r[0]), reason: has(`log.reason.${r[1]}`) ? t(`log.reason.${r[1]}`) : `(${r[1]})` });
    if (e.event === 'STREAMER_ONLINE') return line('online');
    if (e.event === 'STREAMER_OFFLINE') return line('offline');
    if (e.event === 'BONUS_CLAIM') return line('bonus');
    if (e.event === 'MOMENT_CLAIM') return line('moment');
    if ((r = at(/^Joining raid from .* to (\w+)!$/s))) return line('raid', { target: r[0] });
    if ((r = at(/have only (\d+) channel points and the minimum for bet is: (\d+)/))) return line('tooFewPoints', { points: Number(r[0]), minimum: Number(r[1]) });
    if (bet) {
      if ((r = at(/^Place the bet after: ([\d.]+)s/))) return line('betPlanned', { count: Math.round(r[0]) });
      if (/^Going to complete bet/.test(m)) return line('betNow');
      if (/^Skip betting/.test(m)) return line('betSkipped');
      if ((r = at(/ - Decision: \w+: (.*) \(\w+\) - Result: (WIN|LOSE|REFUND), \w+: (\S+)$/s))) return line(`bet${{ WIN: 'Won', LOSE: 'Lost', REFUND: 'Refunded' }[r[1]]}`, { choice: r[0], amount: short(r[2]) });
    }
  }
  if ((r = at(/^Place (\S+) channel points on: (.*?) \(\w+\), Points/s))) return line('stake', { points: short(r[0]), choice: r[1] });
  if ((r = at(/^Skip settings FilterCondition\(by=(\w+), where=(\w+), value=([\d.]+)\), current value is: ([\d.]+)/))) return line('filter', { measure: measureName(r[0].toLowerCase()), condition: conditionName(r[1]), value: num(Number(r[2])), actual: num(Number(r[3])) });
  if ((r = at(/^Failed to place bet, error: (.*)$/))) return line('betRejected', { error: r[0] });
  if (e.event === 'CHAT_MENTION' && (r = at(/^(\S+) at #?(\S+) wrote: (.*)$/s))) return line('mention', { who: r[0], where: r[1], text: r[2] });
  if (/^DROP/.test(e.event) && (r = at(/^(?:Claim|Drop:) Drop\(id=.*?, name=(.*?), benefit=(.*?), minutes/s) ?? at(/^(?:Claim|Drop:) (.*?) \((.*)\) \d+\/\d+ \([\d.]+%\)$/s))) return line(e.event === 'DROP_CLAIM' ? 'dropClaimed' : 'drop', { drop: r[0], benefit: r[1] });
  if (e.event === 'DROP_STATUS') {
    if ((r = at(/\|\s*([\d.]+)% \[(\d+)\/(\d+)\]$/))) return line('dropProgress', { percent: short(r[0]), minutes: r[1], required: r[2] });
    if ((r = at(/^Campaign: Campaign\(id=.*?, name=(.*?), game=/s) ?? at(/^Campaign: (.*?), Game: /s))) return line('campaign', { campaign: r[0] });
    if (channel && / is streaming /.test(m)) return line('forDrop');
  }
  if ((r = at(/^(Join|Leave) IRC Chat: (\S+)/))) return line(r[0] === 'Join' ? 'chatJoined' : 'chatLeft', { where: r[1] });
  if ((r = at(/^Load (\d+) followers/))) return line('followers', { count: Number(r[0]) });
  if ((r = at(/^Loading data for (\d+) streamers/))) return line('loading', { count: Number(r[0]) });
  if (/^Start session/.test(m)) return line('started');
  return m;
}
