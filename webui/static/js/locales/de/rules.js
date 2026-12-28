// Texts of the page "rules" and the names of what can be collected.
export default {
  priority: {
    STREAK: { name: 'Watch-Streaks', hint: 'Kanäle, bei denen noch ein Streak-Bonus offen ist' },
    DROPS: { name: 'Drops', hint: 'Kanäle mit laufender Drop-Kampagne' },
    ORDER: { name: 'Reihenfolge', hint: 'Deine Favoriten von oben nach unten, danach gefolgte Kanäle' },
    SUBSCRIBED: { name: 'Abos', hint: 'Kanäle mit Punkte-Multiplikator durch ein Abo' },
    POINTS_ASCENDING: { name: 'Wenigste Punkte zuerst', hint: 'Gleicht niedrige Kontostände an' },
    POINTS_DESCENDING: { name: 'Meiste Punkte zuerst', hint: 'Baut hohe Kontostände aus' },
  },
  switch: {
    make_predictions: { label: 'Automatisch wetten', hint: 'Setzt Kanalpunkte bei Vorhersagen. Die Regeln stehen unter „Wetten“.' },
    follow_raid: { label: 'Raids folgen', hint: 'Nimmt an Raids teil und bekommt dafür Bonuspunkte.' },
    claim_drops: { label: 'Drops sammeln', hint: 'Schaut Kampagnen und löst fertige Drops ein.' },
    claim_moments: { label: 'Moments sammeln', hint: 'Sammelt Twitch Moments automatisch ein.' },
    watch_streak: { label: 'Watch-Streaks sichern', hint: 'Bevorzugt Kanäle, bei denen ein Streak-Bonus offen ist, und holt verpasste Streams mit einem Clip oder dem Video nach.' },
    community_goals: { label: 'Community-Ziele unterstützen', hint: 'Gibt eigene Punkte für Ziele des Kanals aus.' },
  },
  chat: { label: 'Chat beitreten', hint: 'Man erscheint dann in der Zuschauerliste.', ONLINE: 'Wenn der Kanal live ist', ALWAYS: 'Immer', OFFLINE: 'Nur wenn er offline ist', NEVER: 'Nie' },

  // Who comes first
  order: {
    title: 'Wer Vorrang hat', text: 'Twitch zählt höchstens zwei Kanäle gleichzeitig. Der Miner geht die Regeln von oben nach unten durch, bis beide Plätze vergeben sind.',
    used: 'Regeln, wichtigste zuerst', unused: 'Nicht benutzt', unusedList: 'Nicht benutzte Regeln', grip: 'Ziehen oder Pfeiltasten', move: '{rule} verschieben, Regel {place} von {total}', up: '{rule} nach oben', down: '{rule} nach unten', use: 'Regel „{rule}“ benutzen',
    isOff: '{rule} ist aus.', isNow: '{rule} ist jetzt Regel {place} von {total}.',
  },
  slot: {
    waiting: 'Sobald der Miner läuft, siehst du hier, welche Regel die beiden Plätze vergibt.', before: 'So war es mit den bisherigen Regeln. Nach dem Speichern wählt der Miner neu.', now: 'So hat der Miner gerade gewählt.',
    because: 'wegen „{rule}“', guest: 'wegen „{rule}“, als Gast', free: 'Noch frei', freeText: 'Keine Regel hat einen Kanal gefunden.',
  },
  state: {
    never: 'Wirkt nicht: „{rule}“ darüber nimmt schon jeden Kanal, der live ist.', needs: 'Wirkt erst, wenn „{setting}“ an ist.', full: 'Kommt gerade nicht dran, beide Plätze sind belegt.', none: 'Gerade passt kein Kanal.',
  },
  hunter: { on: 'Bietet keiner deiner Kanäle einen Drop, sucht der {link} selbst einen und schaut dort als Gast.', off: 'Der {link} ist aus. Er würde Drops auch auf Kanälen holen, denen du nicht folgst.', link: 'Drop-Jäger' },
  notice: {
    none: 'Mindestens eine Regel muss an sein, sonst schaut der Miner nichts.', noFallback: 'Ohne „Reihenfolge“ oder eine Punkte-Regel schaut der Miner nichts, wenn gerade keine der gewählten Regeln passt.',
    streakNoRule: '„Watch-Streaks sichern“ ist an, wirkt aber erst mit der Regel „Watch-Streaks“.', streakOff: 'Die Regel „Watch-Streaks“ wirkt nur, wenn „Watch-Streaks sichern“ an ist.',
    dropsNoRule: '„Drops sammeln“ ist an, aber ohne die Regel „Drops“ bekommen Kanäle mit laufender Aktion keinen Vorrang.', dropsOff: 'Die Regel „Drops“ wirkt nur, wenn „Drops sammeln“ an ist.',
    addRule: 'Regel einschalten', addOrder: '„Reihenfolge“ dazu', turnOn: 'Einschalten',
  },
  collect: {
    title: 'Was gesammelt wird', text: 'Gilt für alle Kanäle ohne eigene Einstellungen.', startup: 'Offene Drops beim Start einlösen', startupHint: 'Prüft bei jedem Start das Inventar.',
    betsOn: 'Ist an. Einsatz und Regeln stehen unter „Wetten“.', betsOff: 'Ist aus. Einschalten kannst du es unter „Wetten“.',
  },
};
