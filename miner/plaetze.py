# -*- coding: utf-8 -*-
"""
Plätze: was der Miner gerade wirklich schaut, seit wann und nach welcher Regel.

send_minute_watched_events ruft für jeden geschauten Kanal alle 20 Sekunden HLSPlayback.watch auf. Wer dort in den
letzten AKTUELL Sekunden Erfolg hatte, belegt einen Platz. Minuten und Zeitpunkt des letzten Bonus überstehen einen
Neustart (config/runtime/plaetze.json).

Wird in run.py importiert und mit verbinden() an den Miner gehängt.
"""
import logging
import threading
import time
from pathlib import Path

import drops_filter
import hls_playback
import miner_config as mc
from hls_playback import HLSPlayback
from TwitchChannelPointsMiner.classes.Settings import Priority
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer

DATEI = Path(__file__).resolve().parent / "config" / "runtime" / "plaetze.json"
ZAHL = 2              # Twitch zählt höchstens zwei Kanäle gleichzeitig
AKTUELL = 60          # Sekunden nach dem letzten Abruf gilt ein Platz noch als belegt
PAUSE = 180           # so lange darf der Abruf stocken, ohne dass „seit“ neu beginnt, ...
NEUSTART = 15 * 60    # ... und so lange ein Neustart
BONUS = 15 * 60       # Abstand zwischen zwei Bonustruhen
VERGESSEN = 3 * 86400
SICHERN = 60

GRUND = {
    Priority.STREAK: "streak", Priority.DROPS: "drops", Priority.ORDER: "order", Priority.SUBSCRIBED: "subscribed",
    Priority.POINTS_ASCENDING: "points", Priority.POINTS_DESCENDING: "points",
}

logger = logging.getLogger("TwitchChannelPointsMiner.plaetze")
_lock = threading.RLock()
_miner = None
_laufend = set()  # Kanäle, die dieser Prozess schon geschaut hat
_gesichert = 0


def _laden():
    """Kanal -> {stream, basis, letzte, seit, zuletzt, grund, bonus}"""
    gelesen, grenze = mc.read_json(str(DATEI), {}), time.time() - VERGESSEN
    if not isinstance(gelesen, dict):
        return {}
    return {n: e for n, e in gelesen.items()
            if isinstance(e, dict) and max(e.get("zuletzt") or 0, e.get("bonus") or 0) > grenze}


_stand = _laden()


def verbinden(miner):
    global _miner
    _miner = miner


