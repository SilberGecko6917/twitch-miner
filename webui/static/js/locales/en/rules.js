// Texts of the page "rules" and the names of what can be collected.
export default {
  priority: {
    STREAK: { name: 'Watch streaks', hint: 'Channels where a streak bonus is still open' },
    DROPS: { name: 'Drops', hint: 'Channels with a running drop campaign' },
    ORDER: { name: 'Order', hint: 'Your favorites from top to bottom, then followed channels' },
    SUBSCRIBED: { name: 'Subscriptions', hint: 'Channels with a points multiplier from a subscription' },
    POINTS_ASCENDING: { name: 'Fewest points first', hint: 'Evens out low balances' },
    POINTS_DESCENDING: { name: 'Most points first', hint: 'Builds up high balances' },
  },
  switch: {
    make_predictions: { label: 'Bet automatically', hint: 'Stakes channel points on predictions. The rules are under “Bets”.' },
    follow_raid: { label: 'Follow raids', hint: 'Takes part in raids and gets bonus points for it.' },
    claim_drops: { label: 'Collect drops', hint: 'Watches campaigns and claims finished drops.' },
    claim_moments: { label: 'Collect Moments', hint: 'Collects Twitch Moments automatically.' },
    watch_streak: { label: 'Keep watch streaks', hint: 'Prefers channels where a streak bonus is still open, and makes up for missed streams with a clip or the video.' },
    community_goals: { label: 'Support community goals', hint: 'Spends your points on goals of the channel.' },
  },
  chat: { label: 'Join the chat', hint: 'You then appear in the list of viewers.', ONLINE: 'When the channel is live', ALWAYS: 'Always', OFFLINE: 'Only when it is offline', NEVER: 'Never' },

  // Who comes first
  order: {
    title: 'Who comes first', text: 'Twitch counts two channels at a time at most. The miner goes through the rules from top to bottom until both slots are taken.',
    used: 'Rules, most important first', unused: 'Not used', unusedList: 'Rules that are not used', grip: 'Drag or use the arrow keys', move: 'Move {rule}, rule {place} of {total}', up: 'Move {rule} up', down: 'Move {rule} down', use: 'Use the rule “{rule}”',
    isOff: '{rule} is off.', isNow: '{rule} is now rule {place} of {total}.',
  },
  slot: {
    waiting: 'Once the miner is running, you see here which rule fills the two slots.', before: 'This was the choice under the previous rules. The miner chooses again after saving.', now: 'This is what the miner has chosen right now.',
    because: 'because of “{rule}”', guest: 'because of “{rule}”, as a guest', free: 'Still free', freeText: 'No rule has found a channel.',
  },
  state: {
    never: 'Has no effect: “{rule}” above already takes every channel that is live.', needs: 'Only works when “{setting}” is on.', full: 'Not its turn right now, both slots are taken.', none: 'No channel fits right now.',
  },
  hunter: { on: 'If none of your channels offers a drop, the {link} finds one by itself and watches there as a guest.', off: 'The {link} is off. It would also get drops on channels you do not follow.', link: 'drop hunter' },
  notice: {
    none: 'At least one rule has to be on, otherwise the miner watches nothing.', noFallback: 'Without “Order” or a points rule the miner watches nothing when none of the chosen rules fits.',
    streakNoRule: '“Keep watch streaks” is on, but only works with the rule “Watch streaks”.', streakOff: 'The rule “Watch streaks” only works when “Keep watch streaks” is on.',
    dropsNoRule: '“Collect drops” is on, but without the rule “Drops” channels with a running campaign are not preferred.', dropsOff: 'The rule “Drops” only works when “Collect drops” is on.',
    addRule: 'Switch on the rule', addOrder: 'Add “Order”', turnOn: 'Switch on',
  },
  collect: {
    title: 'What is collected', text: 'Applies to all channels without their own settings.', startup: 'Claim open drops at the start', startupHint: 'Checks the inventory at every start.',
    betsOn: 'Is on. Stake and rules are under “Bets”.', betsOff: 'Is off. You can switch it on under “Bets”.',
  },
};
