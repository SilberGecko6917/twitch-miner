# -*- coding: utf-8 -*-
"""
Streak counts: how many streams in a row you have watched on each channel, and whether that is in danger.

Twitch is asked gently: one channel at a time, each one every REFRESH seconds at most. A channel is also due
shortly after a streak was earned and after its stream ended. Live channels and favorites come first.
The last values survive a restart (config/runtime/streak_counts.json).

Started in run.py.
"""
import logging
import threading
import time
from pathlib import Path

import drops_filter
import miner_config as mc
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer

FILE = Path(__file__).resolve().parent / "config" / "runtime" / "streak_counts.json"
REFRESH = 6 * 3600
SPACING = 10             # seconds between two requests
AFTER_EVENT = 60         # Twitch needs a moment to count
AFTER_ERROR = 30 * 60
MANY = 10                # failures in a row that are worth a line in the log
HASH = "0b1471876d7647993731b9e3c6a13bf304c67fb31d07f06a945d42286ee377c4"

logger = logging.getLogger("TwitchChannelPointsMiner.streak_counts")
_lock = threading.Lock()
_soon = {}   # channel -> when to ask after an event
_later = {}  # channel -> not before this time, after an error


def _load():
    """Channel -> {count, state, bonus, missed, missed_streams, expires_at, at}"""
    data = mc.read_json(str(FILE), {})
    return {n: e for n, e in data.items() if isinstance(e, dict) and "count" in e} if isinstance(data, dict) else {}


_counts = _load()


def get(name):
    """What the panel shows. None: not known yet."""
    entry = _counts.get(name)
    return entry and {k: entry.get(k) for k in ("count", "state", "bonus", "missed", "expires_at")}


def missed(name):
    """For streak_rescue.py: how long the streak is, when it ends and the ids of every missed stream."""
    entry = _counts.get(name)
    return entry and {"count": entry["count"], "expires_at": entry.get("expires_at"), "missed_streams": entry.get("missed_streams") or []}


def _number(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def parse(answer):
    """Turns Twitch's answer into an entry. None if there is nothing usable in it."""
    channel = ((answer or {}).get("data") or {}).get("channel")
    if not isinstance(channel, dict) or not isinstance(channel.get("self"), dict):
        return None
    found = channel["self"].get("watchStreakMilestone") or {}
    missed = found.get("missedStreams")  # a list of streams, null if none was missed
    streams = [[i["id"] for i in (s or {}).get("broadcastIdentifiers") or [] if i and i.get("id")]
               for s in (missed if isinstance(missed, list) else [])]
    count = _number((found.get("watchStreakMilestone") or {}).get("value")) or 0
    try:
        expires = round(drops_filter.parse_time(found["expiresAt"]).timestamp())
    except (KeyError, TypeError, ValueError, AttributeError):
        expires = None
    return {"count": count, "state": found.get("state") or "NONE", "bonus": _number(found.get("watchStreakCopoBonus")),
            "missed": len(missed) if isinstance(missed, list) else _number(missed),
            "missed_streams": [ids for ids in streams if ids], "expires_at": expires}


class StreakCounts:
    def __init__(self, run):
        self.run, self.failures = run, 0

    def next(self, miner):
        """The channel that is due and most interesting."""
        now, favorites = time.time(), {s["username"] for s in self.run.state.applier.active["streamers"]}
        best = None
        for s in list(miner.streamers):
            name, entry = s.username, _counts.get(s.username)
            if s.guest or not s.channel_id or self.run.retired(name) or _later.get(name, 0) > now:
                continue
            event = _soon.get(name, now + 1) <= now
            # Saved before December 28th, 2026: which streams were missed is not known yet
            unclear = entry and entry.get("missed") and "missed_streams" not in entry
            if not event and not unclear and entry and now - entry["at"] < REFRESH:
                continue
            rank = (not event, entry is not None, not s.is_online, name not in favorites, entry["at"] if entry else 0)
            if best is None or rank < best[0]:
                best = (rank, s)
        return best and best[1]

    def refresh(self, twitch, streamer):
        name = streamer.username
        entry = parse(twitch.post_gql_request({
            "operationName": "RewardList",
            "variables": {"shouldIncludeAllSuspendedStreaks": False, "channelID": str(streamer.channel_id)},
            "extensions": {"persistedQuery": {"version": 1, "sha256Hash": HASH}},
        }))
        with _lock:
            _soon.pop(name, None)
            if entry is None:
                _later[name] = time.time() + AFTER_ERROR
                self.failures += 1
                if self.failures == MANY:  # once, not for every channel
                    logger.warning("Streak counts: Twitch does not answer, the numbers in the panel may be old")
                return False
            self.failures = 0
            _later.pop(name, None)
            _counts[name] = {**entry, "at": round(time.time())}
            known = {s.username for s in self.run.state.miner.streamers}
            for old in [n for n, e in _counts.items() if n not in known and time.time() - e["at"] > 30 * 86400]:
                del _counts[old]
            mc.write_json(str(FILE), _counts, sync=False)
        return True

    def loop(self):
        while True:
            time.sleep(SPACING)
            miner = self.run.state.miner
            try:
                if (miner is None or not miner.running or not self.run.ready(miner)
                        or getattr(miner.twitch, "login_problem", None)):
                    continue
                streamer = self.next(miner)
                if streamer is not None:
                    self.refresh(miner.twitch, streamer)
            except Exception as error:  # nice to have, must never disturb the miner
                logger.debug(f"Streak counts: {error!r}")


# --- Hooks into the miner -------------------------------------------------
_update_history, _set_offline = Streamer.update_history, Streamer.set_offline


def update_history(self, reason_code, earned, counter=1):
    _update_history(self, reason_code, earned, counter)
    if reason_code == "WATCH_STREAK":
        _soon[self.username] = time.time() + AFTER_EVENT


def set_offline(self):
    was_online = self.is_online
    _set_offline(self)
    if was_online:
        _soon[self.username] = time.time() + AFTER_EVENT


Streamer.update_history, Streamer.set_offline = update_history, set_offline


def start(run):
    counts = StreakCounts(run)
    threading.Thread(target=counts.loop, name="Streak counts", daemon=True).start()
    return counts
