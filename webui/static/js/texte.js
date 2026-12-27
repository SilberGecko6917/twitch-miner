// Alle Texte und Bezeichnungen, dazu die Übersetzung der Miner-Meldungen.
import { nf } from './dom.js';
import { S } from './zustand.js';

export const T = {
  strategy: {
    SMART: 'Smart', SMART_MONEY: 'Höchster Einzeleinsatz',
    MOST_VOTED: 'Meiste Teilnehmer', HIGH_ODDS: 'Höchste Quote', PERCENTAGE: 'Höchste Gewinnchance',
    ...Object.fromEntries([1, 2, 3, 4, 5, 6, 7, 8].map((n) => [`NUMBER_${n}`, `Immer Antwort ${n}`])),
  },
  delay_mode: { FROM_END: 'Ende der Vorhersage', FROM_START: 'Beginn der Vorhersage', PERCENTAGE: 'Anteil der Laufzeit' },
  by: {
    total_users: 'Teilnehmer gesamt', total_points: 'Punkte gesamt', percentage_users: 'Teilnehmeranteil der Wahl (%)',
    odds_percentage: 'Gewinnchance der Wahl (%)', odds: 'Quote der Wahl', top_points: 'Höchster Einzeleinsatz der Wahl',
    decision_users: 'Teilnehmer der Wahl', decision_points: 'Punkte der Wahl',
  },
  where: { LTE: 'höchstens', LT: 'weniger als', GTE: 'mindestens', GT: 'mehr als' },
  chat: { ONLINE: 'Wenn der Kanal live ist', ALWAYS: 'Immer', OFFLINE: 'Nur wenn er offline ist', NEVER: 'Nie' },
  level: { DEBUG: 'Alles (sehr groß)', INFO: 'Normal', WARNING: 'Nur Warnungen', ERROR: 'Nur Fehler' },
  priority: {
    STREAK: ['Watch-Streaks', 'Kanäle, bei denen noch ein Streak-Bonus offen ist'],
    DROPS: ['Drops', 'Kanäle mit laufender Drop-Kampagne'],
    ORDER: ['Reihenfolge', 'Deine Favoriten von oben nach unten, danach gefolgte Kanäle'],
    SUBSCRIBED: ['Abos', 'Kanäle mit Punkte-Multiplikator durch ein Abo'],
    POINTS_ASCENDING: ['Wenigste Punkte zuerst', 'Gleicht niedrige Kontostände an'],
    POINTS_DESCENDING: ['Meiste Punkte zuerst', 'Baut hohe Kontostände aus'],
  },
  color: { RESET: 'Standard', BLACK: 'Schwarz', RED: 'Rot', GREEN: 'Grün', YELLOW: 'Gelb', BLUE: 'Blau', MAGENTA: 'Magenta', CYAN: 'Cyan', WHITE: 'Weiß' },
  event: {
    STREAMER_ONLINE: 'Kanal geht live', STREAMER_OFFLINE: 'Kanal geht offline', GAIN_FOR_RAID: 'Punkte durch Raid',
    GAIN_FOR_CLAIM: 'Punkte durch Bonus', GAIN_FOR_WATCH: 'Punkte durch Zuschauen', GAIN_FOR_WATCH_STREAK: 'Punkte durch Streak',
    BET_WIN: 'Wette gewonnen', BET_LOSE: 'Wette verloren', BET_REFUND: 'Wette erstattet', BET_FILTERS: 'Wette übersprungen',
    BET_GENERAL: 'Wette allgemein', BET_FAILED: 'Wette fehlgeschlagen', BET_START: 'Wette geplant', BONUS_CLAIM: 'Bonus eingesammelt',
    MOMENT_CLAIM: 'Moment eingesammelt', JOIN_RAID: 'Raid beigetreten', DROP_CLAIM: 'Drop oder Belohnung',
    DROP_STATUS: 'Drop-Fortschritt', CHAT_MENTION: 'Im Chat erwähnt',
  },
  status: {
    running: ['Läuft', 'good'], loading: ['Lädt Kanäle', 'warn'], starting: ['Startet', 'warn'], login: ['Wartet auf Anmeldung', 'warn'],
    stopping: ['Wird beendet', 'warn'], paused: ['Gestoppt', ''], error: ['Einstellungen prüfen', 'bad'], offline: ['Nicht erreichbar', 'bad'],
  },
};
export const options = (keys, texts) => keys.map((k) => [k, texts?.[k] ?? k]);


