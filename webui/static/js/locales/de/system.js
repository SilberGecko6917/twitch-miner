// Texts of the page "system" and the names of log levels and colors.
export default {
  language: { title: 'Sprache', name: 'Sprache des Panels', hint: 'Gilt für alle, die dieses Panel öffnen, und für die Meldungen in Discord. „Wie das Gerät“ heißt dort Englisch.', auto: 'Wie das Gerät', de: 'Deutsch', en: 'English' },
  level: { DEBUG: 'Alles (sehr groß)', INFO: 'Normal', WARNING: 'Nur Warnungen', ERROR: 'Nur Fehler' },
  color: { RESET: 'Standard', BLACK: 'Schwarz', RED: 'Rot', GREEN: 'Grün', YELLOW: 'Gelb', BLUE: 'Blau', MAGENTA: 'Magenta', CYAN: 'Cyan', WHITE: 'Weiß' },
  // The page
  area: {
    health: { title: 'Health-Check', text: 'Läuft alles, wie es soll?' }, appearance: { title: 'Aussehen', text: 'Farben, Sprache, Name und Logo' }, account: { title: 'Konto', text: 'Twitch-Anmeldung und Passwort' }, backup: { title: 'Sicherung', text: 'Sichern, weitergeben, übernehmen' },
    logs: { title: 'Protokolldateien', text: 'Umfang, Konsole und Zeitzone' }, more: { title: 'Statistik und Sonstiges', text: 'Aufzeichnung, Version, Credits' },
  },
  health: {
    title: 'Health-Check', text: 'Der Miner prüft sich jede Minute selbst. Hält ein Problem an, bekommst du eine Meldung, und noch eine, wenn es vorbei ist. Schaut er nicht mehr zu, startet er sich selbst neu, höchstens dreimal am Tag.',
    good: 'Alles funktioniert.', problems: { one: '{count} Sache funktioniert gerade nicht.', other: '{count} Sachen funktionieren gerade nicht.' },
    since: 'Aufgefallen {ago}.', checked: 'Zuletzt geprüft {ago}.',
    waiting: { title: 'Noch kein Ergebnis', text: 'Die erste Prüfung kommt etwa eine Minute nach dem Start.', paused: 'Der Miner ist angehalten. Sobald er wieder läuft, geht die Prüfung weiter.' },
    state: { ok: 'Gut', warning: 'Prüfen', error: 'Problem', idle: 'Wartet' },
    check: { miner: 'Miner', login: 'Twitch-Anmeldung', connection: 'Live-Verbindung', twitch: 'Antworten von Twitch', watching: 'Zuschauen', points: 'Punkte', drops: 'Drops', alerts: 'Meldungen', storage: 'Speicherplatz', tasks: 'Aufgaben im Hintergrund' },
  },
  palette: { title: 'Farbe', text: 'Aus einer einzigen Farbe entsteht das ganze Panel. Du siehst jede Wahl sofort, gespeichert wird sie erst mit „Speichern“.', own: 'Eigene Farbe', pickOwn: 'Eigene Farbe wählen', primary: 'Hauptfarbe', secondary: 'Nebenfarbe', tertiary: 'Zusatzfarbe' },
  paletteColor: { violet: 'Violett', indigo: 'Indigo', blue: 'Blau', teal: 'Türkis', green: 'Grün', lime: 'Limette', yellow: 'Gelb', orange: 'Orange', red: 'Rot', pink: 'Pink' },
  variant: {
    title: 'Farbstil', expressive: { name: 'Expressiv', hint: 'Neben- und Zusatzfarbe weichen deutlich von der Hauptfarbe ab.' }, vibrant: { name: 'Lebhaft', hint: 'Alles bleibt kräftig und nah an deiner Farbe.' }, tonal: { name: 'Ruhig', hint: 'Gedämpfte Töne, wie man sie von Android kennt.' },
  },
  theme: { title: 'Hell und dunkel', name: 'Ansicht', hint: 'Gilt nur für dieses Gerät, ohne Speichern.', auto: 'Wie das Gerät', light: 'Hell', dark: 'Dunkel' },
  name: { title: 'Name und Logo', label: 'Name', hint: 'Steht in der Navigation, auf der Anmeldeseite, im Browser-Tab und als Absender der Meldungen in Discord, Pushover und Gotify.' },
  logo: {
    label: 'Logo', hint: 'PNG, JPG, WebP oder SVG. Wird automatisch verkleinert.', pick: 'Bild wählen', failed: 'Dieses Bild lässt sich nicht lesen. Am besten klappen PNG und JPG.',
    colors: 'Farben aus dem Logo', fromLogo: 'Aus deinem Logo', color: 'Farbe {number} aus dem Logo', offer: 'Soll das Panel die Farbe des Logos annehmen?', accept: 'Übernehmen',
  },
  twitch: {
    title: 'Twitch', username: 'Benutzername', usernameHint: 'Bei einem anderen Konto fragt der Miner nach einer neuen Anmeldung.', usernameExample: 'dein_twitch_name',
    signIn: 'Neu bei Twitch anmelden', signInHint: 'Verwirft die gespeicherte Anmeldung. Danach erscheint hier ein neuer Code.', ask: 'Neu bei Twitch anmelden?', askText: 'Der Miner startet neu und wartet, bis du den Code auf twitch.tv/activate eingegeben hast. Danach lädt er alle Kanäle neu.', askYes: 'Neu anmelden', done: 'Der Code erscheint gleich oben auf der Seite.',
  },
  access: {
    title: 'Zugang zum Panel', password: 'Passwort', open: 'Das Panel ist offen: Wer die Adresse kennt, kann alles ansehen und ändern.', require: 'Passwort verlangen', requireHint: 'Dann ist ohne Anmeldung nichts zu sehen.',
    on: { ask: 'Passwort wieder verlangen?', text: 'Es gilt das bisherige Passwort. Gib es zur Bestätigung ein.', yes: 'Einschalten', done: 'Das Panel verlangt wieder ein Passwort.' },
    off: { ask: 'Passwort ausschalten?', text: 'Dann kann jeder, der die Adresse kennt, alles ansehen und ändern: Kanäle, Wetten, Stopp. Schalte es nur aus, wenn das Panel nicht aus dem Internet erreichbar ist.', yes: 'Trotzdem ausschalten', done: 'Das Panel ist jetzt ohne Passwort offen.' },
    signOut: 'Abmelden', signOutHint: 'Nur auf diesem Gerät.',
  },
  password: { change: 'Passwort ändern', hint: 'Andere Geräte werden dabei abgemeldet.', current: 'Aktuelles Passwort', next: 'Neues Passwort (mindestens 10 Zeichen)', repeat: 'Neues Passwort wiederholen', yes: 'Ändern', different: 'Die neuen Passwörter sind nicht gleich.', done: 'Passwort geändert.' },
  backup: {
    title: 'Speichern', text: 'Gesichert wird, was gespeichert ist, nicht was du gerade änderst.',
    all: 'Alles sichern', allHint: 'Für dich oder einen neuen Server. Passwörter und Tokens fehlen darin.', allAction: 'Sicherung', allLabel: 'Sicherung herunterladen', allFile: 'twitch-miner-sicherung-{date}.json',
    share: 'Zum Weitergeben', shareHint: 'Aussehen, Kanäle und Regeln, ohne deinen Twitch-Namen und ohne Meldungen.', shareAction: 'Vorlage', shareLabel: 'Vorlage herunterladen', shareFile: 'twitch-miner-vorlage.json',
  },
  import: {
    title: 'Übernehmen', file: 'Aus einer Datei', hint: 'Eine Sicherung, eine Vorlage oder die run.py des normalen Twitch Miners. Du wählst danach aus, was übernommen wird.', pick: 'Datei wählen',
    ask: 'Einstellungen übernehmen?', text: 'Das ist in der Datei anders als hier:', yes: 'Übernehmen und speichern', notes: 'Nicht erkannt und ausgelassen: {list}',
    tooBig: 'Die Datei ist zu groß.', same: 'Die Datei entspricht den gespeicherten Einstellungen.', nothing: 'Bitte mindestens einen Bereich wählen.',
  },
  part: { appearance: 'Name, Logo, Farben und Sprache', username: 'Twitch-Benutzername', channels: 'Kanäle', rules: 'Sammeln', hunt: 'Drop-Jäger', bets: 'Wetten', alerts: 'Meldungen', other: 'Protokoll und Sonstiges' },
  logs: {
    files: 'Dateien', console: 'Konsole', style: 'Form der Meldungen', styleText: 'Gilt für Dateien und Konsole.',
    save: { label: 'In Dateien speichern', hint: 'Liegen auf dem Server im Ordner logs.' }, file_level: { label: 'Umfang der Dateien', hint: '„Alles“ füllt bei vielen Kanälen etwa 1 GB am Tag.' }, auto_clear: { label: 'Täglich neue Datei', hint: 'Behält die letzten 7 Dateien.' },
    console_level: { label: 'Umfang der Konsole', hint: 'Was docker logs ausgibt.' }, colored: { label: 'Farbige Konsole', hint: 'Hebt einzelne Ereignisse in der Konsole farbig hervor.' },
    less: { label: 'Kurze Meldungen', hint: 'Lässt Kanalnummern und andere Einzelheiten weg.' }, emoji: { label: 'Emojis', hint: 'Setzt vor jede Meldung ein passendes Zeichen.' }, console_username: { label: 'Benutzername in jeder Zeile', hint: 'Hilfreich, wenn mehrere Miner in dasselbe Ziel melden.' },
    time_zone: { label: 'Zeitzone', hint: 'Bestimmt auch, wann im Panel ein neuer Tag beginnt.' },
  },
  eventColors: { title: 'Farben je Ereignis', text: 'So färbt die Konsole die Zeilen ein (docker logs).', own: { zero: 'Alle in der Standardfarbe', one: '{count} mit eigener Farbe', other: '{count} mit eigener Farbe' } },
  stats: {
    title: 'Statistik', enabled: { label: 'Punkteverlauf aufzeichnen', hint: 'Nötig für die Verläufe in der Übersicht.' },
    refresh: { label: 'Altes Dashboard: Aktualisierung', hint: 'Betrifft nur die Seite des Original-Miners auf Port 5000.', unit: 'Min' }, days_ago: { label: 'Altes Dashboard: Zeitraum', hint: 'So weit reichen seine Verläufe zurück.', unit: 'Tage' },
  },
  other: {
    title: 'Sonstiges', disable_at_in_nickname: { label: 'Erwähnungen ohne @ erkennen', hint: 'Meldet auch, wenn im Chat nur dein Name fällt.' }, disable_ssl_cert_verification: { label: 'Zertifikatsprüfung abschalten', hint: 'Unsicher. Nur bei SSL-Fehlern verwenden.' },
  },
  update: {
    available: 'Update verfügbar', action: 'Aktualisieren', details: 'Details', how: 'So geht’s', later: 'Später', show: { one: '{count} Neuerung', other: '{count} Neuerungen' },
    changes: { one: '{count} Neuerung.', other: '{count} Neuerungen.' }, restart: 'Der Miner startet dabei einmal neu und lädt danach alle Kanäle. Punkte und Laufzeit bleiben erhalten.', keepsRunning: 'Der Miner läuft dabei weiter, nur das Panel startet kurz neu.',
    howTitle: 'So aktualisierst du', byHand: 'Oder von Hand', command: 'Führe das auf dem Server im Ordner des Miners aus:', copy: 'Befehl kopieren', copied: 'Befehl kopiert.', copyFailed: 'Kopieren ging nicht. Bitte abtippen.',
    buttonHint: 'Lieber mit einem Knopf hier im Panel? Den schaltest du auf dem Server einmalig ein:',
    news: 'Was ist neu?', more: { one: 'und {count} weitere', other: 'und {count} weitere' }, github: 'Auf GitHub ansehen',
    running: { title: 'Update läuft', text: 'Das dauert meist ein paar Minuten. Das Panel ist zwischendurch kurz weg und lädt sich danach selbst neu.' },
    failed: { title: 'Das Update hat nicht geklappt', short: 'Die bisherige Version läuft weiter.', text: 'Das Update hat nicht geklappt, die bisherige Version läuft weiter. Der Server meldet:' },
    stuck: { title: 'Der Server reagiert nicht auf das Update', short: 'Starte es dort von Hand.', text: 'Der Server hat auf den Knopf nicht reagiert. Starte das Update dort von Hand.' },
    current: 'Aktuell, geprüft {ago}', unknown: 'Noch nicht geprüft', done: 'Update installiert.', searching: 'Suche nach Updates …',
    search: { action: 'Nach Updates suchen', nothing: 'Du hast schon die neueste Version.', failed: 'GitHub ist gerade nicht erreichbar. Bitte später noch mal versuchen.', unknown: 'Diese Version kennt GitHub nicht, deshalb lässt sich nicht nach Updates suchen.' },
  },
  about: { title: 'Über', update: 'Update', version: 'Miner-Version', channels: 'Kanäle', uptime: 'Laufzeit ohne Pause', notRunning: 'Läuft gerade nicht', started: 'Letzter Start', unknown: 'Unbekannt' },
  links: {
    title: 'Erstellt von', author: 'Ersteller', code: 'Quellcode', codeHint: 'Das ganze Projekt auf GitHub', report: 'Problem melden', reportHint: 'Fehler und Wünsche auf GitHub',
    license: 'Lizenz', licenseHint: 'Frei zum Nutzen, Ändern und Weitergeben',
  },
  credits: {
    title: 'Credits', text: 'Dieses Projekt baut auf der Arbeit anderer auf. Danke dafür!', file: 'Alle Credits', fileHint: 'Mit Versionen, Änderungen und Lizenzen',
    part: { miner: 'Miner', origin: 'Ursprung des Miners', idea: 'Ursprüngliche Idee', playback: 'Wiedergabe für Drops', streaks: 'Vorlage zum Nachholen von Streaks', panel: 'Grundlage des Panels', font: 'Schrift Google Sans Flex', icons: 'Icons Material Symbols', colors: 'Farbberechnung' },
    twitch: 'Twitch ist eine Marke von Twitch Interactive, Inc. Dieses Projekt hat nichts mit Twitch zu tun.',
  },
};
