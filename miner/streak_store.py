# -*- coding: utf-8 -*-
"""
Streak store: remembers for which stream a watch streak was already earned or attempted.

Without it, every running stream counts as "streak still missing" again after a restart. The miner then
works through all of them first, and drops have to wait. Imported in run.py.
"""
import logging
import threading
from pathlib import Path

import miner_config as mc
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer

FILE = Path(__file__).resolve().parent / "config" / "runtime" / "streaks.json"
MINUTES = 7  # how long the miner tries per stream (see Priority.STREAK in Twitch.py)

logger = logging.getLogger("TwitchChannelPointsMiner.streak_store")
_lock = threading.Lock()
_done = mc.read_json(str(FILE), {}) or {}  # channel -> id of the stream

_set_online, _update_history = Streamer.set_online, Streamer.update_history


def _remember(streamer):
    stream_id = streamer.stream.broadcast_id
    with _lock:
        if not stream_id or streamer.guest or _done.get(streamer.username) == stream_id:
            return
        _done[streamer.username] = stream_id
        try:
            FILE.parent.mkdir(parents=True, exist_ok=True)
            mc.write_json(str(FILE), _done)
        except OSError as error:
            logger.error(f"Streaks could not be saved: {error!r}")


def set_online(self):
    _set_online(self)
    if self.stream.broadcast_id and _done.get(self.username) == self.stream.broadcast_id:
        self.stream.watch_streak_missing = False


def update_history(self, reason_code, earned, counter=1):
    _update_history(self, reason_code, earned, counter)
    if reason_code == "WATCH_STREAK" or (reason_code == "WATCH" and self.stream.minute_watched >= MINUTES):
        _remember(self)


Streamer.set_online, Streamer.update_history = set_online, update_history
