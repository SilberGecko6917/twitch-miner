# -*- coding: utf-8 -*-
"""
Drops-Filter: Nur Drops, die man durch reines Zuschauen bekommt, dürfen einen Platz belegen.

Der Miner selbst gibt jedem Kanal mit irgendeiner Drop-Aktion Vorrang. Hier zählt eine Aktion nur, wenn sie
- zu dem Spiel gehört, das der Kanal gerade streamt (oder überall gilt, wie „Special Events“),
- Zuschau-Minuten verlangt (keine Aktionen, bei denen man Abos kaufen oder verschenken muss),
- noch nicht abgeholt ist und
- noch etwas bringen kann. Twitch zeigt den Fortschritt für diese Anmeldung meist als 0, auch kurz vor dem
  Abschluss. Aufgegeben wird deshalb erst, wenn die längste offene Vorgabe plus RESERVE Minuten geschaut ist und
  nichts passiert ist. Nur wo Fortschritt sichtbar ist und stehen bleibt, reichen OHNE_FORTSCHRITT Minuten.
  Der Zähler übersteht Neustarts (runtime/drops_geduld.json), sonst hielte eine unmögliche Aktion den Platz jedes Mal neu.
Außerdem bekommt immer nur EIN Kanal Drop-Vorrang, damit der zweite Platz für Punkte frei bleibt.

Wird in run.py importiert. Mehr ist nicht nötig.
"""
import logging
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import hls_playback
import miner_config as mc
from TwitchChannelPointsMiner.classes.entities.Stream import Stream
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer
from TwitchChannelPointsMiner.classes.Twitch import Twitch

OHNE_FORTSCHRITT = 60  # Minuten, wenn der Fortschritt sichtbar ist
RESERVE = 30           # Minuten über die Vorgabe hinaus, wenn er unsichtbar ist
VERALTET = 30 * 60     # Sekunden ohne Antwort von Twitch, danach zählt der letzte Stand nicht mehr
WARNEN = 6 * 3600      # Sekunden zwischen zwei Warnungen, dass Twitch die Abfrage ablehnt
SICHERN = 60           # Sekunden zwischen zwei Sicherungen des Zählers
VERGESSEN = 30 * 86400
DATEI = Path(__file__).resolve().parent / "config" / "runtime" / "drops_geduld.json"
UEBERALL = {"special events"}  # Kategorien, deren Aktionen auf jedem teilnehmenden Kanal gelten

logger = logging.getLogger("TwitchChannelPointsMiner.drops_filter")

_QUERY = """query DropsFilter($login: String!) {
  channel(name: $login) {
    viewerDropCampaigns {
      id name%s
      game { id displayName }
      timeBasedDrops {
        id name startAt endAt requiredMinutesWatched requiredSubs%s
        self { currentMinutesWatched isClaimed hasPreconditionsMet }
      }
    }
  }
}"""
# Zuerst mit Bildern. Lehnt Twitch die Abfrage ab, geht es ohne weiter: Das Schauen ist wichtiger.
QUERIES = [_QUERY % ("", " benefitEdges { benefit { name imageAssetURL } }"), _QUERY % ("", "")]

_lock = threading.RLock()
_reihenfolge = {}       # Kanal -> Position in der Liste
_mit_drops = {}         # Kanal -> Streamer mit erreichbarem Drop
_letzte_minuten = {}    # Kanal -> zuletzt gesehene Zuschau-Minuten
_fortschritt = {}       # Aktion -> [Minuten, offene Drops, geschaut seit der letzten Änderung, zuletzt gezählt]
_gemeldet = {}          # Aktion -> zuletzt geloggter Zustand
_inhalt = {}            # Aktion -> Namen ihrer Drops und Belohnungen
_aktionen = {}          # Kanal -> erreichbare Aktionen, wie Twitch sie liefert
_antwort = {}           # Kanal -> wann Twitch zuletzt geantwortet hat
_inventar = {}          # Drop -> Minuten laut Inventar (drops_stand.py)
_abfrage = 0            # welche der QUERIES Twitch annimmt
_gewarnt = _gesichert = 0


