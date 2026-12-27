# -*- coding: utf-8 -*-
"""
Streak-Speicher: merkt sich, für welchen Stream ein Watch-Streak schon geholt oder versucht wurde.

Ohne ihn gilt nach jedem Neustart für alle laufenden Streams wieder "Streak fehlt noch". Der Miner
arbeitet sie dann erst reihum ab, und Drops warten so lange. Wird in run.py importiert.
"""
import logging
import threading
from pathlib import Path

import miner_config as mc
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer

DATEI = Path(__file__).resolve().parent / "config" / "runtime" / "streaks.json"
MINUTEN = 7  # so lange versucht es der Miner je Stream (siehe Priority.STREAK in Twitch.py)

logger = logging.getLogger("TwitchChannelPointsMiner.streak_speicher")
_lock = threading.Lock()
_erledigt = mc.read_json(str(DATEI), {}) or {}  # Kanal -> ID des Streams

_set_online, _update_history = Streamer.set_online, Streamer.update_history


def _merken(streamer):
    stream_id = streamer.stream.broadcast_id
    with _lock:
        if not stream_id or _erledigt.get(streamer.username) == stream_id:
            return
        _erledigt[streamer.username] = stream_id
        try:
            DATEI.parent.mkdir(parents=True, exist_ok=True)
            mc.write_json(str(DATEI), _erledigt)
        except OSError as fehler:
            logger.error(f"Streaks konnten nicht gespeichert werden: {fehler!r}")


def set_online(self):
    _set_online(self)
    if self.stream.broadcast_id and _erledigt.get(self.username) == self.stream.broadcast_id:
        self.stream.watch_streak_missing = False


def update_history(self, reason_code, earned, counter=1):
    _update_history(self, reason_code, earned, counter)
    if reason_code == "WATCH_STREAK" or (reason_code == "WATCH" and self.stream.minute_watched >= MINUTEN):
        _merken(self)


Streamer.set_online, Streamer.update_history = set_online, update_history
