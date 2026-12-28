// Texts of the page "drops".
export default {
  retry: 'Noch mal versuchen', loading: 'Drops werden geladen', failed: 'Die Drops konnten nicht geladen werden.',
  on: 'läuft auf {channel}', guest: 'Gast', guestHint: 'Du folgst dem Kanal nicht. Der Miner schaut ihn nur für diesen Drop: ohne Chat, ohne Wetten.',
  watchFor: '{time} zuschauen', progressOf: 'Fortschritt bei {name}',
  left: {
    over: 'gerade abgelaufen', days: { one: 'noch {count} Tag, bis {date}', other: 'noch {count} Tage, bis {date}' },
    hours: { one: 'noch {count} Stunde, bis {date}, {time} Uhr', other: 'noch {count} Stunden, bis {date}, {time} Uhr' }, soon: 'noch unter zwei Stunden, bis {date}, {time} Uhr',
  },

  // What is running
  now: {
    title: 'Wird gerade geschaut', text: 'Für Drops nimmt der Miner höchstens einen Platz, der andere bleibt für Punkte frei.',
    campaign: 'Aktion „{campaign}“', campaignIn: 'Aktion „{campaign}“ in {game}', next: 'Danach in dieser Aktion',
    hidden: 'Twitch nennt für diesen Drop gerade keinen Stand.', hiddenSince: 'Twitch nennt für diesen Drop gerade keinen Stand. Der Miner schaut diesen Stream seit {time}, davon zählt Twitch vielleicht nur einen Teil.', estimated: 'Grob geschätzt aus der Zeit, die der Miner zugeschaut hat. Twitch nennt gerade keinen Stand.',
    notRunning: 'Der Miner läuft gerade nicht.', notRunningBefore: 'Der Miner läuft gerade nicht. Diese Aktionen gab es zuletzt.',
    noSlot: 'Gerade bekommt keine Aktion einen Platz. Meist gehen dann Regeln vor, die im Vorrang weiter oben stehen.', toPriority: 'Zum Vorrang', noneLive: 'Gerade läuft auf keinem deiner Kanäle eine Aktion.',
  },
  also: { title: 'Läuft auch', titleOnly: 'Offene Aktionen', text: 'Kommt dran, sobald ein Platz dafür frei wird.', done: '{minutes} von {required} Minuten geschafft' },
  account: 'Kommt ein Drop nicht an? Für manche Spiele muss dein Spielkonto auf {link} verbunden sein.',
  empty: { title: 'Gerade läuft keine Drop-Aktion', text: 'Sobald einer deiner Favoriten oder gefolgten Kanäle eine hat, siehst du sie hier.', textStopped: 'Der Miner läuft gerade nicht. Danach siehst du hier, welche Aktionen er findet.' },
  need: {
    title: 'So kommst du an Drops', go: 'Dorthin',
    collect: { on: '„Drops sammeln“ ist an', off: '„Drops sammeln“ ist aus', textOn: 'Fertige Drops löst der Miner selbst ein.', textOff: 'Ohne diese Einstellung kümmert sich der Miner nicht um Drops.' },
    rule: { on: 'Die Regel „Drops“ steht im Vorrang an Stelle {place}', off: 'Die Regel „Drops“ fehlt im Vorrang', textOn: 'Kanäle mit laufender Aktion bekommen einen der zwei Plätze.', textOff: 'Ohne sie bekommen Kanäle mit laufender Aktion keinen Platz bevorzugt.' },
    hunter: { on: 'Der Drop-Jäger ist an', off: 'Der Drop-Jäger ist aus', textOn: 'Bietet keiner deiner Kanäle einen Drop, sucht er selbst einen.', textOff: 'So gibt es nur Drops auf deinen Favoriten und gefolgten Kanälen.' },
    channel: { title: 'Einer deiner Favoriten oder gefolgten Kanäle zeigt ein Spiel mit laufender Aktion', text: 'Welche Aktionen es gerade gibt, siehst du auf Twitch. Folge einem Kanal, der das Spiel streamt.' },
    account: { title: 'Dein Spielkonto ist mit Twitch verbunden', text: 'Manche Spiele geben Drops nur dann heraus. Ob es nötig ist, steht bei der Aktion auf Twitch.' },
  },

  // What can still be had, and what the hunter does about it
  open: {
    title: 'Noch zu holen', text: 'Belohnungen, die Twitch gerade fürs Zuschauen vergibt, und was der Drop-Jäger dafür tut.',
    onlyOn: 'Nur auf {channels}', onlyOnThese: 'Nur auf diesen Kanälen: {channels}', andMore: { one: '{channels} und {count} weiterem', other: '{channels} und {count} weiteren' }, categories: 'In {games}',
    showMore: { one: 'Eine weitere zeigen', other: 'Weitere {count} zeigen' },
    add: 'Kanal hinzufügen', addName: '{name} hinzufügen', addOne: 'Einen Kanal hinzufügen', addAll: { one: '{count} fehlenden Kanal hinzufügen', other: 'Alle {count} fehlenden Kanäle hinzufügen' },
    added: 'Favorit', addedNow: { one: '{name} steht am Ende deiner Favoriten. Jetzt noch speichern.', other: '{count} Kanäle stehen am Ende deiner Favoriten. Jetzt noch speichern.' },
    skip: 'Überspringen', skipName: '{name} überspringen', again: 'Wieder jagen', againName: '{name} wieder jagen',
  },
  // Can it still be earned, and what is in the way?
  check: {
    ok: 'Machbar', tight: 'Wird knapp', you: 'Du bist dran', unsure: 'Unklar', late: 'Nicht mehr zu schaffen',
    counts: 'Twitch zählt hier gerade für „{name}“.', minutes: '{minutes} von {required} Minuten gezählt.', none: 'Twitch nennt noch keinen Stand.',
    days: '{day} von {days} Tagen geschafft, heute {minutes} von {required} Minuten.', dayDone: '{day} von {days} Tagen geschafft, für heute fertig.', again: 'Weiter geht es: {when}.',
    startBy: 'Damit es noch klappt, muss es spätestens dann weitergehen: {when}.',
    refused: 'Twitch verweigert gerade die Auskunft, wie weit deine Belohnungen sind. Die Angaben hier können alt sein.', answered: 'Letzte Auskunft von Twitch zu deinen Belohnungen: {when}',
    reason: {
      late: 'Bis zum Ende der Aktion reicht die Zeit nicht mehr.',
      subscription: 'Dafür brauchst du erst ein neues oder verschenktes Abo. Nur mit Zuschauen geht es nicht.',
      first: 'Vorher musst du erst eine andere Belohnung dieser Aktion schaffen.',
      choose: 'Öffne einen Kanal, der mitmacht, und klick unter dem Chat auf die Drops. Wähl dort bei „tauschen“ das Abzeichen aus, das sich zu „{name}“ entwickeln soll. Nur dafür zählt Twitch die Zeit.',
      tried: { one: 'Auf {count} Kanal hat Twitch nichts gezählt. Wahrscheinlich ist das Abzeichen nicht ausgewählt.', other: 'Auf {count} Kanälen hat Twitch nichts gezählt. Wahrscheinlich ist das Abzeichen nicht ausgewählt.' },
      nothing: { one: 'Der Miner hat auf {count} Kanal zugeschaut, aber Twitch hat nichts gezählt. Den Grund nennt Twitch nicht.', other: 'Der Miner hat auf {count} Kanälen zugeschaut, aber Twitch hat nichts gezählt. Den Grund nennt Twitch nicht.' },
      account: 'Dein Spielkonto ist nicht mit Twitch verknüpft. Ohne das kommt der Drop nicht im Spiel an.',
    },
    link: 'Konto verknüpfen',
  },
  hunt: {
    title: 'Drop-Jäger', text: 'Sucht selbst Kanäle, die bei einer Aktion mitmachen, auch wenn du ihnen nicht folgst. Er schaut als Gast, ohne Chat und ohne Wetten, auf höchstens einem Platz und erst nach offenen Streaks.',
    enabled: { label: 'Drops jagen', hint: 'Springt ein, wenn keiner deiner Kanäle den Drop bietet.' },
    state: {
      watching: 'Läuft auf {channel}', waiting: 'Kommt dran, sobald ein Platz dafür frei ist', waitingFor: 'Kommt dran, sobald {channel} live und ein Platz frei ist', waitingAny: 'Kommt dran, sobald einer der Kanäle live und ein Platz frei ist',
      searching: 'Sucht einen passenden Live-Kanal', paused: 'Hat nicht geklappt, nächster Versuch: {when}', pausedOnly: 'Hat nicht geklappt, macht später weiter', resting: 'Gerade ist alles geschaut, weiter geht es: {when}', skipped: 'Wird übersprungen',
      paid: 'Der Miner wartet, bis Twitch dein Abo zählt', off: 'Der Drop-Jäger ist aus', blocked: 'Geht erst mit „Drops sammeln“ und der Regel „Drops“', impossible: 'Twitch sagt nicht, wo es das gibt', pending: 'Geht nach dem Speichern los',
    },
    games: {
      title: 'Weitere Spiele', text: 'Für diese Spiele jagt der Miner alle Drops, die es fürs Zuschauen gibt, egal auf welchem Kanal.',
      label: 'Name des Spiels', placeholder: 'Spiel, wie es auf Twitch heißt', add: 'Hinzufügen', remove: '{name} entfernen', empty: 'Noch kein Spiel eingetragen.', twice: '{name} steht schon in der Liste.', removed: '{name} ist jetzt aus der Liste.',
      open: 'Aktion läuft', nothing: 'Gerade keine Aktion', not_found: 'Nicht gefunden', unknown: 'Wird noch geprüft', pending: 'Neu',
      notFoundHint: 'Twitch kennt kein Spiel mit diesem Namen. Schreib ihn genau so, wie er dort steht.',
    },
    suggest: {
      title: 'Spiele vorschlagen', hint: 'Der Miner fragt Twitch etwa jede Stunde, bei welchen viel geschauten Spielen gerade Drops laufen. Gejagt werden nur Spiele, die du hinzufügst.',
      label: 'Spiele mit laufender Drop-Aktion', add: '{name} hinzufügen', more: { one: 'Eins mehr zeigen', other: '{count} mehr zeigen' },
      found: 'Hier laufen gerade Drops. Stand: {time}', nothing: 'Gerade gibt es keine weiteren Spiele mit Drops. Stand: {time}', waiting: 'Der Miner fragt gleich bei Twitch nach.', pending: 'Die Vorschläge kommen nach dem Speichern.',
      failed: 'Twitch hat keine Liste geschickt. Der Miner versucht es später noch mal.',
    },
    languages: {
      title: 'Bevorzugte Sprachen', text: 'Passen mehrere Kanäle gleich gut, nimmt der Drop-Jäger die oberste Sprache zuerst. Andere Sprachen kommen danach.',
      add: 'Sprache hinzufügen', up: '{name} nach oben', remove: '{name} entfernen',
    },
  },

  // Codes to pick up and what is already there
  codes: {
    title: 'Geschafft, Code noch abholen', text: 'Klick im Inventar auf Twitch zuerst auf „Erhalten“, dann gib den Code auf der Einlöseseite ein. Ob du das schon getan hast, weiß das Panel nicht.',
    done: 'Fertig seit {date}', redeem: 'Zur Einlöseseite', inventory: 'Inventar auf Twitch öffnen',
    mark: 'Als eingelöst markieren', markName: '{name} als eingelöst markieren', marked: '{name} ist als eingelöst markiert.', undo: 'Rückgängig',
    unmark: 'Doch offen', unmarkName: '{name} ist noch nicht eingelöst', unmarked: '{name} steht wieder bei den offenen Codes.',
    watched: 'Geschaut auf {channels}', watchedFor: '{channel} ({time})',
  },
  earned: {
    title: 'Schon eingesammelt', text: 'Fertige Drops löst der Miner selbst ein.', week: 'Letzte 7 Tage', noDate: 'Ohne Datum', deadline: 'Frist vorbei', redeemed: 'Eingelöst',
    search: 'Drop oder Spiel suchen', allGames: 'Alle Spiele', game: 'Spiel', filter: 'Nach Spiel filtern', noMatch: 'Dazu gibt es keinen Drop.',
    empty: { title: 'Noch nichts eingesammelt', text: 'Fertige Drops holt der Miner selbst ab. Danach stehen sie hier.' },
  },
};
