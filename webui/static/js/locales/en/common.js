// Shared texts: frame, status, components, charts, channel details.
export default {
  loading: 'Loading',
  progress: 'Progress',
  nav: {
    label: 'Sections', more: 'More',
    overview: { title: 'Overview', intro: '' },
    channels: { title: 'Channels', intro: 'Who the miner watches and in which order.' },
    drops: { title: 'Drops', intro: 'What is running, what you can still get and what you already have.' },
    bets: { title: 'Bets', intro: 'Rules for predictions with channel points.' },
    rules: { title: 'Rules', intro: 'What gets collected and who goes first.' },
    alerts: { title: 'Alerts', intro: 'Messages to your phone or into a chat.' },
    log: { title: 'Log', intro: 'What the miner is doing right now.' },
    system: { title: 'System', intro: 'Health check, appearance, account and backup.' },
  },
  action: { cancel: 'Cancel', close: 'Close', remove: 'Remove', removeItem: 'Remove {item}', retry: 'Try again' },
  error: { signIn: 'Please sign in.', failed: 'That did not work.', unreachable: 'The panel cannot be reached right now.' },
  field: { on: 'On', off: 'Off', defaultOn: 'Default (on)', defaultOff: 'Default (off)', defaultOption: 'Default ({name})', defaultValue: 'Default: {value}', stored: 'Saved, type to replace' },
  unit: { points: 'points' },

  // Numbers and times
  short: { k: '{n}K', M: '{n}M', B: '{n}B' },
  duration: { days: '{days} d {hours} h', hours: '{hours} h {minutes} min', minutes: '{minutes} min', whole: '{hours} h' },
  ago: { now: 'just now', minutes: '{count} min ago', hours: '{count} h ago', yesterday: 'yesterday', days: '{count} days ago' },
  period: { today: 'Today', week: '7 days', month: '30 days', all: 'All time' },

  // Miner: status, start and stop
  status: {
    running: 'Running', loading: 'Loading channels', starting: 'Starting', login: 'Waiting for sign-in', stopping: 'Stopping', paused: 'Stopped', error: 'Check settings', offline: 'Not reachable',
    setUp: 'Set up', signInNeeded: 'Sign-in needed',
  },
  miner: {
    menu: 'Control the miner', start: 'Start', restart: 'Restart', stop: 'Stop',
    starting: 'The miner is starting.', restarting: 'The miner is restarting.', stopping: 'The miner is stopping.', codeComing: 'A new code will appear here in a moment.',
    restartTitle: 'Restart the miner?',
    restartText: 'It then loads all channels again and collects nothing in the meantime. Points and uptime are kept.',
    restartTextLong: {
      one: 'It then loads all channels again, which takes about {count} minute for {channels} channels. It collects nothing in the meantime. Points and uptime are kept.',
      other: 'It then loads all channels again, which takes about {count} minutes for {channels} channels. It collects nothing in the meantime. Points and uptime are kept.',
    },
    stopTitle: 'Stop the miner?', stopText: 'It collects nothing until you start it again.',
  },
  banner: {
    codeExpired: { title: 'The code has expired', text: 'Twitch codes are only valid for half an hour. Get a new one and enter it right away.', action: 'Get a new code' },
    rejected: { title: 'Twitch no longer accepts the sign-in', text: 'This happens, for example, when you change your Twitch password. The miner collects nothing until you sign in again.', action: 'Sign in again' },
    signIn: { title: 'Sign in to Twitch', text: 'Open {link} and enter this code:', copy: 'Copy code', copied: 'Code copied.', copyFailed: 'Copying did not work. Please type it in.' },
    loading: { name: 'Loading channels', title: 'Loading channels: {percent}%', step: 'Step 1 of 2: {found} of {total} found.', done: '{done} of {total} done.', next: 'Then the collecting starts.' },
    setUp: { title: 'Almost done', text: 'Enter your Twitch username and save. A code for signing in to Twitch will then appear here.', action: 'Go to username' },
    cannotStart: 'The miner cannot start',
    offline: { title: 'The miner does not answer', text: 'Run “docker compose ps” on the server to see whether it is running.' },
    health: { title: { one: 'The health check found a problem', other: 'The health check found {count} problems' }, action: 'Look at it' },
    waiting: { title: 'New settings are waiting', text: 'They apply as soon as all channels are loaded.' },
    pending: { title: 'Only active after a restart: {list}', text: 'Everything else already applies.' },
  },
  starting: 'Loading the panel',

  // Save bar
  saveBar: {
    label: 'Unsaved changes', save: 'Save', saving: 'Saving …', discard: 'Discard', done: 'Saved.',
    changes: { one: '{count} change', other: '{count} changes' }, errors: { one: 'Check {count} entry', other: 'Check {count} entries' },
  },
  conflict: {
    updated: 'Something was changed elsewhere in the meantime. This is the new state.',
    kept: 'Something was changed elsewhere in the meantime. Your changes are still here, please check them and save again.',
    both: 'Also changed there: {lists}. Saving keeps your version.',
    streamers: 'the favorites', blacklist: 'the ignored channels', priority: 'the priority',
  },

  // Points
  source: {
    watch: { name: 'Watching', hint: 'Points for watching' }, claim: { name: 'Bonus', hint: 'Bonus chests collected' }, streak: { name: 'Streak', hint: 'Watched several streams in a row' },
    raid: { name: 'Raid', hint: 'Took part in raids' }, bets: { name: 'Bets', hint: 'Winnings minus losses from predictions' },
    other: { name: 'Other', hint: 'Open stakes, redeemed rewards and points you earned yourself' },
  },
  reason: { spent: 'Spent', bet: 'Bet' },
  drop: { progress: '{minutes} of {required} min', about: 'about {minutes} of {required} min' },
  streak: {
    label: { one: 'Watch streak: {count} stream', other: 'Watch streak: {count} streams' },
    danger: '{streak}, at risk', until: '{streak}, at risk: only until {until}',
  },

  // Charts
  chart: {
    sources: 'Sources: {list}', noSources: 'No points yet', times: '{count}×',
    table: 'Values as a table', showTable: 'Show as table', keys: '{name}, use the arrow keys to step through',
    daily: 'Points per day', history: 'Points history', today: 'Today', now: 'Now',
    points: '{points} points', noData: 'No data', pointAt: '{when}: {what}', range: '{from} to {to}', before: 'and {count} before',
    mark: { streak: 'Streak', raid: 'Raid', win: 'Bet won', lose: 'Bet lost', bet: 'Bet placed', bonus: 'Bonus', watch: 'Watching', spent: 'Spent' },
    filter: { label: 'Marks in the history', streak: 'Streaks', raid: 'Raids', bets: 'Bets', bonus: 'Bonus', watch: 'Watching', spent: 'Spent' },
    column: { time: 'Time', reason: 'Reason', points: 'Points' },
  },
  history: {
    period: 'Period of the history', day: '24 h', week: '7 days', month: '30 days', year: '1 year',
    changeDay: '{change} in 24 hours', changeWeek: '{change} in 7 days', changeMonth: '{change} in 30 days', changeYear: '{change} in one year',
    loading: 'Loading the history', waiting: 'As soon as channels are loaded, you see their history here.', tooFew: 'There are not enough values for this period yet.', failed: 'The history could not be loaded.',
  },

  // Channel details
  channel: {
    guest: 'Guest', guestText: 'The miner only watches here for a drop. No chat, bets or raids.', favorite: 'Add to favorites', favoriteHint: 'Always watch this channel',
    live: 'Live', offline: 'Offline', loading: 'Loading', unknown: 'Unknown', watchingFor: 'Being watched · {time}', viewers: { one: '{count} viewer', other: '{count} viewers' },
    unknownText: 'The miner does not know this channel right now.', balance: 'points in the account', ignored: 'This channel is ignored.',
    openTwitch: 'Open on Twitch', customize: 'Customize', customizeHint: 'Own rules for this channel only', ignore: 'Ignore', ignoreHint: 'Stop watching this channel', unignore: 'Stop ignoring',
    ignoredNow: '{name} is no longer watched once you save.', unignoredNow: '{name} is back in play once you save.',
    sources: 'Where the points came from', sourcesPeriod: 'Period of the points', sourcesFailed: 'The sources of the points could not be loaded.',
    sum: { today: 'points today', week: 'points in 7 days', month: 'points in 30 days', all: 'points in total' },
  },
  list: { check: 'Check', back: 'Back to the list' },
};
