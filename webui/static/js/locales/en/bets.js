// Texts of the page "bets" and the names of the bet settings.
export default {
  strategy: { SMART: 'Smart', SMART_MONEY: 'Highest single stake', MOST_VOTED: 'Most voters', HIGH_ODDS: 'Highest odds', PERCENTAGE: 'Highest chance to win', NUMBER: 'Always answer {number}' },
  delayMode: { FROM_END: 'End of the prediction', FROM_START: 'Start of the prediction', PERCENTAGE: 'Share of the duration' },
  measure: {
    total_users: 'Voters in total', total_points: 'Points in total', percentage_users: 'Share of voters for the choice (%)', odds_percentage: 'Chance of the choice (%)',
    odds: 'Odds of the choice', top_points: 'Highest single stake on the choice', decision_users: 'Voters for the choice', decision_points: 'Points on the choice',
  },
  condition: { LTE: 'at most', LT: 'less than', GTE: 'at least', GT: 'more than' },
  field: {
    strategy: { label: 'Strategy', hint: 'What to bet on. Smart follows the majority and takes the higher odds when it is close.' },
    percentage_gap: { label: 'Gap for Smart', hint: 'If the first two answers are closer together than this, the higher odds count.' },
    percentage: { label: 'Share per bet', hint: 'This much of the balance is staked.' },
    max_points: { label: 'Highest stake', hint: 'It never stakes more than this.' },
    minimum_points: { label: 'Minimum balance', hint: 'No bets on the channel below this.' },
    stealth_mode: { label: 'Stay inconspicuous', hint: 'Stays just below the highest stake of others.' },
    delay_mode: { label: 'Counted from', hint: 'Betting late uses more information.' },
    delay: { label: 'Waiting time', hint: 'Seconds, or with “Share of the duration” a value from 0 to 1.' },
  },
  filter: { measure: 'Measure', condition: 'Comparison', value: 'Limit' },

  retry: 'Try again', percent: '{n}%', seconds: 'seconds', idle: 'No effect',
  main: { label: 'Bet automatically', hint: 'The main switch for all channels without their own settings. You can lose points: if a bet goes wrong, the stake is gone.' },
  exception: {
    on: { title: 'Still betting here', text: 'These channels have bets switched on in their own settings.' },
    off: { title: 'Not betting here', text: 'These channels have bets switched off in their own settings.' },
    rules: { title: 'Own betting rules', text: 'At least one rule is different for these channels.' },
  },
  offNotice: { text: 'Betting is off. You can still set up the rules, they only count once you switch it on.', except: { one: 'Exception: {names} still bets, by these rules or the ones of the channel.', other: 'Exception: {names} still bet, by these rules or the ones of the channel.' } },

  // Results
  results: {
    title: 'Results', loading: 'Loading results', failed: 'The results could not be loaded.', starting: 'Recording has just started. You will soon see here what betting brings you.', points: '{points} points',
    gain: 'Won with all bets since {date}', loss: 'Lost with all bets since {date}', even: 'Neither won nor lost with all bets since {date}',
    rate: '{percent} won', share: '{won} of {played}',
    back: { title: '{points} back for every 100 staked', loss: 'Below 100 you lose points. From {count} bets whose stake is known.', gain: 'From 100 on you do not lose. From {count} bets whose stake is known.' },
    skipped: { title: 'Skipped', text: 'Your filter or the minimum balance prevented it.', saved: 'In {count} of them the filter saved you {points} points.', missed: 'In {count} of them the filter cost you {points} points.' }, failedBets: { title: 'Failed', text: 'Twitch refused the bet or time had run out.' },
  },
  result: { WIN: 'won', LOSE: 'lost', REFUND: 'refunded' }, counted: { WIN: '{n} won', LOSE: '{n} lost', REFUND: '{n} refunded' },
  history: {
    title: 'Latest bets', view: 'View', single: 'One by one', byChannel: 'By channel', missed: 'Not placed', more: 'Show {n} more',
    empty: { title: 'No bet finished yet', text: 'Results appear here by themselves.' }, entry: 'Bet on “{pick}”, {channel}, {when}',
    note: { one: 'From the latest bet.', other: 'From the latest {count} bets, biggest swings first. Tap a channel to see why.' }, won: '{won} of {played} won', wonRefunded: '{won} of {played} won, {refunded} refunded',
  },

  // Why bets were won, lost or not placed at all
  advice: {
    title: 'Suggestions', text: 'What would have worked better with your past bets. Nothing changes until you save.', strategy: 'Switch the strategy to “{name}”', filter: 'Only bet at odds of {condition} {value}', delay: { one: 'Bet {count} second before the end', other: 'Bet {count} seconds before the end' }, pause: 'Stop betting here',
    whyBetter: 'The same {count} predictions would have brought {then} instead of {now} points.', whyPause: '{count} bets cost {points} points altogether. That is too clear for bad luck.', whyDelay: '{late} of {tried} bets came too late because the prediction was closed early.',
    for: 'Only for {channel}', forAll: 'For all channels without rules of their own', apply: 'Use this', done: 'Entered', applied: 'Entered. It counts once you save.', note: 'Calculated from the past, that is no guarantee for the next bets.',
    waiting: 'For suggestions the miner needs {needed} finished predictions with all their numbers, so far there are {count}. It collects them by itself while betting is on.', none: { one: 'Nothing would have been clearly better with the {count} prediction so far.', other: 'Nothing would have been clearly better with the {count} predictions so far.' },
  },
  reason: { favorite: 'Favourite lost', underdog: 'Bet on the underdog', flipped: 'Odds turned after the bet', blind: 'No stakes to go by yet', canceled: 'Called off', refunded: 'Paid back' },
  why: {
    favorite: 'You were on the favourite, with a chance of {chance}. Even so it goes wrong in {lost} of the cases. That was bad luck, not a bad choice.', underdog: 'You were on the underdog. The chance was only {chance}, with odds of {odds}. Such bets lose often and have to make up for it with the high payout.',
    flipped: 'When the miner bet, your answer was in front. After that many points went to another answer, the odds changed from {odds} to {final}. Late stakes often know more.', blind: 'Nobody had staked anything when the miner bet. It had nothing to go by.',
    canceled: 'The channel called the prediction off, everybody got the stake back.', refunded: 'Twitch paid the stake back.',
  },
  missed: {
    note: 'Predictions the miner took no part in, and what the planned bet would have brought.', would: 'would have been', empty: { title: 'Nothing left out so far', text: 'If the miner does not bet, the reason appears here.' },
    filter: 'Your filter wants “{measure}” to be {condition} {limit}, it was {value}.', refused: 'Twitch refused the bet: {error}', noAnswer: 'Twitch did not answer when the bet was placed.', poor: 'The balance of {points} points was not above your minimum of {minimum}.', small: 'The stake would have been below 10 points, Twitch does not accept that.',
    late: 'The prediction was already closed when the miner wanted to bet.', offline: 'The channel counted as offline at that moment.',
  },
  detail: {
    WIN: 'Won: {points} points', LOSE: 'Lost: {points} points', REFUND: 'Stake paid back', missed: 'Not placed', why: 'Why', whyMissed: 'Why there was no bet', wouldWin: 'The planned bet would have won {points} points.', wouldLose: 'The planned bet would have lost {points} points.', wouldEven: 'The planned bet would have changed nothing.',
    answers: 'Answers', won: 'Right', yours: 'Your bet', planned: 'Would have been the bet', numbers: 'Chance {chance}, {voters} of the voters, odds {odds}.', final: 'At the end the odds were {odds}.', moment: 'As it stood when the miner decided. The chance follows from the points staked.',
    yourBet: 'Your bet', stake: 'Stake', pick: 'Answer', odds: 'Odds', strategy: 'Strategy', others: 'These strategies would have been right: {names}.', nobody: 'No strategy that looks at the numbers would have been right here.', old: 'This bet is from before the miner kept all the numbers, so there is no more to see here.',
  },
  stats: {
    title: 'All bets in detail', net: '{points} points', back: { title: 'What came back', text: 'points back for every 100 staked' }, luckier: 'Won {hits} of {count} bets, by the odds {expected} were to be expected. So the choice was at least as good as the crowd.', unluckier: 'Won {hits} of {count} bets, by the odds {expected} were to be expected. So the choice was worse than the crowd.',
    odds: { title: 'By odds', column: 'Odds' }, below: 'below {to}', between: '{from} to {to}', above: '{from} and more', wonColumn: 'Won', netColumn: 'Points', wonOf: '{won} of {played}',
    reasons: { title: 'Why bets were lost', favorite: 'The favourite lost: bad luck', underdog: 'Bet on the underdog', flipped: 'The odds turned after the bet', blind: 'Nobody had staked anything yet' },
    strategies: { title: 'What other strategies would have brought', text: { one: 'Played again with {count} prediction, with your present stake and filter.', other: 'Played again with {count} predictions, with your present stake and filter.' }, column: 'Strategy', current: '{name} (yours)' },
    rules: 'Rules for this channel', nothing: 'Stakes and odds of these bets are not known. From now on the miner keeps them.',
  },

  // Strategy, with one made-up prediction as an example
  plan: { title: 'Strategy', text: 'What the miner bets on when a channel starts a prediction.', which: 'Which answer', whichHint: 'If a prediction does not have it, answer 1 is taken.', number: 'Number of the answer', same: 'Always the same answer' },
  about: {
    SMART: 'Follows the majority. If the answers are close, the higher odds count.', MOST_VOTED: 'Bets on the answer most people choose.', PERCENTAGE: 'Bets on the answer with the most points on it. Wins more often, pays less.',
    HIGH_ODDS: 'Bets on the answer that pays the most. Wins less often, but then pays more.', SMART_MONEY: 'Bets where a single person has staked the most.', NUMBER: 'Always bets on the answer with a fixed number, from 1 to 8.',
  },
  example: {
    title: 'An example: “Will we beat the final boss?”', yes: 'Yes', no: 'No', voters: 'Voters', points: 'Points staked', odds: 'Odds', highest: 'Highest stake', pick: 'It would bet on “{answer}”.',
    why: {
      number: 'Answer {number}, no matter what the others do.', numberMissing: 'There is no answer {number} here, so answer 1 is taken.',
      close: '62 to 38 percent is a gap of {gap} points, less than your {limit}. So the higher odds count.', clear: '62 to 38 percent is a gap of {gap} points, at least your {limit}. So the majority counts.',
      MOST_VOTED: 'Most people vote for this one.', PERCENTAGE: 'Most points are on this one. That makes it the most likely answer.', HIGH_ODDS: 'This one pays back the most for every point staked.', SMART_MONEY: 'A single person has staked {points} points here.',
    },
  },

  // Stake and timing
  stake: {
    title: 'Stake', text: 'How much the miner stakes per bet.', math: 'This much would be staked', at: 'With {balance} points', most: 'at most {points}', none: 'no bet',
    minimum: 'Your minimum balance is {points}.', tooSmall: 'Twitch does not accept bets below 10 points.', capped: '{percent} would be {points}, your highest stake limits that.', share: '{percent} of the balance',
    stealth: 'Inconspicuous means: if nobody has staked more, the miner stays a few points below the highest stake on the same answer.',
  },
  timing: {
    title: 'Timing', text: 'When the miner bets while a prediction is running.', example: 'If a prediction runs for 2 minutes, the bet is placed after {time} minutes.',
    FROM_END: { label: 'Time before the end', hint: 'The bet is placed this long before it closes.' }, FROM_START: { label: 'Waiting time', hint: 'The bet is placed this long after it starts.' }, PERCENTAGE: { label: 'Share', hint: 'From 0 to 1. With 0.5 the bet is placed after half the time.' }, share: 'of the time',
  },

  // Filter as a sentence
  only: {
    title: 'Filter', text: 'Leaves out predictions that are too big, too small or too risky for you.', enabled: 'Use the filter', enabledHint: 'Without the filter it bets on every prediction.', sentence: 'Only bet if {measure} is {condition} {value}', noLimit: 'Enter a limit of 0 or more.',
    opposite: { LTE: 'more than {n}', LT: '{n} or more', GTE: 'less than {n}', GT: '{n} or less' },
    skips: {
      total_users: 'If {limit} people take part, the miner does not bet.', total_points: 'If {limit} points are staked in total, the miner does not bet.', percentage_users: 'If {limit} percent of the people choose the same answer, the miner does not bet.', odds_percentage: 'If the chance of the answer is {limit} percent, the miner does not bet.',
      odds: 'If the odds of the answer are {limit}, the miner does not bet.', top_points: 'If the highest single stake on the answer is {limit} points, the miner does not bet.', decision_users: 'If {limit} people choose the same answer, the miner does not bet.', decision_points: 'If {limit} points are on the answer, the miner does not bet.',
    },
  },
};
