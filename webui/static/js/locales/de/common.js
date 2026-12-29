// Shared texts: frame, status, components, charts, channel details.
export default {
  loading: 'Lädt',
  progress: 'Fortschritt',
  nav: {
    label: 'Bereiche', more: 'Mehr',
    overview: { title: 'Übersicht', intro: '' },
    channels: { title: 'Kanäle', intro: 'Wen der Miner schaut und in welcher Reihenfolge.' },
    drops: { title: 'Drops', intro: 'Was gerade läuft, was es noch gibt und was du schon hast.' },
    bets: { title: 'Wetten', intro: 'Regeln für Vorhersagen mit Kanalpunkten.' },
    rules: { title: 'Sammeln', intro: 'Was eingesammelt wird und wer Vorrang hat.' },
    alerts: { title: 'Meldungen', intro: 'Nachrichten aufs Handy oder in den Chat.' },
    log: { title: 'Protokoll', intro: 'Was der Miner gerade tut.' },
    system: { title: 'System', intro: 'Health-Check, Aussehen, Konto und Sicherung.' },
  },
  action: { cancel: 'Abbrechen', close: 'Schließen', remove: 'Entfernen', removeItem: '{item} entfernen', retry: 'Noch mal versuchen' },
  error: { signIn: 'Bitte anmelden.', failed: 'Das hat nicht geklappt.', unreachable: 'Das Panel ist gerade nicht erreichbar.' },
  field: { on: 'An', off: 'Aus', defaultOn: 'Standard (an)', defaultOff: 'Standard (aus)', defaultOption: 'Standard ({name})', defaultValue: 'Standard: {value}', stored: 'Gespeichert, neu eingeben' },
  unit: { points: 'Punkte' },

  // Numbers and times
  short: { k: '{n} Tsd.', M: '{n} Mio.', B: '{n} Mrd.' },
  duration: { days: '{days} T {hours} Std', hours: '{hours} Std {minutes} Min', minutes: '{minutes} Min', whole: '{hours} Std' },
  ago: { now: 'gerade eben', minutes: 'vor {count} Min', hours: 'vor {count} Std', yesterday: 'gestern', days: 'vor {count} Tagen' },
  period: { today: 'Heute', week: '7 Tage', month: '30 Tage', all: 'Insgesamt' },

  // Miner: status, start and stop
  status: {
    running: 'Läuft', loading: 'Lädt Kanäle', starting: 'Startet', login: 'Wartet auf Anmeldung', stopping: 'Wird beendet', paused: 'Gestoppt', error: 'Einstellungen prüfen', offline: 'Nicht erreichbar',
    setUp: 'Einrichten', signInNeeded: 'Anmeldung nötig',
  },
  miner: {
    menu: 'Miner steuern', start: 'Starten', restart: 'Neu starten', stop: 'Stoppen',
    starting: 'Der Miner startet.', restarting: 'Der Miner startet neu.', stopping: 'Der Miner wird gestoppt.', codeComing: 'Gleich erscheint hier ein neuer Code.',
    restartTitle: 'Miner neu starten?',
    restartText: 'Er lädt danach alle Kanäle neu. In der Zeit sammelt er nichts. Punkte und Laufzeit bleiben erhalten.',
    restartTextLong: {
      one: 'Er lädt danach alle Kanäle neu, bei {channels} Kanälen dauert das etwa {count} Minute. In der Zeit sammelt er nichts. Punkte und Laufzeit bleiben erhalten.',
      other: 'Er lädt danach alle Kanäle neu, bei {channels} Kanälen dauert das etwa {count} Minuten. In der Zeit sammelt er nichts. Punkte und Laufzeit bleiben erhalten.',
    },
    stopTitle: 'Miner stoppen?', stopText: 'Er sammelt nichts mehr, bis du ihn wieder startest.',
  },
  banner: {
    codeExpired: { title: 'Der Code ist abgelaufen', text: 'Twitch-Codes gelten nur eine halbe Stunde. Hol dir einen neuen und gib ihn gleich ein.', action: 'Neuen Code holen' },
    rejected: { title: 'Twitch nimmt die Anmeldung nicht mehr an', text: 'Das passiert zum Beispiel, wenn du dein Twitch-Passwort änderst. Bis du dich neu anmeldest, sammelt der Miner nichts.', action: 'Neu anmelden' },
    signIn: { title: 'Bei Twitch anmelden', text: 'Öffne {link} und gib diesen Code ein:', copy: 'Code kopieren', copied: 'Code kopiert.', copyFailed: 'Kopieren ging nicht. Bitte abtippen.' },
    loading: { name: 'Kanäle werden geladen', title: 'Kanäle werden geladen: {percent} %', step: 'Schritt 1 von 2: {found} von {total} gefunden.', done: '{done} von {total} fertig.', next: 'Danach geht das Sammeln los.' },
    setUp: { title: 'Fast fertig', text: 'Trage deinen Twitch-Benutzernamen ein und speichere. Danach erscheint hier ein Code für die Anmeldung bei Twitch.', action: 'Zum Benutzernamen' },
    cannotStart: 'Der Miner kann nicht starten',
    offline: { title: 'Der Miner antwortet nicht', text: 'Prüfe auf dem Server mit „docker compose ps“, ob er läuft.' },
    health: { title: { one: 'Der Health-Check hat ein Problem gefunden', other: 'Der Health-Check hat {count} Probleme gefunden' }, action: 'Ansehen' },
    waiting: { title: 'Neue Einstellungen warten', text: 'Sie gelten, sobald alle Kanäle geladen sind.' },
    pending: { title: 'Erst nach einem Neustart aktiv: {list}', text: 'Alles andere gilt schon.' },
  },
  starting: 'Panel wird geladen',

  // Save bar
  saveBar: {
    label: 'Ungespeicherte Änderungen', save: 'Speichern', saving: 'Speichert …', discard: 'Verwerfen', done: 'Gespeichert.',
    changes: { one: '{count} Änderung', other: '{count} Änderungen' }, errors: { one: '{count} Eingabe prüfen', other: '{count} Eingaben prüfen' },
  },
  conflict: {
    updated: 'Inzwischen wurde woanders etwas geändert. Hier steht jetzt der neue Stand.',
    kept: 'Inzwischen wurde woanders etwas geändert. Deine Änderungen sind noch da, bitte prüfen und noch mal speichern.',
    both: 'Auch dort geändert: {lists}. Beim Speichern gilt deine Fassung.',
    streamers: 'die Favoriten', blacklist: 'die ignorierten Kanäle', priority: 'der Vorrang',
  },

  // Points
  source: {
    watch: { name: 'Zuschauen', hint: 'Punkte fürs Zuschauen' }, claim: { name: 'Bonus', hint: 'Eingesammelte Bonustruhen' }, streak: { name: 'Streak', hint: 'Mehrere Streams hintereinander geschaut' },
    raid: { name: 'Raid', hint: 'Teilnahme an Raids' }, bets: { name: 'Wetten', hint: 'Gewinne minus Verluste aus Vorhersagen' },
    other: { name: 'Andere', hint: 'Offene Einsätze, eingelöste Belohnungen und Punkte, die du selbst verdient hast' },
  },
  reason: { spent: 'Ausgegeben', bet: 'Wette' },
  drop: { progress: '{minutes} von {required} Min', about: 'ca. {minutes} von {required} Min' },
  streak: {
    label: { one: 'Watch-Streak: {count} Stream', other: 'Watch-Streak: {count} Streams' },
    danger: '{streak}, in Gefahr', until: '{streak}, in Gefahr: nur noch bis {until}',
  },

  // Charts
  chart: {
    sources: 'Herkunft: {list}', noSources: 'Noch keine Punkte', times: '{count}×',
    table: 'Werte als Tabelle', showTable: 'Als Tabelle zeigen', keys: '{name}, mit den Pfeiltasten durchgehen',
    daily: 'Punkte pro Tag', history: 'Punkteverlauf', today: 'Heute', now: 'Jetzt',
    points: '{points} Punkte', noData: 'Keine Daten', pointAt: '{when}: {what}', range: '{from} bis {to}', before: 'und {count} davor',
    mark: { streak: 'Streak', raid: 'Raid', win: 'Wette gewonnen', lose: 'Wette verloren', bet: 'Wette gesetzt', bonus: 'Bonus', watch: 'Zuschauen', spent: 'Ausgegeben' },
    filter: { label: 'Zeichen im Verlauf', streak: 'Streaks', raid: 'Raids', bets: 'Wetten', bonus: 'Bonus', watch: 'Zuschauen', spent: 'Ausgegeben' },
    column: { time: 'Zeit', reason: 'Grund', points: 'Punkte' },
  },
  history: {
    period: 'Zeitraum des Verlaufs', day: '24 Std', week: '7 Tage', month: '30 Tage', year: '1 Jahr',
    changeDay: '{change} in 24 Stunden', changeWeek: '{change} in 7 Tagen', changeMonth: '{change} in 30 Tagen', changeYear: '{change} in einem Jahr',
    loading: 'Verlauf wird geladen', waiting: 'Sobald Kanäle geladen sind, siehst du hier ihren Verlauf.', tooFew: 'Für diesen Zeitraum gibt es noch zu wenige Messwerte.', failed: 'Der Verlauf konnte nicht geladen werden.',
  },

  // Channel details
  channel: {
    guest: 'Gast', guestText: 'Der Miner schaut hier nur für einen Drop zu. Chat, Wetten und Raids bleiben aus.', favorite: 'Zu den Favoriten', favoriteHint: 'Diesen Kanal immer schauen',
    live: 'Live', offline: 'Offline', loading: 'Lädt noch', unknown: 'Unbekannt', watchingFor: 'Wird geschaut · {time}', viewers: { one: '{count} Zuschauer', other: '{count} Zuschauer' },
    unknownText: 'Der Miner kennt diesen Kanal gerade nicht.', balance: 'Punkte auf dem Konto', ignored: 'Dieser Kanal wird ignoriert.',
    openTwitch: 'Auf Twitch öffnen', customize: 'Anpassen', customizeHint: 'Eigene Regeln nur für diesen Kanal', ignore: 'Ignorieren', ignoreHint: 'Diesen Kanal nicht mehr schauen', unignore: 'Nicht mehr ignorieren',
    ignoredNow: '{name} wird nicht mehr geschaut, sobald du speicherst.', unignoredNow: '{name} wird wieder beachtet, sobald du speicherst.',
    sources: 'Herkunft der Punkte', sourcesPeriod: 'Zeitraum der Punkte', sourcesFailed: 'Die Herkunft der Punkte konnte nicht geladen werden.',
    sum: { today: 'Punkte heute', week: 'Punkte in 7 Tagen', month: 'Punkte in 30 Tagen', all: 'Punkte insgesamt' },
  },
  list: { check: 'Prüfen', back: 'Zurück zur Liste' },
};
