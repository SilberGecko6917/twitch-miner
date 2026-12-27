// Texts of the page "overview".
export default {
  watching: 'Watching', detailsOf: 'Details of {name}',
  slot: {
    noTitle: 'No title', watched: '{time} watched', bonusBar: 'Time until the next bonus', dropBar: 'Progress of the drop',
    bonusFirst: 'First bonus soon', bonusEvery: 'Bonus every 15 min', bonusDue: 'Bonus is due', bonusMinutes: 'Bonus in {count} min', bonusSeconds: 'Bonus in {count} s',
    dropHidden: 'Twitch does not show the progress', dropNeeds: '{count} min needed', dropEstimated: 'Twitch does not show the exact progress. Rough guess from the time in this stream.',
  },
  reason: {
    streak: { name: 'Streak open', why: 'Watching because a streak bonus is still open here' }, drops: { name: 'Drop running', why: 'Watching because a drop campaign is running here' },
    order: { name: 'Order', why: 'Watching because the channel is at the top of the order' }, points: { name: 'Balance', why: 'Watching because of the points balance' }, subscribed: { name: 'Subscription', why: 'Watching because your subscription earns more points here' },
  },
  free: {
    title: 'Slot is free', nobody: 'No other channel is live right now. The next one to start moves in here.',
    waiting: { one: 'One more channel is live. The miner is about to choose.', other: '{count} more channels are live. The miner is about to choose.' },
  },
  rest: {
    loading: { title: 'Almost there', text: 'As soon as all channels are loaded, you see here who gets the two slots.' },
    starting: { title: 'The miner is starting', text: 'It loads the channels in a moment.' },
    stopping: { title: 'The miner is stopping', text: 'This takes a few seconds.' },
    login: { title: 'Waiting for you to sign in', text: 'As soon as you have entered the code on Twitch, the miner fills its two slots here.' },
    error: { title: 'Nothing is being watched right now', text: 'The miner starts as soon as the settings are right.' },
    paused: { title: 'Stopped', text: 'No channel is being watched, no points are coming in.', action: 'Start the miner' },
    offline: { title: 'No connection to the miner', text: 'Last heard from: {ago}. What it is watching right now is unknown.' },
    nobody: { title: 'Nobody is live right now', text: 'Both slots are free. As soon as a channel starts, it appears here.' },
    choosing: { title: 'The miner is choosing', text: { one: '{count} channel is live. In a moment you see here who gets the two slots.', other: '{count} channels are live. In a moment you see here who gets the two slots.' } },
    rejected: { title: 'Nothing is being watched right now', text: 'The miner waits until you sign in to Twitch again.' },
    new: { title: 'Your two channels will be here soon', text: 'Twitch counts two streams at the same time at most. Here you see who has the two slots, why, and what it brings.' },
  },
  today: { nothing: 'Nothing has come in today yet.' },
  facts: {
    total: { name: 'Points in total', hint: 'Balances of all channels together' }, live: { name: 'Channels live', hint: 'Channels that are streaming right now' }, liveOf: '{live} of {total}',
    uptime: { name: 'Running for', hint: 'Time without a longer break. Restarts and updates do not count as a break.' },
  },
  daily: {
    range: 'Number of days', days: { one: '{count} day', other: '{count} days' }, sum: { one: '{sum} on the first day', other: '{sum} in {count} days, {average} on average' },
    day: 'Day', total: 'Total', loading: 'Loading points', failed: 'The chart could not be loaded.', empty: 'With the first points, a bar per day grows here.',
  },
  history: { channel: 'Channel for the history', details: 'Channel details' },
  channels: {
    intro: 'Points and their sources per channel.', since: 'Points and their sources, recorded since {date}.', search: 'Search channel',
    noMatch: 'No channel matches this choice.', empty: 'As soon as the miner has loaded channels, they appear here.',
    filter: { label: 'Filter', all: 'All {count}', live: 'Live {count}', offline: 'Offline {count}', loading: 'Loading {count}', streak: 'With streak {count}', danger: 'Streak at risk {count}' },
    sort: { action: 'Sort', live: 'Live first', name: 'Name', flames: 'Streak length' }, sortedBy: 'Sort: {name}',
    pointsIn: { today: 'Points today', 7: 'Points in 7 days', 30: 'Points in 30 days', all: 'Points in total' },
    sumIn: { today: '{points} today', 7: '{points} in 7 days', 30: '{points} in 30 days', all: '{points} in total' },
    count: { one: '{count} channel', other: '{count} channels' }, inAccount: '{points} in the account', more: 'Show {next} more of {rest}',
    channel: 'Channel', stream: 'Stream', balance: 'Balance', balanceHint: 'Current balance', sumHint: 'All sources together', caption: 'Channels with balance and sources of the points',
    ignored: 'Ignored', guest: 'Guest, only for a drop',
  },
  csv: { save: 'Save as CSV, e.g. for Excel', file: 'twitch-points-{date}.csv', channel: 'Channel', live: 'Live', points: 'Points', times: '{name} count', yes: 'yes', no: 'no' },
};
