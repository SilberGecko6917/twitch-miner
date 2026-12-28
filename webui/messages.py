"""Every sentence the backend sends to the panel, in German and English.

The miner writes keys (Message.pack) into its state file, the panel turns them into the language
of whoever is looking. Standard library only: both containers use this file.
"""
import re

LANGUAGES = ("de", "en")

TEXTS = {
    # --- Settings ---
    "switch": ("Muss an oder aus sein.", "Must be on or off."),
    "choice": ("Bitte einen Wert aus der Liste wählen.", "Please pick a value from the list."),
    "number": ("Bitte eine Zahl eingeben.", "Please enter a number."),
    "whole": ("Bitte eine ganze Zahl eingeben.", "Please enter a whole number."),
    "range": ("Muss zwischen {low} und {high} liegen.", "Must be between {low} and {high}."),
    "text": ("Bitte Text eingeben.", "Please enter text."),
    "empty": ("Darf nicht leer sein.", "Must not be empty."),
    "characters": ("Zu lang oder enthält ungültige Zeichen.", "Too long or contains invalid characters."),
    "unknown_entry": ("Enthält einen unbekannten Eintrag.", "Contains an unknown entry."),
    "name": ("Nur Buchstaben, Ziffern und _ (höchstens 25 Zeichen).", "Only letters, digits and _ (25 characters at most)."),
    "share": ("Als Anteil angeben: 0 bis 1 (0,5 = nach der Hälfte der Zeit).",
              "Enter a share from 0 to 1 (0.5 = after half of the time)."),
    "filter_missing": ("Filter fehlt.", "The filter is missing."),
    "logo": ("Bitte ein Bild wählen (PNG, höchstens 150 KB).", "Please choose an image (PNG, 150 KB at most)."),
    "color": ("Bitte eine Farbe wie #9146ff wählen.", "Please choose a color like #9146ff."),
    "one_rule": ("Mindestens eine Regel auswählen.", "Choose at least one rule."),
    "time_zone": ("Unbekannte Zeitzone, z. B. Europe/Berlin.", "Unknown time zone. Example: Europe/Berlin."),
    "url": ("Muss mit http:// oder https:// beginnen.", "Must start with http:// or https://."),
    "chat_id": ("Eine Zahl oder @kanalname.", "A number or @channelname."),
    "homeserver": ("Nur der Servername, z. B. matrix.org.", "Only the server name, for example matrix.org."),
    "listed_twice": ("{name} steht schon in der Liste.", "{name} is already on the list."),
    "one_channel": ("Ohne gefolgte Kanäle muss mindestens ein Streamer aktiv sein.",
                    "Without followed channels, at least one streamer must be active."),
    "other_server": ("Für einen anderen Server bitte neu eingeben.", "Please enter this again for a different server."),
    "too_many": ("Höchstens {limit} Einträge.", "{limit} entries at most."),
    # --- Saving and importing ---
    "invalid_input": ("Einige Eingaben stimmen noch nicht.", "Some entries are not right yet."),
    "missing_input": ("Einige Eingaben fehlen noch.", "Some entries are still missing."),
    "changed_elsewhere": ("Die Einstellungen wurden inzwischen woanders geändert. Bitte die Seite neu laden.",
                          "The settings were changed somewhere else in the meantime. Please reload the page."),
    "bad_runpy": ("Die Datei ist keine gültige run.py.", "This file is not a valid run.py."),
    "no_miner": ("In der Datei steht kein Twitch Channel Points Miner.", "There is no Twitch Channel Points Miner in this file."),
    "bad_backup": ("Das ist keine gültige Sicherung.", "This is not a valid backup."),
    "no_settings": ("In der Datei stehen keine Einstellungen für den Miner.", "There are no miner settings in this file."),
    "does_not_fit": ("Die Datei passt nicht. {path}: {problem}", "This file does not fit. {path}: {problem}"),
    "nameless_channel": ("ein Kanal ohne lesbaren Namen", "a channel without a readable name"),
    # --- Signing in ---
    "sign_in": ("Bitte anmelden.", "Please sign in."),
    "wait": ("Zu viele Versuche. Bitte {seconds} Sekunden warten.", "Too many attempts. Please wait {seconds} seconds."),
    "busy": ("Gerade laufen schon andere Versuche. Bitte gleich noch einmal probieren.",
             "Other attempts are being checked right now. Please try again in a moment."),
    "wrong_password": ("Das Passwort stimmt nicht.", "This password is not correct."),
    "short_password": ("Das neue Passwort braucht mindestens 10 Zeichen.", "The new password needs at least 10 characters."),
    # --- Test messages ---
    "test_message": ("Testnachricht vom Twitch Miner: Die Benachrichtigungen funktionieren.",
                     "Test message from Twitch Miner: notifications are working."),
    "service_slow": ("Der Dienst hat nicht rechtzeitig geantwortet.", "The service did not answer in time."),
    "service_unreachable": ("Der Dienst ist nicht erreichbar. Stimmt die Adresse?", "The service cannot be reached. Is the address correct?"),
    "service_refused": ("Der Dienst hat die Nachricht abgelehnt (Fehler {status}). Stimmen die Zugangsdaten?",
                        "The service refused the message (error {status}). Are the credentials correct?"),
    "service_limit": ("Zu viele Nachrichten in kurzer Zeit. Bitte später noch einmal versuchen.",
                      "Too many messages in a short time. Please try again later."),
    "service_error": ("Der Dienst meldet einen Fehler ({status}).", "The service reports an error ({status})."),
    # --- Updates ---
    "no_update": ("Gerade lässt sich kein Update starten. Bitte die Seite neu laden.", "No update can be started right now. Please reload the page."),
    # --- State of the miner ---
    "nothing_saved": ("Noch keine Einstellungen gespeichert.", "No settings saved yet."),
    "settings_corrupt": ("settings.json war beschädigt und liegt jetzt als config/{file} daneben. "
                         "Bitte eine Sicherung einspielen oder neu speichern.",
                         "settings.json was corrupt and has been moved to config/{file}. "
                         "Please import a backup or save the settings again."),
    "account": ("Twitch-Konto", "Twitch account"),
    "channels": ("Kanalliste", "Channel list"),
    "log": ("Protokoll", "Log"),
    "analytics": ("Statistik", "Statistics"),
    "certificates": ("Zertifikatsprüfung", "Certificate check"),
    # --- Health check ---
    "health_running": ("Der Miner läuft.", "The miner is running."),
    "health_loading": ("Die Kanäle werden geladen.", "The channels are being loaded."),
    "health_loading_long": ("Das Laden der Kanäle dauert schon {minutes} Minuten.", "Loading the channels has been taking {minutes} minutes."),
    "health_crash": ("Er ist abgestürzt und startet gleich von selbst neu.", "It has crashed and is about to restart by itself."),
    "health_crashed": ("Er ist abgestürzt und neu gestartet. Läuft er zehn Minuten durch, gilt er wieder als gesund.",
                       "It crashed and has restarted. Once it runs for ten minutes, it counts as healthy again."),
    "health_offline": ("Er meldet sich seit {minutes} Minuten nicht mehr. Bitte auf dem Server mit „docker compose ps“ nachsehen.",
                       "It has not reported for {minutes} minutes. Please run “docker compose ps” on the server to have a look."),
    "health_login": ("Twitch akzeptiert die Anmeldung.", "Twitch accepts the sign-in."),
    "health_login_rejected": ("Twitch lehnt die Anmeldung ab. Bitte im Panel neu anmelden.",
                              "Twitch rejects the sign-in. Please sign in again in the panel."),
    "health_login_waiting": ("Der Miner wartet auf die Anmeldung bei Twitch. Der Code steht im Panel.",
                             "The miner is waiting for you to sign in to Twitch. The code is in the panel."),
    "health_connection": ("Punkte und Ereignisse kommen live an.", "Points and events arrive live."),
    "health_connection_down": ("Die Live-Verbindung zu Twitch ist seit {minutes} Minuten weg, der Miner versucht es weiter.",
                               "The live connection to Twitch has been down for {minutes} minutes, the miner keeps trying."),
    "health_twitch": ("Twitch beantwortet die Anfragen.", "Twitch answers the requests."),
    "health_twitch_down": ("Twitch beantwortet seit {minutes} Minuten keine Anfragen.", "Twitch has not answered any request for {minutes} minutes."),
    "health_watching": ("Die Streams laufen.", "The streams are playing."),
    "health_nobody_live": ("Gerade gibt es keinen Kanal zum Zuschauen.", "There is no channel to watch right now."),
    "health_watching_none": ("Kanäle sind live, aber seit {minutes} Minuten läuft kein Stream.",
                             "Channels are live, but no stream has been playing for {minutes} minutes."),
    "health_watching_dead": ("Das Zuschauen ist stehen geblieben. Der Miner startet sich deshalb neu.", "Watching has stopped. The miner restarts itself because of this."),
    "health_restart": ("Der Miner schaut nicht mehr zu und startet sich deshalb jetzt neu.", "The miner has stopped watching and is restarting itself now."),
    "health_restart_useless": ("Es läuft kein Stream, und mehrere automatische Neustarts haben nicht geholfen. Bitte im Protokoll nachsehen.",
                               "No stream is playing, and several automatic restarts did not help. Please have a look at the log."),
    "health_points": ("Fürs Zuschauen kommen Punkte an.", "Points for watching are coming in."),
    "health_nobody_watched": ("Gerade wird kein Kanal mit Punkten geschaut.", "No channel with points is being watched right now."),
    "health_points_none": ("Der Miner schaut zu, aber seit {minutes} Minuten kommen keine Punkte an.",
                           "The miner is watching, but no points have come in for {minutes} minutes."),
    "health_drops": ("Der Stand der Drops ist aktuell.", "The state of the drops is up to date."),
    "health_drops_off": ("Drops sind ausgeschaltet.", "Drops are switched off."),
    "health_drops_old": ("Der Stand der Drops konnte seit {minutes} Minuten nicht geladen werden.",
                         "The state of the drops could not be loaded for {minutes} minutes."),
    "health_drops_dead": ("Die Suche nach Drops ist stehen geblieben. Bitte den Miner neu starten.",
                          "Looking for drops has stopped. Please restart the miner."),
    "health_alerts": ("Bisher ist keine Meldung hängen geblieben.", "No alert has failed so far."),
    "health_alerts_off": ("Es ist kein Dienst eingeschaltet.", "No service is switched on."),
    "health_alerts_failed": ("Die letzte Meldung kam nicht durch: {services}. Stimmen die Zugangsdaten?",
                             "The last alert did not get through: {services}. Are the credentials correct?"),
    "health_storage": ("Es ist genug Platz frei.", "There is enough free space."),
    "health_storage_low": ("Auf dem Server sind nur noch {free} MB frei.", "Only {free} MB are left on the server."),
    "health_storage_failed": ("Der Miner kann nichts mehr speichern ({error}).", "The miner cannot save anything any more ({error})."),
    "health_tasks": ("Alle Aufgaben im Hintergrund laufen.", "All background tasks are running."),
    "health_tasks_dead": ("Stehen geblieben: {names}. Bitte den Miner neu starten.", "Stopped: {names}. Please restart the miner."),
    "health_not_yet": ("Wird geprüft, sobald der Miner so weit ist.", "Is checked as soon as the miner is ready."),
    "health_blocked": ("Wird geprüft, sobald das Problem weiter oben gelöst ist.", "Is checked as soon as the problem above is solved."),
    "health_unknown": ("Konnte nicht geprüft werden, Einzelheiten stehen im Protokoll.", "Could not be checked, the log has the details."),
}


