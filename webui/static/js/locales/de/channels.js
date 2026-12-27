// Texts of the page "channels".
export default {
  part: { label: 'Bereich', favorites: 'Favoriten', followed: 'Gefolgt', ignored: 'Ignoriert' },
  undo: 'Rückgängig',
  customize: 'Anpassen',
  names: { one: '{names} und {count} weiterer', other: '{names} und {count} weitere' },

  // Line below the name
  info: {
    live: 'Live', watching: 'Wird geschaut', check: 'Eingabe prüfen',
    points: { one: '{count} Punkt', other: '{count} Punkte' },
    off: 'Aus, wird nie geschaut', unsaved: 'Kommt nach dem Speichern dazu', loading: 'Wird geladen', unknown: 'Noch kein Kontostand',
    streak: 'Streak {count}', streakDanger: 'Streak {count} in Gefahr', streakUntil: 'Streak {count}, nur noch bis {until}',
    own: { one: '{count} eigene Einstellung', other: '{count} eigene Einstellungen' }, ownShort: '{count} eigene',
  },

  favorites: {
    title: 'Favoriten',
    text: 'Wer oben steht, kommt zuerst dran.', textRules: 'Wer oben steht, kommt zuerst dran. Nur {rules} gehen vor.',
    idle: 'Der Miner hat nichts zu tun: Schalte die gefolgten Kanäle ein oder mindestens einen Favoriten.',
    orderMissing: 'Die Reihenfolge zählt gerade nicht. Dafür fehlt unter „Sammeln“ die Regel „Reihenfolge“.',
    orderPoints: 'Die Reihenfolge zählt gerade nicht. Unter „Sammeln“ geht der Punktestand vor.',
    showRules: 'Ansehen',
    empty: { title: 'Noch keine Favoriten', text: 'Trag oben ein, wen du am liebsten schaust. Favoriten kommen vor allen anderen Kanälen dran.' },
    after: {
      zero: 'Danach kommen die gefolgten Kanäle, sortiert nach Follow-Datum.',
      one: 'Danach kommt {count} gefolgter Kanal, sortiert nach Follow-Datum.',
      other: 'Danach kommen {count} gefolgte Kanäle, sortiert nach Follow-Datum.',
    },
    afterNone: 'Andere Kanäle werden nicht geschaut.',
  },
  favorite: {
    move: '{name} verschieben, Platz {place} von {total}', handle: 'Ziehen oder Pfeiltasten', handleHint: 'Pfeiltasten verschieben um einen Platz, Pos 1 und Ende ganz nach oben oder unten.',
    watch: '{name} schauen', customize: '{name} anpassen', more: 'Mehr zu {name}',
    toTop: 'Ganz nach oben', toBottom: 'Ganz nach unten', up: 'Nach oben', down: 'Nach unten',
    moved: '{name}: Platz {place} von {total}.', atTop: '{name} steht schon ganz oben.', atBottom: '{name} steht schon ganz unten.',
    added: '{name} ist jetzt Favorit auf Platz {place}.', removed: '{name} ist kein Favorit mehr.', unknown: '{name} ist kein Favorit.', add: 'Hinzufügen',
  },
  followed: {
    title: 'Gefolgte Kanäle', text: 'Kommen nach den Favoriten dran. Neue Follows findet der Miner jede Stunde von selbst, Änderungen gelten ohne Neustart.',
    load: { label: 'Alle gefolgten Kanäle laden', hint: 'Aus: Es werden nur deine Favoriten geschaut.' },
    order: { label: 'Reihenfolge', hint: 'Sortiert nach dem Datum, an dem du gefolgt bist.', oldest: 'Älteste zuerst', newest: 'Neueste zuerst' },
    search: 'Gefolgte Kanäle suchen', live: 'Live {count}', favorite: '{name} als Favorit', ignore: '{name} ignorieren',
    more: { one: '{count} weiteren zeigen', other: '{count} weitere zeigen' },
    unsaved: 'Nach dem Speichern erscheinen hier die Kanäle, denen du folgst.',
    noMatch: 'Kein gefolgter Kanal passt zu „{search}“.', noLiveMatch: 'Kein gefolgter Kanal passt zu „{search}“ und ist live.', noneLive: 'Gerade ist keiner davon live.',
    allListed: 'Alle geladenen Kanäle sind schon Favoriten oder werden ignoriert.', notLoaded: 'Hier erscheinen die Kanäle, denen du folgst, sobald der Miner sie geladen hat.',
  },
  ignored: {
    title: 'Ignorierte Kanäle', text: 'Werden nie geschaut, auch wenn du ihnen folgst.', empty: 'Du ignorierst keinen Kanal.', error: '{name}: {error}',
    advice: 'Kanäle, die rund um die Uhr senden, füllen Lücken und bringen Drops mit. Sie gehören eher ans Ende der Favoriten als hierher.',
    added: '{name} wird ab jetzt ignoriert.', removed: '{name} wird nicht mehr ignoriert.',
  },

  add: {
    placeholder: 'Namen oder Links', suggestions: 'Vorschläge', invalid: 'Kein gültiger Kanalname: {names}',
    favorite: {
      label: 'Kanäle zu den Favoriten, mehrere mit Leerzeichen trennen', action: 'Hinzufügen', actionMany: '{count} hinzufügen',
      done: { one: '{names} steht jetzt auf Platz {place}.', other: '{count} Favoriten hinzugefügt: {names}' },
      isFavorite: 'Schon Favorit: {names}', isIgnored: 'Wird ignoriert: {names}',
    },
    ignore: {
      label: 'Kanäle ignorieren, mehrere mit Leerzeichen trennen', action: 'Ignorieren', actionMany: '{count} ignorieren',
      done: { one: '{names} wird ab jetzt ignoriert.', other: '{names} werden ab jetzt ignoriert.' },
      isFavorite: 'Ist Favorit, bitte erst dort entfernen: {names}', isIgnored: 'Wird schon ignoriert: {names}',
    },
  },

  // Sheet with the own settings of a channel
  custom: {
    place: 'Platz {place} von {total}', placePoints: 'Platz {place} von {total}, {points}',
    allDefault: 'Alles wie der Standard', where: 'Der Standard steht unter {rules} und {bets}.', reset: 'Alles auf Standard',
    collect: 'Sammeln', chat: 'Chat', bets: 'Wetten',
    own: 'Eigene Einstellung', ownNumber: 'Eigener Wert. Leeren setzt ihn auf den Standard zurück.', betHint: 'Setzt auf diesem Kanal Punkte bei Vorhersagen.',
    filter: {
      label: 'Filter', own: 'Eigener Filter', hint: 'Es wird nur gewettet, wenn diese Bedingung stimmt.',
      hintDefault: 'Es wird nur gewettet, wenn diese Bedingung stimmt. Standard: {measure} {condition} {value}.',
    },
  },
};
