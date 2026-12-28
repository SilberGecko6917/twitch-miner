# -*- coding: utf-8 -*-
"""
Slots: what the miner is really watching right now, since when and by which rule.

send_minute_watched_events calls HLSPlayback.watch every 20 seconds for every watched channel. Whoever
succeeded there within the last CURRENT seconds has a slot. Minutes and the time of the last bonus survive
a restart (config/runtime/slots.json).

Imported in run.py and attached to the miner with connect().
"""
import logging
import threading
import time
from pathlib import Path

import drops_filter
import hls_playback
import miner_config as mc
import streak_counts
from hls_playback import HLSPlayback
from TwitchChannelPointsMiner.classes.Settings import Priority
from TwitchChannelPointsMiner.classes.Twitch import Twitch
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer

FILE = Path(__file__).resolve().parent / "config" / "runtime" / "slots.json"
COUNT = 2             # Twitch counts two channels at a time at most
CURRENT = 60          # seconds after the last request during which a slot still counts as taken
GAP = 180             # how long requests may falter without "since" starting over, ...
RESTART = 15 * 60     # ... and how long a restart may take
BONUS = 15 * 60       # time between two bonus chests
FORGET = 3 * 86400
SAVE = 60

REASON = {
    Priority.STREAK: "streak", Priority.DROPS: "drops", Priority.ORDER: "order", Priority.SUBSCRIBED: "subscribed",
    Priority.POINTS_ASCENDING: "points", Priority.POINTS_DESCENDING: "points",
}
# Names of the fields until December 2026
OLD_FIELDS = {"basis": "base", "letzte": "last", "seit": "since", "zuletzt": "seen", "grund": "reason"}

logger = logging.getLogger("TwitchChannelPointsMiner.slots")
_lock = threading.RLock()
_miner = None
_watched = set()  # channels this process has watched
_saved = 0
hunted = None  # set by drop_hunter.py: streamer -> the reward it is watched for, or None


def _load():
    """Channel -> {stream, base, last, since, seen, reason, bonus}"""
    data, limit = mc.read_json(str(FILE), {}), time.time() - FORGET
    if not isinstance(data, dict):
        return {}
    entries = {n: {OLD_FIELDS.get(k, k): v for k, v in e.items()} for n, e in data.items() if isinstance(e, dict)}
    return {n: e for n, e in entries.items() if max(e.get("seen") or 0, e.get("bonus") or 0) > limit}


_entries = _load()


def connect(miner):
    global _miner
    _miner = miner