def _laden():
    gelesen, grenze = mc.read_json(str(DATEI), {}), time.time() - VERGESSEN
    if isinstance(gelesen, dict):
        for aktion, m in gelesen.items():
            if isinstance(m, list) and len(m) == 4 and all(isinstance(v, (int, float)) for v in m) and m[3] > grenze:
                _fortschritt[aktion] = m


_laden()


def sichern(sofort=False):
    """Schreibt den Zähler auf die Platte, höchstens einmal pro Minute."""
    global _gesichert
    with _lock:
        if not _fortschritt or not sofort and time.time() - _gesichert < SICHERN:
            return
        _gesichert = time.time()
        try:
            DATEI.parent.mkdir(parents=True, exist_ok=True)
            mc.write_json(str(DATEI), _fortschritt)
        except OSError as fehler:
            logger.error(f"Drops-Filter: Zähler nicht gespeichert ({fehler!r})")


def zeit(text):
    """Zeitpunkt aus einer Twitch-Antwort. Bruchteile fallen weg, Twitch schickt mal 3, mal 9 Stellen."""
    return datetime.fromisoformat(re.sub(r"\.\d+", "", text).replace("Z", "+00:00"))


def minuten(drop):
    """Bekannter Fortschritt. 0 heißt nur: Twitch verrät nichts."""
    return max((drop.get("self") or {}).get("currentMinutesWatched") or 0, _inventar.get(drop.get("id"), 0))


def _zu_holen(drop):
    """Gibt es diesen Drop gerade fürs Zuschauen, und ist er noch nicht abgeholt?"""
    return (
        (drop.get("requiredMinutesWatched") or 0) > 0
        and not drop.get("requiredSubs")
        and not (drop.get("self") or {}).get("isClaimed")
        and zeit(drop["startAt"]) <= datetime.now(timezone.utc) < zeit(drop["endAt"])
    )


def _offen(drop):
    """Kann dieser Drop gerade durch Zuschauen weiter gefüllt werden?"""
    return (
        _zu_holen(drop)
        and (drop.get("self") or {}).get("hasPreconditionsMet") is not False
        and minuten(drop) < drop["requiredMinutesWatched"]
    )


def passt(aktion, spiel):
    """Gilt die Aktion für das Spiel, das gerade gestreamt wird?"""
    gesucht = aktion.get("game") or {}
    name = (gesucht.get("displayName") or "").strip().casefold()
    if not gesucht.get("id") and not name or name in UEBERALL:
        return True
    spiel = spiel or {}
    if gesucht.get("id") and spiel.get("id"):
        return str(gesucht["id"]) == str(spiel["id"])
    return name in {(spiel.get(k) or "").strip().casefold() for k in ("displayName", "name")} - {""}


def _melden(aktion, zustand, text):
    if _gemeldet.get(aktion["id"]) != zustand:
        _gemeldet[aktion["id"]] = zustand
        logger.info(f"{text}: {aktion['name']}", extra={"emoji": ":package:"})


def _namen(drops):
    """Unter diesen Namen kann ein Drop im Inventar auftauchen."""
    namen = [d.get("name") for d in drops]
    namen += [((k or {}).get("benefit") or {}).get("name") for d in drops for k in d.get("benefitEdges") or []]
    return {n.casefold() for n in namen if n}


