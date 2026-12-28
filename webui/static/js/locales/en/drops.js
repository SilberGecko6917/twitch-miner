// Texts of the page "drops".
export default {
  retry: 'Try again', loading: 'Loading drops', failed: 'The drops could not be loaded.',
  on: 'on {channel}', guest: 'Guest', guestHint: 'You do not follow this channel. The miner only watches it for this drop: no chat, no bets.',
  watchFor: 'watch for {time}', progressOf: 'Progress of {name}',
  left: {
    over: 'just expired', days: { one: '{count} day left, until {date}', other: '{count} days left, until {date}' },
    hours: { one: '{count} hour left, until {date}, {time}', other: '{count} hours left, until {date}, {time}' }, soon: 'less than two hours left, until {date}, {time}',
  },

  // What is running
  now: {
    title: 'Watching right now', text: 'Drops take one slot at most, the other one stays free for points.',
    campaign: 'Campaign “{campaign}”', campaignIn: 'Campaign “{campaign}” in {game}', next: 'Next in this campaign',
    hidden: 'Twitch gives no progress for this drop right now.', hiddenSince: 'Twitch gives no progress for this drop right now. The miner has been watching this stream for {time}, Twitch may count only part of it.', estimated: 'Rough guess from the time the miner has watched. Twitch gives no progress right now.',
    notRunning: 'The miner is not running.', notRunningBefore: 'The miner is not running. These are the latest campaigns it knows.',
    noSlot: 'No campaign has a slot right now. Usually rules higher up in the priority come first.', toPriority: 'Go to priority', noneLive: 'None of your channels has a campaign right now.',
  },
  also: { title: 'Also running', titleOnly: 'Open campaigns', text: 'Comes next as soon as a slot is free for it.', done: '{minutes} of {required} minutes done' },
  account: 'A drop does not arrive? For some games you have to connect your game account at {link}.',
  empty: { title: 'No drop campaign right now', text: 'As soon as one of your favorites or followed channels has one, it appears here.', textStopped: 'The miner is not running. Once it does, you see here which campaigns it finds.' },
  need: {
    title: 'How to get drops', go: 'Go there',
    collect: { on: '“Collect drops” is on', off: '“Collect drops” is off', textOn: 'The miner claims finished drops by itself.', textOff: 'Without this setting the miner ignores drops.' },
    rule: { on: 'The rule “Drops” is number {place} in the priority', off: 'The rule “Drops” is missing in the priority', textOn: 'Channels with a running campaign get one of the two slots.', textOff: 'Without it, channels with a running campaign are not preferred.' },
    hunter: { on: 'The drop hunter is on', off: 'The drop hunter is off', textOn: 'If none of your channels offers a drop, it finds one by itself.', textOff: 'This way you only get drops on your favorites and followed channels.' },
    channel: { title: 'One of your favorites or followed channels streams a game with a running campaign', text: 'Twitch shows which campaigns there are right now. Follow a channel that streams the game.' },
    account: { title: 'Your game account is connected to Twitch', text: 'Some games only hand out drops then. The campaign on Twitch says if you need it.' },
  },

  // What can still be had, and what the hunter does about it
  open: {
    title: 'Still to get', text: 'Rewards Twitch currently gives away for watching, and what the drop hunter does to get them.',
    onlyOn: 'Only on {channels}', onlyOnThese: 'Only on these channels: {channels}', andMore: { one: '{channels} and {count} more', other: '{channels} and {count} more' }, categories: 'In {games}',
    showMore: { one: 'Show one more', other: 'Show {count} more' },
    add: 'Add channel', addName: 'Add {name}', addOne: 'Add a channel', addAll: { one: 'Add {count} missing channel', other: 'Add all {count} missing channels' },
    added: 'Favorite', addedNow: { one: '{name} is now at the end of your favorites. Save to keep it.', other: '{count} channels are now at the end of your favorites. Save to keep them.' },
    skip: 'Skip', skipName: 'Skip {name}', again: 'Hunt again', againName: 'Hunt {name} again',
  },
  // Can it still be earned, and what is in the way?
  check: {
    ok: 'Doable', tight: 'Getting tight', you: 'Your turn', unsure: 'Unclear', late: 'Out of time',
    counts: 'Twitch is counting for “{name}” here right now.', minutes: '{minutes} of {required} minutes counted.', none: 'Twitch does not report any progress yet.',
    days: '{day} of {days} days done, {minutes} of {required} minutes today.', dayDone: '{day} of {days} days done, finished for today.', again: 'It goes on: {when}.',
    startBy: 'Still works out if it goes on by {when} at the latest.',
    refused: 'Twitch currently refuses to say how far your rewards are. What you see here may be old.', answered: 'Last answer from Twitch about your rewards: {when}',
    reason: {
      late: 'There is not enough time left before the campaign ends.',
      subscription: 'This takes a new or gifted subscription first. Watching alone is not enough.',
      first: 'You have to complete another reward of this campaign first.',
      choose: 'Open a channel that takes part and click on the drops below the chat. Under “swap”, select the badge that should evolve into “{name}”. Twitch only counts the time for that one.',
      tried: { one: 'Twitch counted nothing on {count} channel. The badge is probably not selected.', other: 'Twitch counted nothing on {count} channels. The badge is probably not selected.' },
      nothing: { one: 'The miner watched {count} channel, but Twitch counted nothing. Twitch does not say why.', other: 'The miner watched {count} channels, but Twitch counted nothing. Twitch does not say why.' },
      account: 'Your game account is not linked to Twitch. Without that, the drop does not arrive in the game.',
    },
    link: 'Link account',
  },
  hunt: {
    title: 'Drop hunter', text: 'Finds channels that take part in a campaign by itself, even if you do not follow them. It watches as a guest, without chat or bets, in one slot at most and only after open streaks.',
    enabled: { label: 'Hunt drops', hint: 'Steps in when none of your channels offers the drop.' },
    state: {
      watching: 'Running on {channel}', waiting: 'Comes next as soon as a slot is free for it', waitingFor: 'Starts as soon as {channel} is live and a slot is free', waitingAny: 'Starts as soon as one of the channels is live and a slot is free',
      searching: 'Looking for a live channel that takes part', paused: 'Did not work out, next try: {when}', pausedOnly: 'Did not work out, tries again later', resting: 'Everything is watched for now, goes on: {when}', skipped: 'Skipped',
      paid: 'The miner waits until Twitch counts your subscription', off: 'The drop hunter is off', blocked: 'Needs “Collect drops” and the rule “Drops”', impossible: 'Twitch does not say where to get it', pending: 'Starts after saving',
    },
    games: {
      title: 'More games', text: 'For these games the miner hunts every drop you can get by watching, no matter on which channel.',
      label: 'Name of the game', placeholder: 'Game, as it is called on Twitch', add: 'Add', remove: 'Remove {name}', empty: 'No games added yet.', twice: '{name} is already in the list.', removed: '{name} is off the list.',
      open: 'Campaign running', nothing: 'No campaign right now', not_found: 'Not found', unknown: 'Not checked yet', pending: 'New',
      notFoundHint: 'Twitch does not know a game with this name. Write it exactly as it appears there.',
    },
    suggest: {
      title: 'Suggest games', hint: 'About once an hour the miner asks Twitch which of the most watched games have drops right now. Only games you add are hunted.',
      label: 'Games with a running drop campaign', add: 'Add {name}', more: { one: 'Show one more', other: 'Show {count} more' },
      found: 'These games have drops right now. As of {time}', nothing: 'No other games have drops right now. As of {time}', waiting: 'The miner is about to ask Twitch.', pending: 'The suggestions come after saving.',
      failed: 'Twitch did not send a list. The miner tries again later.',
    },
    languages: {
      title: 'Preferred languages', text: 'If several channels fit equally well, the drop hunter takes the language at the top first. Other languages come after these.',
      add: 'Add a language', up: 'Move {name} up', remove: 'Remove {name}',
    },
  },

  // Codes to pick up and what is already there
  codes: {
    title: 'Done, code still to pick up', text: 'First click “Claim” in your inventory on Twitch, then enter the code on the redemption page. The panel cannot see whether you have already done that.',
    done: 'Finished since {date}', redeem: 'Go to redemption page', inventory: 'Open inventory on Twitch',
    mark: 'Mark as redeemed', markName: 'Mark {name} as redeemed', marked: '{name} is marked as redeemed.', undo: 'Undo',
    unmark: 'Still open', unmarkName: '{name} is not redeemed yet', unmarked: '{name} is back with the open codes.',
    watched: 'Watched on {channels}', watchedFor: '{channel} ({time})',
  },
  earned: {
    title: 'Already collected', text: 'The miner claims finished drops by itself.', week: 'Last 7 days', noDate: 'No date', deadline: 'Deadline is over', redeemed: 'Redeemed',
    search: 'Search drop or game', allGames: 'All games', game: 'Game', filter: 'Filter by game', noMatch: 'No drop matches that.',
    empty: { title: 'Nothing collected yet', text: 'The miner picks up finished drops by itself. Then they appear here.' },
  },
};
