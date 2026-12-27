"""Every sentence the backend sends to the panel, in German and English.

The miner writes keys (Message.pack) into its state file, the panel turns them into the language
of whoever is looking. Standard library only: both containers use this file.
"""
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


def say(value, lang):
    return value.say(lang) if isinstance(value, Message) else value