def _haengt(aktion, drops, geschaut):
    """Zählt die geschauten Minuten mit. Gibt die Grenze zurück, wenn sie ohne Ergebnis erreicht ist."""
    jetzt, offen = time.time(), [d for d in drops if _zu_holen(d)]
    stand = sum(minuten(d) for d in drops)
    merker = _fortschritt.setdefault(aktion["id"], [stand, len(offen), 0, jetzt])
    # Weniger Minuten als zuvor sind keine Bewegung: Nach einem Neustart fehlt nur das Inventar noch
    if stand > merker[0] or len(offen) != merker[1]:
        merker[:] = [max(stand, merker[0]), len(offen), 0, jetzt]
    elif geschaut > 0:
        # Höchstens die echte Zeit: Zwei Kanäle mit derselben Aktion zählen nicht doppelt. Kanäle, die
        # gerade niemand schaut, stellen diese Uhr nicht, sonst liefe der Zähler mit jedem langsamer
        merker[2] += max(0, min(geschaut, (jetzt - merker[3]) / 60))
        merker[3] = jetzt
    if any(minuten(d) for d in offen):
        grenze = OHNE_FORTSCHRITT
    else:
        grenze = max(d["requiredMinutesWatched"] for d in offen) + RESERVE
    return grenze if merker[2] >= grenze else None


def _fragen(self, login):
    """Aktionen eines Kanals. None, wenn Twitch gerade nicht antwortet."""
    global _abfrage, _gewarnt
    antwort = None
    for nummer in range(_abfrage, len(QUERIES)):
        antwort = self.post_gql_request(
            {"operationName": "DropsFilter", "query": QUERIES[nummer], "variables": {"login": login}})
        daten = (antwort or {}).get("data")
        if daten:
            if nummer != _abfrage:
                _abfrage = nummer
                logger.warning("Drops-Filter: Twitch kennt ein Feld nicht mehr, Drops haben jetzt keine Bilder")
            aktionen = (daten.get("channel") or {}).get("viewerDropCampaigns")
            return None if aktionen is None and antwort.get("errors") else aktionen or []
        if not (antwort or {}).get("errors"):
            return None  # keine Verbindung: die einfachere Abfrage hilft da nicht
    if time.time() - _gewarnt > WARNEN:
        _gewarnt = time.time()
        logger.warning("Drops-Filter: Twitch lehnt die Abfrage der Drops ab, sie bekommen erst mal keinen Vorrang "
                       f"({str(antwort['errors'])[:200]})")
    return None


def _bekannt(name):
    """Aktionen eines Kanals, solange Twitch sie in der letzten halben Stunde bestätigt hat."""
    if time.time() - _antwort.get(name, 0) > VERALTET:
        return []
    return [a for a in _aktionen.get(name, []) if any(_offen(d) for d in a.get("timeBasedDrops") or [])]


def _erreichbare_aktionen(self, streamer):
    aktionen = _fragen(self, streamer.username)
    with _lock:
        jetzt = streamer.stream.minute_watched
        if aktionen is None:  # beim letzten Stand bleiben, sonst wandert der Platz bei jedem Aussetzer
            return [a["id"] for a in _bekannt(streamer.username) if a["id"] in streamer.stream.campaigns_ids]
        _antwort[streamer.username] = time.time()
        vorher = _letzte_minuten.get(streamer.username, 0)
        geschaut = jetzt - vorher if jetzt >= vorher else jetzt
        _letzte_minuten[streamer.username] = jetzt

        gut = []
        for aktion in aktionen:
            if not passt(aktion, streamer.stream.game):
                continue  # läuft auf dem Kanal nur, wenn er dieses Spiel streamt
            drops = aktion.get("timeBasedDrops") or []
            _inhalt[aktion["id"]] = _namen(drops)
            if not any(_offen(drop) for drop in drops):
                _melden(aktion, "aus", "Drop-Aktion ohne offene Watchtime-Drops, wird ignoriert")
                continue
            grenze = _haengt(aktion, drops, geschaut)
            if grenze:
                _melden(aktion, "haengt", f"Drop macht nach {grenze} Minuten keinen Fortschritt, wird ignoriert")
                continue
            _melden(aktion, "an", "Watchtime-Drop gefunden, bekommt Vorrang")
            gut.append(aktion)
        _aktionen[streamer.username] = gut
        sichern()
        return [aktion["id"] for aktion in gut]


