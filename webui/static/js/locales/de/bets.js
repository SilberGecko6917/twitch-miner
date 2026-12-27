// Texts of the page "bets" and the names of the bet settings.
export default {
  strategy: { SMART: 'Smart', SMART_MONEY: 'Höchster Einzeleinsatz', MOST_VOTED: 'Meiste Teilnehmer', HIGH_ODDS: 'Höchste Quote', PERCENTAGE: 'Höchste Gewinnchance', NUMBER: 'Immer Antwort {number}' },
  delayMode: { FROM_END: 'Ende der Vorhersage', FROM_START: 'Beginn der Vorhersage', PERCENTAGE: 'Anteil der Laufzeit' },
  measure: {
    total_users: 'Teilnehmer gesamt', total_points: 'Punkte gesamt', percentage_users: 'Teilnehmeranteil der Wahl (%)', odds_percentage: 'Gewinnchance der Wahl (%)',
    odds: 'Quote der Wahl', top_points: 'Höchster Einzeleinsatz der Wahl', decision_users: 'Teilnehmer der Wahl', decision_points: 'Punkte der Wahl',
  },
  condition: { LTE: 'höchstens', LT: 'weniger als', GTE: 'mindestens', GT: 'mehr als' },
  field: {
    strategy: { label: 'Strategie', hint: 'Worauf gesetzt wird. Smart folgt der Mehrheit und nimmt bei knappem Stand die höhere Quote.' },
    percentage_gap: { label: 'Abstand für Smart', hint: 'Liegen die ersten beiden Antworten näher zusammen, zählt die höhere Quote.' },
    percentage: { label: 'Anteil pro Wette', hint: 'So viel vom Guthaben wird gesetzt.' },
    max_points: { label: 'Höchster Einsatz', hint: 'Mehr wird nie gesetzt.' },
    minimum_points: { label: 'Mindest­guthaben', hint: 'Darunter wird auf dem Kanal nicht gewettet.' },
    stealth_mode: { label: 'Unauffällig setzen', hint: 'Bleibt knapp unter dem höchsten Einsatz anderer.' },
    delay_mode: { label: 'Gerechnet ab', hint: 'Spätes Setzen nutzt mehr Informationen.' },
    delay: { label: 'Wartezeit', hint: 'Sekunden, oder bei „Anteil der Laufzeit“ ein Wert von 0 bis 1.' },
  },
  filter: { measure: 'Messwert', condition: 'Vergleich', value: 'Grenzwert' },

  retry: 'Noch mal versuchen', percent: '{n} %', seconds: 'Sekunden', idle: 'Ohne Wirkung',
  main: { label: 'Automatisch wetten', hint: 'Der Hauptschalter für alle Kanäle ohne eigene Einstellungen. Du kannst dabei Punkte verlieren: Geht eine Wette schief, ist der Einsatz weg.' },
  exception: {
    on: { title: 'Hier wird trotzdem gewettet', text: 'Diese Kanäle haben Wetten in ihren eigenen Einstellungen an.' },
    off: { title: 'Hier wird nicht gewettet', text: 'Diese Kanäle haben Wetten in ihren eigenen Einstellungen aus.' },
    rules: { title: 'Eigene Wettregeln', text: 'Bei diesen Kanälen weicht mindestens eine Regel ab.' },
  },
  offNotice: { text: 'Wetten ist aus. Die Regeln kannst du trotzdem schon einstellen, sie gelten erst nach dem Einschalten.', except: { one: 'Ausnahme: {names} wettet trotzdem, nach diesen Regeln oder den eigenen des Kanals.', other: 'Ausnahme: {names} wetten trotzdem, nach diesen Regeln oder den eigenen des Kanals.' } },

  // Results
  results: {
    title: 'Bilanz', loading: 'Bilanz wird geladen', failed: 'Die Bilanz konnte nicht geladen werden.', starting: 'Die Aufzeichnung beginnt gerade. Hier steht bald, was Wetten dir bringt.', points: '{points} Punkte',
    gain: 'Gewinn aus allen Wetten seit dem {date}', loss: 'Verlust aus allen Wetten seit dem {date}', even: 'Weder Gewinn noch Verlust aus allen Wetten seit dem {date}',
    rate: '{percent} gewonnen', share: '{won} von {played}',
    skipped: { title: 'Übersprungen', text: 'Dein Filter oder das Mindestguthaben hat es verhindert.' }, failedBets: { title: 'Fehlgeschlagen', text: 'Twitch hat die Wette abgelehnt oder die Zeit war um.' },
  },
  result: { WIN: 'gewonnen', LOSE: 'verloren', REFUND: 'erstattet' }, counted: { WIN: '{n} gewonnen', LOSE: '{n} verloren', REFUND: '{n} erstattet' },
  history: {
    title: 'Letzte Wetten', view: 'Ansicht', single: 'Einzeln', byChannel: 'Nach Kanal', more: 'Weitere {n} zeigen',
    empty: { title: 'Noch keine Wette abgeschlossen', text: 'Ergebnisse erscheinen hier von selbst.' }, entry: 'Auf „{pick}“ gesetzt, {channel}, {when}',
    note: { one: 'Aus der letzten Wette, mit gerundetem Betrag.', other: 'Aus den letzten {count} Wetten, mit gerundeten Beträgen. Die größten Ausschläge zuerst.' }, won: '{won} von {played} gewonnen', wonRefunded: '{won} von {played} gewonnen, {refunded} erstattet',
  },

  // Strategy, with one made-up prediction as an example
  plan: { title: 'Strategie', text: 'Worauf der Miner setzt, wenn ein Kanal eine Vorhersage startet.', which: 'Welche Antwort', whichHint: 'Gibt es sie bei einer Vorhersage nicht, wird Antwort 1 genommen.', number: 'Nummer der Antwort', same: 'Immer dieselbe Antwort' },
  about: {
    SMART: 'Folgt der Mehrheit. Liegen die Antworten nah beieinander, zählt die höhere Quote.', MOST_VOTED: 'Setzt auf die Antwort, für die sich die meisten Leute entscheiden.', PERCENTAGE: 'Setzt auf die Antwort, auf der die meisten Punkte liegen. Trifft öfter, bringt weniger.',
    HIGH_ODDS: 'Setzt auf die Antwort, die am meisten auszahlt. Trifft seltener, bringt dann mehr.', SMART_MONEY: 'Setzt dorthin, wo ein Einzelner am meisten gesetzt hat.', NUMBER: 'Setzt stur auf die Antwort mit einer festen Nummer, von 1 bis 8.',
  },
  example: {
    title: 'Ein Beispiel: „Schaffen wir den Endgegner?“', yes: 'Ja', no: 'Nein', voters: 'Teilnehmer', points: 'Gesetzte Punkte', odds: 'Quote', highest: 'Höchster Einsatz', pick: 'Gesetzt würde auf „{answer}“.',
    why: {
      number: 'Antwort {number}, egal was die anderen tun.', numberMissing: 'Antwort {number} gibt es hier nicht, dann wird Antwort 1 genommen.',
      close: '62 zu 38 Prozent sind {gap} Punkte Abstand, weniger als deine {limit}. Also zählt die höhere Quote.', clear: '62 zu 38 Prozent sind {gap} Punkte Abstand, mindestens deine {limit}. Also zählt die Mehrheit.',
      MOST_VOTED: 'Hier machen die meisten Leute mit.', PERCENTAGE: 'Hier liegen die meisten Punkte. Das gilt als die wahrscheinlichste Antwort.', HIGH_ODDS: 'Hier gibt es für jeden gesetzten Punkt am meisten zurück.', SMART_MONEY: 'Hier hat ein Einzelner {points} Punkte gesetzt.',
    },
  },

  // Stake and timing
  stake: {
    title: 'Einsatz', text: 'Wie viel der Miner pro Wette setzt.', math: 'So viel würde gesetzt', at: 'Bei {balance} Punkten', most: 'höchstens {points}', none: 'keine Wette',
    minimum: 'Dein Mindestguthaben ist {points}.', tooSmall: 'Unter 10 Punkten nimmt Twitch keine Wette an.', capped: '{percent} wären {points}, dein höchster Einsatz begrenzt das.', share: '{percent} des Guthabens',
    stealth: 'Unauffällig heißt: Hat niemand mehr gesetzt, bleibt der Miner ein paar Punkte unter dem höchsten Einsatz auf dieselbe Antwort.',
  },
  timing: {
    title: 'Zeitpunkt', text: 'Wann der Miner innerhalb der Laufzeit setzt.', example: 'Läuft eine Vorhersage 2 Minuten, wird nach {time} Minuten gesetzt.',
    FROM_END: { label: 'Vorlauf', hint: 'So lange vor Schluss wird gesetzt.' }, FROM_START: { label: 'Wartezeit', hint: 'So lange nach Beginn wird gesetzt.' }, PERCENTAGE: { label: 'Anteil', hint: 'Von 0 bis 1. Bei 0,5 wird nach der Hälfte der Zeit gesetzt.' }, share: 'der Zeit',
  },

  // Filter as a sentence
  only: {
    title: 'Filter', text: 'Lässt Vorhersagen aus, die dir zu groß, zu klein oder zu riskant sind.', enabled: 'Filter verwenden', enabledHint: 'Ohne Filter wird bei jeder Vorhersage gewettet.', sentence: 'Nur wetten, wenn {measure} {condition} {value} ist.', noLimit: 'Trage einen Grenzwert ab 0 ein.',
    opposite: { LTE: 'mehr als {n}', LT: '{n} oder mehr', GTE: 'weniger als {n}', GT: '{n} oder weniger' },
    skips: {
      total_users: 'Machen {limit} Leute mit, setzt der Miner nichts.', total_points: 'Liegen insgesamt {limit} Punkte im Topf, setzt der Miner nichts.', percentage_users: 'Setzen {limit} % der Leute auf dieselbe Antwort, setzt der Miner nichts.', odds_percentage: 'Liegt die Gewinnchance der Antwort bei {limit} %, setzt der Miner nichts.',
      odds: 'Liegt die Quote der Antwort bei {limit}, setzt der Miner nichts.', top_points: 'Beträgt der höchste Einsatz eines Einzelnen auf die Antwort {limit} Punkte, setzt der Miner nichts.', decision_users: 'Setzen {limit} Leute auf dieselbe Antwort, setzt der Miner nichts.', decision_points: 'Liegen {limit} Punkte auf der Antwort, setzt der Miner nichts.',
    },
  },
};