class Message:
    """A sentence that is not in a language yet."""

    __slots__ = ("key", "params")

    def __init__(self, key, **params):
        if key not in TEXTS:
            raise KeyError(key)
        self.key, self.params = key, params

    def say(self, lang="en"):
        text = TEXTS[self.key][LANGUAGES.index(lang if lang in LANGUAGES else "en")]
        return text.format(**{k: say(v, lang) for k, v in self.params.items()})

    def pack(self):
        """Plain data for a JSON file, see unpack."""
        return {"key": self.key, "params": {k: v.pack() if isinstance(v, Message) else v for k, v in self.params.items()}}

    def __str__(self):
        return self.say()

    def __repr__(self):
        return f"Message({self.say()!r})"

    def __eq__(self, other):
        return isinstance(other, Message) and (self.key, self.params) == (other.key, other.params)

    __hash__ = None


class Problem(ValueError):
    """An error whose text is a Message."""

    def __init__(self, key, **params):
        super().__init__(Message(key, **params))
        self.message = self.args[0]


def unpack(data):
    """The opposite of pack. Anything unknown, such as text from an older version, stays as it is."""
    if isinstance(data, dict) and data.get("key") in TEXTS and isinstance(data.get("params"), dict):
        return Message(data["key"], **{k: unpack(v) for k, v in data["params"].items()})
    return data


def recognize(text, prefix):
    """The Message behind an English sentence from the log. None if no key with this prefix says it."""
    for key, (_, english) in TEXTS.items():
        if key.startswith(prefix):
            pattern = re.sub(r"\\{(\w+)\\}", r"(?P<\1>.+)", re.escape(english))
            found = re.fullmatch(pattern, text, re.S)
            if found:
                return Message(key, **found.groupdict())
    return None


def say(value, lang):
    return value.say(lang) if isinstance(value, Message) else value
