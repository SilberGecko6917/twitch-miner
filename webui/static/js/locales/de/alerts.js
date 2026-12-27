// Texts of the page "alerts" and the names of the events.
export default {
  event: {
    STREAMER_ONLINE: 'Kanal geht live', STREAMER_OFFLINE: 'Kanal geht offline', GAIN_FOR_RAID: 'Punkte durch Raid', GAIN_FOR_CLAIM: 'Punkte durch Bonus', GAIN_FOR_WATCH: 'Punkte durch Zuschauen', GAIN_FOR_WATCH_STREAK: 'Punkte durch Streak',
    BET_WIN: 'Wette gewonnen', BET_LOSE: 'Wette verloren', BET_REFUND: 'Wette erstattet', BET_FILTERS: 'Wette übersprungen', BET_GENERAL: 'Wette allgemein', BET_FAILED: 'Wette fehlgeschlagen', BET_START: 'Wette geplant',
    BONUS_CLAIM: 'Bonus eingesammelt', MOMENT_CLAIM: 'Moment eingesammelt', JOIN_RAID: 'Raid beigetreten', DROP_CLAIM: 'Drop oder Belohnung', DROP_STATUS: 'Drop-Fortschritt', CHAT_MENTION: 'Im Chat erwähnt',
    HEALTH_PROBLEM: 'Etwas funktioniert nicht', HEALTH_OK: 'Funktioniert wieder',
  },
  group: { drops: 'Drops', bets: 'Wetten', points: 'Punkte', channels: 'Kanäle', health: 'Health-Check', other: 'Sonstiges' },
  service: {
    telegram: { name: 'Telegram', token: { label: 'Bot-Token', hint: 'Von @BotFather' }, chat_id: { label: 'Chat-ID', hint: 'Zahl oder @kanalname' }, disable_notification: { label: 'Lautlos senden' } },
    discord: { name: 'Discord', webhook_api: { label: 'Webhook-URL', hint: 'Servereinstellungen, Integrationen, Webhooks' }, weekly: { label: 'Wochenbericht', hint: 'Montags um 9 Uhr: Punkte, Streaks und Drops der letzten Woche' } },
    pushover: { name: 'Pushover', userkey: { label: 'User Key' }, token: { label: 'API-Token' }, priority: { label: 'Priorität', hint: '-2 bis 1' }, sound: { label: 'Ton' } },
    gotify: { name: 'Gotify', endpoint: { label: 'Adresse mit Token', hint: 'https://…/message?token=…' }, priority: { label: 'Priorität', hint: '0 bis 10' } },
    matrix: { name: 'Matrix', homeserver: { label: 'Server' }, username: { label: 'Benutzername' }, password: { label: 'Passwort' }, room_id: { label: 'Raum-ID' } },
    webhook: { name: 'Eigener Webhook', endpoint: { label: 'Adresse', hint: 'Ohne eigene Parameter; Ereignis und Text werden angehängt.' }, method: { label: 'Methode' } },
  },
  // The page
  about: { telegram: 'Nachricht von deinem eigenen Bot', discord: 'In einen Kanal auf deinem Server', pushover: 'Push aufs Handy über die Pushover-App', gotify: 'Push über deinen eigenen Gotify-Server', matrix: 'In einen Matrix-Raum', webhook: 'Für eigene Skripte und Automationen', browser: 'Benachrichtigung auf diesem Gerät, solange das Panel offen ist' },
  status: { on: 'An', events: { zero: 'Meldet keine Ereignisse', one: 'Meldet {count} Ereignis', other: 'Meldet {count} Ereignisse' } },
  switch: 'Über {service} melden',
  switchOnFirst: 'Schalte den Dienst ein, dann kannst du die Zugangsdaten eintragen und testen.',
  // Notifications of the browser itself
  browser: {
    name: 'Dieser Browser', switch: 'In diesem Browser benachrichtigen',
    hint: 'Das Panel muss in einem Tab offen bleiben, gern im Hintergrund. Neue Ereignisse kommen dann innerhalb von etwa einer Minute an. Die Auswahl gilt nur für diesen Browser und wird sofort gespeichert.',
    check: 'Benachrichtigungen prüfen', checkHint: 'Wenn nichts erscheint, schau in die Benachrichtigungseinstellungen deines Systems, zum Beispiel nach „Nicht stören“.', show: 'Test anzeigen',
    test: 'Benachrichtigungen funktionieren in diesem Browser.', many: { one: '{count} neues Ereignis. Klick öffnet das Protokoll.', other: '{count} neue Ereignisse. Klick öffnet das Protokoll.' },
    problem: {
      insecure: 'Browser erlauben Benachrichtigungen nur auf einer sicheren Seite. Öffne das Panel mit https://.',
      unsupported: 'Dieser Browser kann aus einer offenen Seite heraus nichts anzeigen. Auf den meisten Handys ist das so. Nimm dort Telegram, Discord oder Pushover.',
      blocked: 'Benachrichtigungen sind für diese Seite blockiert. Erlaube sie in den Website-Einstellungen deines Browsers und lade das Panel neu. Bietet der Browser das nicht an, liegt es vielleicht an einem privaten Fenster oder der Zertifikatswarnung.',
      dismissed: 'Der Browser hat keine Antwort bekommen. Schalte es noch einmal ein und wähle „Zulassen“.',
    },
  },
  guide: {
    title: 'So richtest du {service} ein',
    telegram: [
      'Schreib in Telegram {bot} an, sende {command} und folge den Fragen. Am Ende bekommst du das Bot-Token.',
      'Öffne deinen neuen Bot und schick ihm irgendeine Nachricht. Vorher darf er dir nicht schreiben.',
      'Schreib {bot} an. Er antwortet mit deiner Chat-ID. Für einen Kanal fügst du den Bot dort hinzu und trägst {example} ein.',
    ],
    discord: [
      'Öffne in Discord die Servereinstellungen und dort „Integrationen“, dann „Webhooks“. Du brauchst dafür einen eigenen Server oder das Recht „Webhooks verwalten“.',
      'Leg einen neuen Webhook an und wähle den Kanal, in dem die Nachrichten stehen sollen.',
      'Klick auf „Webhook-URL kopieren“ und füge sie hier ein.',
    ],
    pushover: [
      'Leg auf {site} ein Konto an und installiere die App auf dem Handy. Nach dem Probemonat kostet sie einmalig etwas.',
      'Der User Key steht nach der Anmeldung auf der Startseite.',
      'Leg unter {site} eine Anwendung an. Dort steht danach das API-Token.',
    ],
    gotify: [
      'Öffne deinen Gotify-Server, geh auf „Apps“ und leg eine neue Anwendung an.',
      'Kopiere ihr Token und setz die Adresse so zusammen: {example}',
    ],
    matrix: [
      'Leg für den Miner am besten ein eigenes Matrix-Konto an, lade es in den Raum ein und nimm die Einladung mit ihm an.',
      'Der Server ist der Teil hinter dem Doppelpunkt im Benutzernamen, zum Beispiel {example}.',
      'Die Raum-ID beginnt mit einem Ausrufezeichen. In Element steht sie in den Raumeinstellungen unter „Erweitert“.',
    ],
    webhook: [
      'Der Miner ruft deine Adresse bei jedem Ereignis auf und hängt Ereignis und Text an: {example}',
      'Home Assistant, n8n und ähnliche Programme geben dir so eine Adresse, wenn du dort einen Webhook als Auslöser anlegst.',
    ],
  },
  example: { channel: '@kanalname', gotify: 'https://dein-server/message?token=DEIN_TOKEN' },
  access: { title: 'Zugang', check: 'Zugang prüfen', hint: 'Geht auch schon vor dem Speichern.', send: 'Test senden', sending: 'Wird gesendet', sent: 'Gesendet. Schau nach, ob die Nachricht bei {service} angekommen ist.' },
  events: {
    title: 'Ereignisse', text: { zero: 'Ohne Auswahl kommt keine Nachricht.', one: 'Bei {count} von {total} Ereignissen kommt eine Nachricht.', other: 'Bei {count} von {total} Ereignissen kommt eine Nachricht.' },
    quick: 'Schnellauswahl', useful: 'Nur Wichtiges', all: 'Alle', none: 'Keine',
    floodLive: 'Bei {count} Kanälen kommen „Kanal geht live“ und „Kanal geht offline“ sehr oft, bei jedem Neustart außerdem einmal für jeden Kanal.',
    floodPoints: 'Punkte und Boni fallen alle paar Minuten an. Das ergibt sehr viele Nachrichten.',
  },
  start: { title: 'Noch bekommst du keine Meldungen', text: 'Am schnellsten eingerichtet sind Discord und Telegram, beides dauert keine fünf Minuten.' },
};