def streak_open(s):
    """The same condition as for Priority.STREAK in Twitch.py."""
    return (
        s.settings.watch_streak is True
        and s.stream.watch_streak_missing is True
        and (s.offline_at == 0 or (time.time() - s.offline_at) // 60 > 30)
        and s.stream.minute_watched < 7
    )


def streak_order(streamers, positions):
    """Channels whose streak is about to be lost come first, for Priority.STREAK in Twitch.py and in selection().

    First those with an end, the earliest one in front, then those that only missed a stream. The longer streak
    wins a tie. Everything else, also what is not known yet, stays in the order of the list.
    """
    now = time.time()

    def rank(i):
        streak = streak_counts.get(streamers[i].username) or {}
        count, missed, end = streak.get("count") or 0, streak.get("missed") or 0, streak.get("expires_at")
        if not count or end and end <= now or not end and not missed:  # past its end: lost, or an old answer
            return 2, 0, 0
        return (0, end, -count) if end else (1, 0, -count)

    return sorted(positions, key=rank)


def available(streamers):
    """Positions of all channels that can be watched, as in send_minute_watched_events."""
    return [i for i in range(len(streamers)) if streamers[i].is_online is True
            and (streamers[i].online_at == 0 or time.time() - streamers[i].online_at > 30)
            and not hls_playback.blocked(streamers[i])]


def selection(streamers, rules):
    """The same choice as in send_minute_watched_events: position -> reason."""
    live = available(streamers)
    regular = [i for i in live if not streamers[i].guest]
    chosen = {}
    for rule in rules:
        free = COUNT - len(chosen)
        if free <= 0:
            break
        if rule == Priority.ORDER:
            fitting = regular
        elif rule in (Priority.POINTS_ASCENDING, Priority.POINTS_DESCENDING):
            fitting = sorted(regular, key=lambda i: streamers[i].channel_points,
                             reverse=rule == Priority.POINTS_DESCENDING)
        elif rule == Priority.STREAK:
            fitting = streak_order(streamers, [i for i in regular if streak_open(streamers[i])])
        elif rule == Priority.DROPS:
            fitting = [i for i in live if streamers[i].drops_condition() is True]
        elif rule == Priority.SUBSCRIBED:
            fitting = sorted((i for i in regular if streamers[i].viewer_has_points_multiplier()),
                             key=lambda i: streamers[i].total_points_multiplier(), reverse=True)
        else:
            continue
        for i in [i for i in fitting if i not in chosen][:free]:
            chosen[i] = REASON[rule]
    return chosen


def _reason(streamer):
    """By which rule the channel is on. None if things have changed since the choice was made."""
    if _miner is None:
        return None
    streamers = list(_miner.streamers)
    return next((reason for i, reason in selection(streamers, list(_miner.priority)).items()
                 if streamers[i] is streamer), None)


def _minutes(entry, streamer):
    """Minutes watched in this stream. The miner itself starts at 0 again after every restart."""
    now = streamer.stream.minute_watched
    if now < entry["last"]:
        entry["base"] += entry["last"]
    entry["last"] = now
    return entry["base"] + now


def _note(streamer, reason):
    now, name, stream = time.time(), streamer.username, streamer.stream.broadcast_id
    with _lock:
        entry = _entries.get(name) or {}
        if entry.get("stream") != stream or "base" not in entry:
            entry = _entries[name] = {"stream": stream, "base": 0, "last": 0, "since": now, "seen": 0,
                                      "reason": None, "bonus": entry.get("bonus")}
        gap = now - entry["seen"]
        if gap > (GAP if name in _watched else RESTART):
            entry["since"], entry["reason"] = now, None
        _watched.add(name)
        entry["seen"] = now
        entry["reason"] = reason or entry["reason"] or REASON.get(next(reversed(_miner.priority), None), "order")
        _minutes(entry, streamer)


def slots():
    """Taken slots for the panel, the oldest first."""
    if _miner is None:
        return []
    now = time.time()
    with _lock:
        channels = {s.username: s for s in list(_miner.streamers)}
        taken = sorted((n for n in _watched if n in channels and channels[n].is_online
                        and now - _entries[n]["seen"] <= CURRENT),
                       key=lambda n: _entries[n]["seen"], reverse=True)[:COUNT]
        rows = []
        for name in sorted(taken, key=lambda n: (_entries[n]["since"], list(channels).index(n))):
            e, s = _entries[name], channels[name]
            bonus = (e.get("bonus") or 0) + BONUS
            rows.append({
                "name": name, "title": s.stream.title, "game": s.stream.game_name(),
                "viewers": s.stream.viewers_count, "since": e["since"],
                "minutes": round(_minutes(e, s), 1), "reason": e["reason"], "guest": s.guest,
                "next_bonus_at": bonus if bonus > now else None, "drop": _drop(s),
            })
        return rows


def _drop(streamer):
    """What is earned on this channel: the reward of the hunter, otherwise the drop that is done next."""
    reward = hunted(streamer) if hunted else None
    if reward:
        return reward
    running = drops_filter.running(streamer)
    if not running:
        return None
    campaign, drops = running[0]
    return {"campaign": campaign["name"], "name": drops[0]["name"], "required": drops[0]["requiredMinutesWatched"],
            "minutes": drops_filter.progress(drops[0])}


def save(now=False):
    """Writes the entries to disk, once per minute at most."""
    global _saved
    with _lock:
        if not _entries or not now and time.time() - _saved < SAVE:
            return
        _saved = time.time()
        try:
            FILE.parent.mkdir(parents=True, exist_ok=True)
            mc.write_json(str(FILE), _entries)
        except OSError as error:
            logger.error(f"Slots could not be saved: {error!r}")


# --- Hooks into the miner -------------------------------------------------
_watch, _update_history = HLSPlayback.watch, Streamer.update_history


def watch(self, streamer):
    try:
        reason = _reason(streamer)  # before the request, which can take a few seconds
    except Exception:
        logger.debug("Reason unknown", exc_info=True)
        reason = None
    success = _watch(self, streamer)
    if success and _miner is not None:
        try:
            _note(streamer, reason)
        except Exception:  # the display must never hold up the watching
            logger.exception("Slot could not be noted")
    return success


def update_history(self, reason_code, earned, counter=1):
    _update_history(self, reason_code, earned, counter)
    if reason_code == "CLAIM":
        with _lock:
            _entries.setdefault(self.username, {})["bonus"] = time.time()


HLSPlayback.watch, Streamer.update_history = watch, update_history
Twitch.streak_order = staticmethod(streak_order)