// --- Formularfelder ---
export const SWITCH_FIELDS = [
  ['make_predictions', 'Automatisch wetten', 'Setzt Kanalpunkte bei Vorhersagen. Die Regeln stehen unter „Wetten“.'],
  ['follow_raid', 'Raids folgen', 'Nimmt an Raids teil und bekommt dafür Bonuspunkte.'],
  ['claim_drops', 'Drops sammeln', 'Schaut Kampagnen und löst fertige Drops ein.'],
  ['claim_moments', 'Moments sammeln', 'Sammelt Twitch Moments automatisch ein.'],
  ['watch_streak', 'Watch-Streaks sichern', 'Bevorzugt Kanäle, bei denen ein Streak-Bonus offen ist.'],
  ['community_goals', 'Community-Ziele unterstützen', 'Gibt eigene Punkte für Ziele des Kanals aus.'],
].map(([key, label, hint]) => ({ key, label, hint, type: 'bool' }));
export const CHAT_FIELD = () => ({ key: 'chat', label: 'Chat beitreten', hint: 'Man erscheint dann in der Zuschauerliste.', type: 'select', options: options(S.meta.chat, T.chat) });
export const BET_FIELDS = () => [
  { key: 'strategy', label: 'Strategie', hint: 'Worauf gesetzt wird. Smart folgt der Mehrheit und nimmt bei knappem Stand die höhere Quote.', type: 'select', options: options(S.meta.strategies, T.strategy) },
  { key: 'percentage_gap', label: 'Abstand für Smart', hint: 'Liegen die ersten beiden Antworten näher zusammen, zählt die höhere Quote.', type: 'number', unit: '%', min: 0, max: 100, only: (b) => b.strategy === 'SMART' },
  { key: 'percentage', label: 'Anteil pro Wette', hint: 'So viel vom Guthaben wird gesetzt.', type: 'number', unit: '%', min: 1, max: 100 },
  { key: 'max_points', label: 'Höchster Einsatz', hint: 'Mehr wird nie gesetzt.', type: 'number', unit: 'Punkte', min: 10, max: 250000 },
  { key: 'minimum_points', label: 'Mindest\u00adguthaben', hint: 'Darunter wird auf dem Kanal nicht gewettet.', type: 'number', unit: 'Punkte', min: 0 },
  { key: 'stealth_mode', label: 'Unauffällig setzen', hint: 'Bleibt knapp unter dem höchsten Einsatz anderer.', type: 'bool' },
  { key: 'delay_mode', label: 'Gerechnet ab', hint: 'Spätes Setzen nutzt mehr Informationen.', type: 'select', options: options(S.meta.delay_modes, T.delay_mode) },
  { key: 'delay', label: 'Wartezeit', hint: 'Sekunden, oder bei „Anteil der Laufzeit“ ein Wert von 0 bis 1.', type: 'number', min: 0, max: 1800, step: 'any' },
];
export const FILTER_FIELDS = () => [
  { key: 'by', label: 'Messwert', type: 'select', options: options(S.meta.filter_keys, T.by) },
  { key: 'where', label: 'Vergleich', type: 'select', options: options(S.meta.conditions, T.where) },
  { key: 'value', label: 'Grenzwert', type: 'number', min: 0, step: 'any' },
];


