// Texts of the page "channels".
export default {
  part: { label: 'Section', favorites: 'Favorites', followed: 'Followed', ignored: 'Ignored' },
  undo: 'Undo',
  customize: 'Customize',
  names: { one: '{names} and {count} more', other: '{names} and {count} more' },

  // Line below the name
  info: {
    live: 'Live', watching: 'Watching', check: 'Check your input',
    points: { one: '{count} point', other: '{count} points' },
    off: 'Off, never watched', unsaved: 'Joins once you save', loading: 'Loading', unknown: 'No balance yet',
    streak: 'Streak {count}', streakDanger: 'Streak {count} at risk', streakUntil: 'Streak {count}, ends {until}',
    own: { one: '{count} custom setting', other: '{count} custom settings' }, ownShort: '{count} custom',
  },

  favorites: {
    title: 'Favorites',
    text: 'The higher up, the sooner it gets watched.', textRules: 'The higher up, the sooner it gets watched. Only {rules} come first.',
    idle: 'The miner has nothing to do: switch on the followed channels or at least one favorite.',
    orderMissing: 'The order does not count right now. The rule “Order” is switched off under “Rules”.',
    orderPoints: 'The order does not count right now. Under “Rules” the points balance comes first.',
    showRules: 'Show',
    empty: { title: 'No favorites yet', text: 'Add the channels you like best above. Favorites come before all other channels.' },
    after: {
      zero: 'Then come the followed channels, sorted by the date you followed them.',
      one: 'Then comes {count} followed channel, sorted by the date you followed it.',
      other: 'Then come {count} followed channels, sorted by the date you followed them.',
    },
    afterNone: 'No other channels are watched.',
  },
  favorite: {
    move: 'Move {name}, place {place} of {total}', handle: 'Drag or use the arrow keys', handleHint: 'Arrow keys move it by one place, Home and End to the top or bottom.',
    watch: 'Watch {name}', customize: 'Customize {name}', more: 'More about {name}',
    toTop: 'Move to top', toBottom: 'Move to bottom', up: 'Move up', down: 'Move down',
    moved: '{name}: place {place} of {total}.', atTop: '{name} is already at the top.', atBottom: '{name} is already at the bottom.',
    added: '{name} is now a favorite in place {place}.', removed: '{name} is no longer a favorite.', unknown: '{name} is not a favorite.', add: 'Add',
  },
  followed: {
    title: 'Followed channels', text: 'They come after the favorites. The miner finds new follows by itself every hour, changes apply without a restart.',
    load: { label: 'Load all followed channels', hint: 'Off: only your favorites are watched.' },
    order: { label: 'Order', hint: 'Sorted by the date you followed them.', oldest: 'Oldest first', newest: 'Newest first' },
    search: 'Search followed channels', live: 'Live {count}', favorite: 'Make {name} a favorite', ignore: 'Ignore {name}',
    more: { one: 'Show {count} more', other: 'Show {count} more' },
    unsaved: 'The channels you follow appear here once you save.',
    noMatch: 'No followed channel matches “{search}”.', noLiveMatch: 'No followed channel matches “{search}” and is live.', noneLive: 'None of them is live right now.',
    allListed: 'All loaded channels are already favorites or ignored.', notLoaded: 'The channels you follow appear here as soon as the miner has loaded them.',
  },
  ignored: {
    title: 'Ignored channels', text: 'Never watched, even if you follow them.', empty: 'You are not ignoring any channel.', error: '{name}: {error}',
    advice: 'Channels that stream around the clock fill gaps and bring drops. They belong at the end of the favorites rather than here.',
    added: '{name} is ignored from now on.', removed: '{name} is no longer ignored.',
  },

  add: {
    placeholder: 'Names or links', suggestions: 'Suggestions', invalid: 'Not a valid channel name: {names}',
    favorite: {
      label: 'Channels to add to the favorites, separate several with spaces', action: 'Add', actionMany: 'Add {count}',
      done: { one: '{names} is now in place {place}.', other: '{count} favorites added: {names}' },
      isFavorite: 'Already a favorite: {names}', isIgnored: 'Ignored: {names}',
    },
    ignore: {
      label: 'Channels to ignore, separate several with spaces', action: 'Ignore', actionMany: 'Ignore {count}',
      done: { one: '{names} is ignored from now on.', other: '{names} are ignored from now on.' },
      isFavorite: 'A favorite, please remove it there first: {names}', isIgnored: 'Already ignored: {names}',
    },
  },

  // Sheet with the own settings of a channel
  custom: {
    place: 'Place {place} of {total}', placePoints: 'Place {place} of {total}, {points}',
    allDefault: 'Everything as the default', where: 'You find the defaults under {rules} and {bets}.', reset: 'Reset all to default',
    collect: 'Collecting', chat: 'Chat', bets: 'Bets',
    own: 'Custom setting', ownNumber: 'Custom value. Clear it to go back to the default.', betHint: 'Stakes points on predictions of this channel.',
    filter: {
      label: 'Filter', own: 'Custom filter', hint: 'It only bets if this condition is met.',
      hintDefault: 'It only bets if this condition is met. Default: {measure} {condition} {value}.',
    },
  },
};