def erreichbare_aktionen(self, streamer):
    try:
        return _erreichbare_aktionen(self, streamer)
    except Exception as fehler:  # Im Zweifel kein Drop-Vorrang, der Miner läuft normal weiter
        logger.error(f"Drops-Filter: {fehler!r}")
        with _lock:
            _aktionen[streamer.username] = []
        return []


# --- Für die Oberfläche ---------------------------------------------------
def laufende(streamer):
    """Aktionen, die auf diesem Kanal gerade zählen, je mit ihren noch offenen Drops, der kürzeste zuerst."""
    with _lock:
        if not streamer.is_online or not streamer.settings.claim_drops:
            return []
        gefunden = []
        for aktion in _bekannt(streamer.username):
            if passt(aktion, streamer.stream.game):
                drops = [d for d in aktion.get("timeBasedDrops") or []
                         if _zu_holen(d) and minuten(d) < d["requiredMinutesWatched"]]
                if drops:
                    gefunden.append((aktion, sorted(drops, key=lambda d: d["requiredMinutesWatched"])))
        return gefunden


def position(name):
    return _reihenfolge.get(name, 10**6)


def inventar(stand):
    """Übernimmt den Fortschritt aus dem Inventar (Drop-ID -> Minuten), falls Twitch dort einen nennt."""
    with _lock:
        _inventar.clear()
        _inventar.update(stand)


def erhalten(namen):
    """Drops sind angekommen: Ihre Aktionen machen Fortschritt, auch wenn Twitch ihn nicht anzeigt."""
    namen = {n.casefold() for n in namen if n}
    with _lock:
        for aktion, inhalt in _inhalt.items():
            if namen & inhalt and aktion in _fortschritt:
                _fortschritt[aktion][2] = 0


# --- Eingriff in den Miner ------------------------------------------------
def update_minute_watched(self):
    """Wie im Original, aber ohne die Zeit mitzuzählen, in der ein anderer Kanal den Platz hatte."""
    jetzt, zuletzt = time.time(), self._Stream__minute_watched_timestamp
    if zuletzt and jetzt - zuletzt < 180:
        self.minute_watched += round((jetzt - zuletzt) / 60, 5)
    self._Stream__minute_watched_timestamp = jetzt


Stream.update_minute_watched = update_minute_watched

_init_original = Streamer.__init__
_bedingung_original = Streamer.drops_condition


def _init(self, *args, **kwargs):
    _init_original(self, *args, **kwargs)
    with _lock:
        _reihenfolge.setdefault(self.username, len(_reihenfolge))


def _bedingung(streamer):
    """Wie im Original, aber nur mit frischer Auskunft, passendem Spiel und wenn der Kanal nicht gerade aussetzt."""
    if not _bedingung_original(streamer) or hls_playback.blocked(streamer):
        return False
    return streamer.username not in _aktionen or any(
        a["id"] in streamer.stream.campaigns_ids and passt(a, streamer.stream.game) for a in _bekannt(streamer.username))


def drops_condition(self):
    """Nur der oberste Kanal der Liste mit erreichbarem Drop bekommt den Vorrang."""
    with _lock:
        if not _bedingung(self):
            _mit_drops.pop(self.username, None)
            return False
        _mit_drops[self.username] = self
        kandidaten = [s for s in _mit_drops.values() if _bedingung(s)]
        return min(kandidaten, key=lambda s: position(s.username)) is self


_ZIEL = "_Twitch__get_campaign_ids_from_streamer"
if hasattr(Twitch, _ZIEL):
    setattr(Twitch, _ZIEL, erreichbare_aktionen)
    Streamer.__init__ = _init
    Streamer.drops_condition = drops_condition
else:
    raise ImportError("drops_filter.py passt nicht mehr zu dieser Miner-Version, bitte anpassen")