def _streak_offen(s):
    """Dieselbe Bedingung wie bei Priority.STREAK in Twitch.py."""
    return (
        s.settings.watch_streak is True
        and s.stream.watch_streak_missing is True
        and (s.offline_at == 0 or (time.time() - s.offline_at) // 60 > 30)
        and s.stream.minute_watched < 7
    )


def auswahl(streamers, regeln):
    """Dieselbe Auswahl wie in send_minute_watched_events: Position -> Grund."""
    live = [i for i in range(len(streamers)) if streamers[i].is_online is True
            and (streamers[i].online_at == 0 or time.time() - streamers[i].online_at > 30)
            and not hls_playback.blocked(streamers[i])]
    gewaehlt = {}
    for regel in regeln:
        frei = ZAHL - len(gewaehlt)
        if frei <= 0:
            break
        if regel == Priority.ORDER:
            passend = live
        elif regel in (Priority.POINTS_ASCENDING, Priority.POINTS_DESCENDING):
            passend = sorted(live, key=lambda i: streamers[i].channel_points,
                             reverse=regel == Priority.POINTS_DESCENDING)
        elif regel == Priority.STREAK:
            passend = [i for i in live if _streak_offen(streamers[i])]
        elif regel == Priority.DROPS:
            passend = [i for i in live if streamers[i].drops_condition() is True]
        elif regel == Priority.SUBSCRIBED:
            passend = sorted((i for i in live if streamers[i].viewer_has_points_multiplier()),
                             key=lambda i: streamers[i].total_points_multiplier(), reverse=True)
        else:
            continue
        for i in [i for i in passend if i not in gewaehlt][:frei]:
            gewaehlt[i] = GRUND[regel]
    return gewaehlt


def _grund(streamer):
    """Nach welcher Regel der Kanal dran ist. None, wenn sich die Lage seit der Auswahl geändert hat."""
    if _miner is None:
        return None
    streamers = list(_miner.streamers)
    return next((grund for i, grund in auswahl(streamers, list(_miner.priority)).items()
                 if streamers[i] is streamer), None)


def _minuten(eintrag, streamer):
    """In diesem Stream geschaute Minuten. Der Miner selbst beginnt nach jedem Neustart wieder bei 0."""
    jetzt = streamer.stream.minute_watched
    if jetzt < eintrag["letzte"]:
        eintrag["basis"] += eintrag["letzte"]
    eintrag["letzte"] = jetzt
    return eintrag["basis"] + jetzt


def _notieren(streamer, grund):
    jetzt, name, stream = time.time(), streamer.username, streamer.stream.broadcast_id
    with _lock:
        alt = _stand.get(name) or {}
        if alt.get("stream") != stream or "basis" not in alt:
            alt = _stand[name] = {"stream": stream, "basis": 0, "letzte": 0, "seit": jetzt, "zuletzt": 0,
                                  "grund": None, "bonus": alt.get("bonus")}
        luecke = jetzt - alt["zuletzt"]
        if luecke > (PAUSE if name in _laufend else NEUSTART):
            alt["seit"], alt["grund"] = jetzt, None
        _laufend.add(name)
        alt["zuletzt"] = jetzt
        alt["grund"] = grund or alt["grund"] or GRUND.get(next(reversed(_miner.priority), None), "order")
        _minuten(alt, streamer)


def slots():
    """Belegte Plätze für die Oberfläche, der älteste zuerst."""
    if _miner is None:
        return []
    jetzt = time.time()
    with _lock:
        kanaele = {s.username: s for s in list(_miner.streamers)}
        belegt = sorted((n for n in _laufend if n in kanaele and kanaele[n].is_online
                         and jetzt - _stand[n]["zuletzt"] <= AKTUELL),
                        key=lambda n: _stand[n]["zuletzt"], reverse=True)[:ZAHL]
        zeilen = []
        for name in sorted(belegt, key=lambda n: (_stand[n]["seit"], list(kanaele).index(n))):
            e, s = _stand[name], kanaele[name]
            bonus = (e.get("bonus") or 0) + BONUS
            zeilen.append({
                "name": name, "title": s.stream.title, "game": s.stream.game_name(),
                "viewers": s.stream.viewers_count, "since": e["seit"],
                "minutes": round(_minuten(e, s), 1), "reason": e["grund"],
                "next_bonus_at": bonus if bonus > jetzt else None, "drop": _drop(s),
            })
        return zeilen


def _drop(streamer):
    """Der Drop, der auf diesem Kanal als Nächstes fertig wird."""
    laufende = drops_filter.laufende(streamer)
    if not laufende:
        return None
    aktion, drops = laufende[0]
    return {"campaign": aktion["name"], "name": drops[0]["name"], "required": drops[0]["requiredMinutesWatched"],
            "minutes": drops_filter.minuten(drops[0]) or None}


def sichern(sofort=False):
    """Schreibt den Stand auf die Platte, höchstens einmal pro Minute."""
    global _gesichert
    with _lock:
        if not _stand or not sofort and time.time() - _gesichert < SICHERN:
            return
        _gesichert = time.time()
        try:
            DATEI.parent.mkdir(parents=True, exist_ok=True)
            mc.write_json(str(DATEI), _stand)
        except OSError as fehler:
            logger.error(f"Plätze konnten nicht gespeichert werden: {fehler!r}")


# --- Eingriff in den Miner ------------------------------------------------
_watch, _update_history = HLSPlayback.watch, Streamer.update_history


def watch(self, streamer):
    try:
        grund = _grund(streamer)  # vor dem Abruf, der ein paar Sekunden dauern kann
    except Exception:
        logger.debug("Grund nicht bestimmbar", exc_info=True)
        grund = None
    erfolg = _watch(self, streamer)
    if erfolg and _miner is not None:
        try:
            _notieren(streamer, grund)
        except Exception:  # die Anzeige darf das Schauen nie aufhalten
            logger.exception("Platz konnte nicht vermerkt werden")
    return erfolg


def update_history(self, reason_code, earned, counter=1):
    _update_history(self, reason_code, earned, counter)
    if reason_code == "CLAIM":
        with _lock:
            _stand.setdefault(self.username, {})["bonus"] = time.time()


HLSPlayback.watch, Streamer.update_history = watch, update_history
