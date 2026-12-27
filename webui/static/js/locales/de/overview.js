// Texts of the page "overview".
export default {
  watching: 'Wird geschaut', detailsOf: 'Details zu {name}',
  slot: {
    noTitle: 'Ohne Titel', watched: '{time} geschaut', bonusBar: 'Zeit bis zum nächsten Bonus', dropBar: 'Fortschritt beim Drop',
    bonusFirst: 'Erster Bonus folgt', bonusEvery: 'Bonus alle 15 Min', bonusDue: 'Bonus ist fällig', bonusMinutes: 'Bonus in {count} Min', bonusSeconds: 'Bonus in {count} Sek',
    dropHidden: 'Twitch zeigt den Fortschritt nicht', dropNeeds: '{count} Min nötig', dropEstimated: 'Twitch zeigt den genauen Fortschritt nicht. Grob geschätzt aus der Zeit in diesem Stream.',
  },
  reason: {
    streak: { name: 'Streak offen', why: 'Wird geschaut, weil hier noch ein Streak-Bonus offen ist' }, drops: { name: 'Drop läuft', why: 'Wird geschaut, weil hier eine Drop-Kampagne läuft' },
    order: { name: 'Reihenfolge', why: 'Wird geschaut, weil der Kanal in der Reihenfolge vorne steht' }, points: { name: 'Punktestand', why: 'Wird geschaut, wegen des Punktestands' }, subscribed: { name: 'Abo', why: 'Wird geschaut, weil dein Abo hier mehr Punkte bringt' },
  },
  free: {
    title: 'Platz frei', nobody: 'Gerade ist kein weiterer Kanal live. Der nächste, der startet, rückt hier nach.',
    waiting: { one: 'Ein weiterer Kanal ist live. Der Miner wählt gleich aus.', other: '{count} weitere Kanäle sind live. Der Miner wählt gleich aus.' },
  },
  rest: {
    loading: { title: 'Gleich geht es los', text: 'Sobald alle Kanäle geladen sind, siehst du hier, wer die zwei Plätze bekommt.' },
    starting: { title: 'Der Miner startet', text: 'Gleich werden die Kanäle geladen.' },
    stopping: { title: 'Der Miner wird beendet', text: 'Das dauert ein paar Sekunden.' },
    login: { title: 'Wartet auf deine Anmeldung', text: 'Sobald du den Code bei Twitch eingegeben hast, belegt der Miner hier seine zwei Plätze.' },
    error: { title: 'Gerade wird nichts geschaut', text: 'Der Miner startet, sobald die Einstellungen stimmen.' },
    paused: { title: 'Gestoppt', text: 'Kein Kanal wird geschaut, es kommen keine Punkte dazu.', action: 'Miner starten' },
    offline: { title: 'Keine Verbindung zum Miner', text: 'Zuletzt gemeldet: {ago}. Was er gerade schaut, ist unbekannt.' },
    nobody: { title: 'Gerade ist niemand live', text: 'Beide Plätze sind frei. Sobald ein Kanal startet, erscheint er hier.' },
    choosing: { title: 'Der Miner wählt gerade aus', text: { one: '{count} Kanal ist live. Gleich siehst du hier, wer die zwei Plätze bekommt.', other: '{count} Kanäle sind live. Gleich siehst du hier, wer die zwei Plätze bekommt.' } },
    rejected: { title: 'Gerade wird nichts geschaut', text: 'Der Miner wartet, bis du dich neu bei Twitch anmeldest.' },
    new: { title: 'Hier stehen bald deine zwei Kanäle', text: 'Twitch zählt höchstens zwei Streams gleichzeitig. Hier siehst du, wer die beiden Plätze hat, warum, und was es bringt.' },
  },
  today: { nothing: 'Heute kam noch nichts dazu.' },
  facts: {
    total: { name: 'Punkte gesamt', hint: 'Kontostände aller Kanäle zusammen' }, live: { name: 'Kanäle live', hint: 'Kanäle, die gerade streamen' }, liveOf: '{live} von {total}',
    uptime: { name: 'Läuft seit', hint: 'Zeit ohne längere Pause. Neustarts und Updates zählen nicht als Pause.' },
  },
  daily: {
    range: 'Anzahl der Tage', days: { one: '{count} Tag', other: '{count} Tage' }, sum: { one: '{sum} am ersten Tag', other: '{sum} an {count} Tagen, im Schnitt {average}' },
    day: 'Tag', total: 'Summe', loading: 'Punkte werden geladen', failed: 'Das Diagramm konnte nicht geladen werden.', empty: 'Hier wächst mit den ersten Punkten ein Balken pro Tag.',
  },
  history: { channel: 'Kanal für den Verlauf', details: 'Details zum Kanal' },
  channels: {
    intro: 'Punkte und Herkunft je Kanal.', since: 'Punkte und Herkunft, aufgezeichnet seit {date}.', search: 'Kanal suchen',
    noMatch: 'Kein Kanal passt zu dieser Auswahl.', empty: 'Sobald der Miner Kanäle geladen hat, erscheinen sie hier.',
    filter: { label: 'Auswahl', all: 'Alle {count}', live: 'Live {count}', offline: 'Offline {count}', loading: 'Lädt noch {count}', streak: 'Mit Streak {count}', danger: 'Streak in Gefahr {count}' },
    sort: { action: 'Sortieren', live: 'Live zuerst', name: 'Name', flames: 'Streak-Länge' }, sortedBy: 'Sortieren: {name}',
    pointsIn: { today: 'Punkte heute', 7: 'Punkte in 7 Tagen', 30: 'Punkte in 30 Tagen', all: 'Punkte insgesamt' },
    sumIn: { today: '{points} heute', 7: '{points} in 7 Tagen', 30: '{points} in 30 Tagen', all: '{points} insgesamt' },
    count: { one: '{count} Kanal', other: '{count} Kanäle' }, inAccount: '{points} auf dem Konto', more: 'Weitere {next} von {rest} zeigen',
    channel: 'Kanal', stream: 'Stream', balance: 'Kontostand', balanceHint: 'Aktueller Kontostand', sumHint: 'Alle Quellen zusammen', caption: 'Kanäle mit Kontostand und Herkunft der Punkte',
    ignored: 'Wird ignoriert', guest: 'Gast, nur für einen Drop',
  },
  csv: { save: 'Als CSV speichern, z. B. für Excel', file: 'twitch-punkte-{date}.csv', channel: 'Kanal', live: 'Live', points: 'Punkte', times: '{name} Anzahl', yes: 'ja', no: 'nein' },
};