// --- Protokoll ---
export const REASONS = { WATCH: 'fürs Zuschauen', CLAIM: 'aus dem Bonus', WATCH_STREAK: 'für den Streak', RAID: 'für den Raid', PREDICTION: 'aus einer Wette', REFUND: 'zurückerstattet' };
const RESULTS = { WIN: ['Gewonnen'], LOSE: ['Verloren'], REFUND: ['Erstattet'] };
/** Meldung des Miners auf Deutsch; unbekannte bleiben, wie sie sind. */
export function say(e) {
  const m = e.msg, at = (re) => m.match(re)?.slice(1), name = at(/username=(\w+),/)?.[0] ?? at(/(?:^|: |→ |for |from )(\w+) \([\d.]+[kMB]? points\)/)?.[0];
  const bet = /EventPrediction/.test(m) ? at(/EventPrediction\(.*?\), title=(.*?)\)(?: - Decision: .*)?$/s)?.[0] ?? at(/EventPrediction: \w+ \(.*?\) - (.*?)(?: - Decision: .*)?$/s)?.[0] : null;
  let r;
  if (name) {
    if ((r = at(/^\+(\d+) .*Reason: (\w+)\.$/s))) return `${name}: +${nf.format(r[0])} Punkte ${REASONS[r[1]] ?? `(${r[1]})`}`;
    if (e.event === 'STREAMER_ONLINE') return `${name} ist live`;
    if (e.event === 'STREAMER_OFFLINE') return `${name} ist offline`;
    if (e.event === 'BONUS_CLAIM') return `${name}: Bonus wird eingesammelt`;
    if (e.event === 'MOMENT_CLAIM') return `${name}: Moment wird eingesammelt`;
    if ((r = at(/^Joining raid from .* to (\w+)!$/s))) return `${name}: Raid zu ${r[0]} mitgemacht`;
    if ((r = at(/have only (\d+) channel points and the minimum for bet is: (\d+)/))) return `${name}: Keine Wette, ${nf.format(r[0])} Punkte sind weniger als das Mindestguthaben von ${nf.format(r[1])}`;
    if (bet) {
      if ((r = at(/^Place the bet after: ([\d.]+)s/))) return `${name}: Wette in ${nf.format(Math.round(r[0]))} Sekunden geplant: ${bet}`;
      if (/^Going to complete bet/.test(m)) return `${name}: Wette wird jetzt entschieden: ${bet}`;
      if (/^Skip betting/.test(m)) return `${name}: Wette übersprungen: ${bet}`;
      if ((r = at(/ - Decision: \w+: (.*) \(\w+\) - Result: (WIN|LOSE|REFUND), \w+: (\S+)$/s))) return `${name}: Wette ${RESULTS[r[1]][0].toLowerCase()}${r[1] === 'REFUND' ? '' : ` (${short(r[2])})`}: ${bet}, gesetzt auf ${r[0]}`;
    }
  }
  if ((r = at(/^Place (\S+) channel points on: (.*?) \(\w+\), Points/s))) return `Einsatz: ${short(r[0])} Punkte auf ${r[1]}`;
  if ((r = at(/^Skip settings FilterCondition\(by=(\w+), where=(\w+), value=([\d.]+)\), current value is: ([\d.]+)/))) return `Grund: Filter „${T.by[r[0].toLowerCase()] ?? r[0]} ${T.where[r[1]] ?? r[1]} ${nf.format(r[2])}“, tatsächlich ${nf.format(r[3])}`;
  if ((r = at(/^Failed to place bet, error: (.*)$/))) return `Wette wurde von Twitch abgelehnt: ${r[0]}`;
  if (e.event === 'CHAT_MENTION' && (r = at(/^(\S+) at #?(\S+) wrote: (.*)$/s))) return `${r[0]} erwähnt dich im Chat von ${r[1]}: ${r[2]}`;
  if (/^DROP/.test(e.event) && (r = at(/^(?:Claim|Drop:) Drop\(id=.*?, name=(.*?), benefit=(.*?), minutes/s) ?? at(/^(?:Claim|Drop:) (.*?) \((.*)\) \d+\/\d+ \([\d.]+%\)$/s))) return `${e.event === 'DROP_CLAIM' ? 'Drop eingesammelt' : 'Drop'}: ${r[0]} (${r[1]})`;
  if (e.event === 'DROP_STATUS') {
    if ((r = at(/\|\s*([\d.]+)% \[(\d+)\/(\d+)\]$/))) return `Fortschritt: ${r[0].replace('.', ',')} % (${r[1]} von ${r[2]} Minuten)`;
    if ((r = at(/^Campaign: Campaign\(id=.*?, name=(.*?), game=/s) ?? at(/^Campaign: (.*?), Game: /s))) return `Kampagne: ${r[0]}`;
    if (name && / is streaming /.test(m)) return `${name}: schaut für einen Drop`;
  }
  if ((r = at(/^(Join|Leave) IRC Chat: (\S+)/))) return `Chat ${r[0] === 'Join' ? 'beigetreten' : 'verlassen'}: ${r[1]}`;
  if ((r = at(/^Load (\d+) followers/))) return `${nf.format(r[0])} gefolgte Kanäle gefunden`;
  if ((r = at(/^Loading data for (\d+) streamers/))) return `Daten für ${nf.format(r[0])} Kanäle werden geladen`;
  if (/^Start session/.test(m)) return 'Miner gestartet';
  return m;
}

// --- Meldungen und Protokollarten ---
/** -1.23k → −1,23 Tsd. */
export const short = (text) => text.replace('.', ',').replace(/^-/, '−').replace(/k$/, ' Tsd.').replace(/M$/, ' Mio.');

export const SERVICES = [
  ['telegram', 'Telegram', [{ key: 'token', label: 'Bot-Token', hint: 'Von @BotFather', secret: true }, { key: 'chat_id', label: 'Chat-ID', hint: 'Zahl oder @kanalname' }, { key: 'disable_notification', label: 'Lautlos senden', type: 'bool' }]],
  ['discord', 'Discord', [{ key: 'webhook_api', label: 'Webhook-URL', hint: 'Servereinstellungen, Integrationen, Webhooks', secret: true }]],
  ['pushover', 'Pushover', [{ key: 'userkey', label: 'User Key', secret: true }, { key: 'token', label: 'API-Token', secret: true }, { key: 'priority', label: 'Priorität', hint: '-2 bis 1', type: 'number', min: -2, max: 1 }, { key: 'sound', label: 'Ton' }]],
  ['gotify', 'Gotify', [{ key: 'endpoint', label: 'Adresse mit Token', hint: 'https://…/message?token=…', secret: true }, { key: 'priority', label: 'Priorität', hint: '0 bis 10', type: 'number', min: 0, max: 10 }]],
  ['matrix', 'Matrix', [{ key: 'homeserver', label: 'Server' }, { key: 'username', label: 'Benutzername' }, { key: 'password', label: 'Passwort', secret: true }, { key: 'room_id', label: 'Raum-ID' }]],
  ['webhook', 'Eigener Webhook', [{ key: 'endpoint', label: 'Adresse', hint: 'Ohne eigene Parameter; Ereignis und Text werden angehängt.', secret: true }, { key: 'method', label: 'Methode', type: 'select', options: [['GET', 'GET'], ['POST', 'POST']] }]],
];
export const USEFUL = ['BET_WIN', 'BET_LOSE', 'BET_FAILED', 'DROP_CLAIM', 'CHAT_MENTION'];
export const noise = (e) => /^STREAMER_/.test(e.event) || /^(Join|Leave) IRC Chat/.test(e.msg);
export const LOG_KINDS = {
  main: ['Wichtiges', (e) => !noise(e)], all: ['Alles', () => true], points: ['Punkte', (e) => /^GAIN|BONUS|MOMENT/.test(e.event) || /Reason: \w+\.$/.test(e.msg)], bets: ['Wetten', (e) => /^BET/.test(e.event)],
  drops: ['Drops', (e) => /^DROP/.test(e.event)], raids: ['Raids', (e) => /RAID/.test(e.event)], live: ['Live und offline', (e) => /^STREAMER_/.test(e.event)],
  chat: ['Erwähnungen', (e) => e.event === 'CHAT_MENTION'], problems: ['Probleme', (e) => /WARNING|ERROR|CRITICAL/.test(e.level)],
};

// --- Herkunft der Punkte ---
export const SOURCES = [
  ['watch', 'Zuschauen', 'Punkte fürs Zuschauen'], ['claim', 'Bonus', 'Eingesammelte Bonustruhen'], ['streak', 'Streak', 'Mehrere Streams hintereinander geschaut'],
  ['raid', 'Raid', 'Teilnahme an Raids'], ['bets', 'Wetten', 'Gewinne minus Verluste aus Vorhersagen'],
  ['other', 'Andere', 'Offene Einsätze, eingelöste Belohnungen und Punkte, die du selbst verdient hast'],
];
export const REASON = { Watch: 'Zuschauen', Claim: 'Bonus', Raid: 'Raid', 'Watch Streak': 'Streak', 'Spent': 'Ausgegeben', 'Prediction': 'Wette' };
