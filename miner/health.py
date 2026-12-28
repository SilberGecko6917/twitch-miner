# -*- coding: utf-8 -*-
"""
Health check: does everything really work? Looks once a minute at login, connection, watching, points, drops,
alerts, disk space and background tasks.

The result is in state.json (health), the panel shows it. A problem that lasts is reported once as HEALTH_PROBLEM,
its end as HEALTH_OK. If the miner has stopped watching, it is restarted, a few times a day at most. If the whole miner is gone, the panel reports that instead (webui/watchdog.py).

Nothing here asks Twitch anything. The check only looks at what the miner does anyway.
"""
import logging
import shutil
import threading
import time

import miner_config as mc
import slots
from messages import Message
from TwitchChannelPointsMiner.classes.Settings import Events, Settings
from TwitchChannelPointsMiner.classes.Twitch import Twitch
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer

EVERY = 60                 # seconds between two rounds
CONFIRM = 2                # so many bad rounds in a row before a problem is reported
QUIET = 3600               # the same problem is not reported again within this time
SETTLED = 10 * 60          # after a crash the miner has to run this long to count as healthy
LOADING = 60 * 60          # loading hundreds of channels takes minutes, not longer than this
LOGIN = 5 * 60             # how long the code for signing in may wait
CONNECTION = 5 * 60
REQUESTS, FAILURES = 5 * 60, 3  # Twitch counts as down after this time and at least so many failed requests
WATCHING = 10 * 60
RESTART_AFTER = 20 * 60    # without any stream for this long, although channels are live, the miner is restarted
RESTARTS, RESTARTS_WITHIN = 3, 86400  # more do not help, then the reason is somewhere else
RESTART_PAUSE = 60 * 60    # between two of these restarts
POINTS = 45 * 60           # watching brings points about every 5 minutes
DROPS = 30 * 60
SPACE_LOW, SPACE_OUT = 500, 50  # MB

# The names in the log. The panel recognizes them there (labels.js) and has its own in both languages.
NAMES = {"miner": "Miner", "login": "Login", "connection": "Connection", "twitch": "Twitch", "watching": "Watching", "points": "Points",
         "drops": "Drops", "alerts": "Alerts", "storage": "Storage", "tasks": "Tasks"}
# These cannot work as long as one of the first ones has a problem. One cause, one message
CAUSES = ("login", "connection", "twitch")
DEPENDING = ("watching", "points", "drops")
TASKS = ("Channel sync", "Drops status", "Drop hunter", "Images", "Streak counts", "Streak rescue")

logger = logging.getLogger("TwitchChannelPointsMiner.health")
OK, WARNING, ERROR, IDLE = "ok", "warning", "error", "idle"

_requests = {"since": None, "count": 0}  # failed requests in a row
_requests_lock = threading.Lock()
_earned = 0  # when points for watching came in last


def minutes(seconds):
    return max(1, round(seconds / 60))


class Health:
    def __init__(self, run):
        self.run, self.file, self.lock = run, run.RUNTIME / "health.json", threading.RLock()
        data = mc.read_json(str(self.file), {})
        data = data if isinstance(data, dict) else {}
        # Problems that are not over yet: key -> {since, reported}, and when each was reported last. Both survive
        # a restart, otherwise a miner that crashes over and over would send a message every time
        self.open = {k: v for k, v in (data.get("open") or {}).items() if k in NAMES and isinstance(v, dict) and {"since", "reported"} <= v.keys()}
        self.reported = {k: v for k, v in (data.get("reported") or {}).items() if k in NAMES}
        restarts = data.get("restarts")
        self.restarts = [t for t in restarts if isinstance(t, (int, float))] if isinstance(restarts, list) else []  # when the check restarted the miner
        self.halted = False  # watching has stopped for good, only a restart can help
        self.rounds = {}  # key -> bad rounds in a row
        self.lasting = {}  # condition -> since when it is true
        self.seen = set()  # background tasks that were running
        self.drops = None  # DropsStatus, set by start()
        self.broken = set()  # checks that failed themselves, reported only once
        self.full = None  # why the last writing failed

    # --- The checks: each returns (state, Message) ---------------------------
    def last(self, name, condition, now):
        """For how many seconds the condition has been true."""
        if not condition:
            self.lasting.pop(name, None)
            return 0
        return now - self.lasting.setdefault(name, now)

    def miner(self, miner, now):
        ready = self.last("ready", self.run.ready(miner), now)
        if "miner" in self.open and ready < SETTLED:
            return WARNING, Message("health_crashed")
        if not self.run.ready(miner):
            busy = self.last("loading", self.run.state.data["status"] != "login", now)
            if busy > LOADING:
                return WARNING, Message("health_loading_long", minutes=minutes(busy))
            return OK, Message("health_loading")
        self.lasting.pop("loading", None)
        return OK, Message("health_running")

    def login(self, miner, now):
        problem = getattr(miner.twitch, "login_problem", None)
        waiting = self.last("login", self.run.state.data["status"] == "login", now)
        if problem:
            return ERROR, Message("health_login_rejected")
        if waiting > LOGIN:
            return ERROR, Message("health_login_waiting")
        if waiting or problem is None:
            return IDLE, Message("health_not_yet")
        return OK, Message("health_login")

    def connection(self, miner, now):
        pool = miner.ws_pool
        if pool is None:
            return IDLE, Message("health_not_yet")
        with pool.outage_lock:
            down = min(pool.outage["down"].values(), default=now)
        if now - down > CONNECTION:
            return ERROR, Message("health_connection_down", minutes=minutes(now - down))
        return OK, Message("health_connection")

    def twitch(self, miner, now):
        with _requests_lock:
            since, count = _requests["since"], _requests["count"]
        if since and count >= FAILURES and now - since > REQUESTS:
            return ERROR, Message("health_twitch_down", minutes=minutes(now - since))
        return OK, Message("health_twitch")

    def watching(self, miner, now):
        if not self.run.ready(miner):
            return IDLE, Message("health_not_yet")
        problem = self.open.get("watching", {})
        if not miner.minute_watcher_thread.is_alive():
            self.halted = True
            return ERROR, Message("health_restart_useless" if problem.get("gave_up") else "health_watching_dead")
        wanted = slots.selection(list(miner.streamers), list(miner.priority))
        due = self.last("watching", bool(wanted), now)
        if not wanted:
            return IDLE, Message("health_nobody_live")
        silent = min(due, now - miner.twitch.hls.last_success)
        if silent > WATCHING:
            self.halted = silent > RESTART_AFTER
            return ERROR, Message("health_restart_useless") if problem.get("gave_up") else Message("health_watching_none", minutes=minutes(silent))
        if problem and miner.twitch.hls.last_success < problem["since"]:
            return IDLE, Message("health_not_yet")  # just restarted: only a stream that plays ends the problem
        return OK, Message("health_watching")

    def points(self, miner, now):
        """Guests and channels without a balance do not count: those may not have channel points at all."""
        balances = {s.username: s.channel_points for s in list(miner.streamers)}
        watching = any(not s["guest"] and balances.get(s["name"], 0) > 0 for s in slots.slots())
        due = self.last("points", watching, now)
        if not watching:
            return IDLE, Message("health_nobody_watched")
        silent = min(due, now - _earned)
        if silent > POINTS:
            return WARNING, Message("health_points_none", minutes=minutes(silent))
        return OK, Message("health_points")

    def drops_(self, miner, now):
        if not any(s.settings.claim_drops for s in list(miner.streamers)):
            return IDLE, Message("health_drops_off")
        ready = self.last("drops", self.run.ready(miner), now)
        if not ready:
            return IDLE, Message("health_not_yet")
        sync = miner.sync_campaigns_thread
        if sync is not None and not sync.is_alive():
            return ERROR, Message("health_drops_dead")
        old = min(ready, now - (self.drops.updated or 0))
        if old > DROPS:
            return WARNING, Message("health_drops_old", minutes=minutes(old))
        return OK, Message("health_drops")

    def alerts(self, miner, now):
        on = [name for name, n in self.run.state.applier.active["notifications"].items() if n["enabled"]]
        if not on:
            return IDLE, Message("health_alerts_off")
        bad = [name.capitalize() for name in on
               if getattr(Settings.logger, name, None) is None or self.run.deliveries.get(name) is False]
        if bad:
            return WARNING, Message("health_alerts_failed", services=", ".join(bad))
        return OK, Message("health_alerts")

    def storage(self, miner, now):
        free = shutil.disk_usage(self.run.CONFIG).free // 2**20
        if self.full:
            return ERROR, Message("health_storage_failed", error=self.full)
        if free < SPACE_LOW:
            return ERROR if free < SPACE_OUT else WARNING, Message("health_storage_low", free=free)
        return OK, Message("health_storage")

    def tasks(self, miner, now):
        alive = {t.name for t in threading.enumerate()}
        self.seen |= alive & set(TASKS)
        dead = sorted(self.seen - alive)
        if dead:
            return ERROR, Message("health_tasks_dead", names=", ".join(dead))
        return OK, Message("health_tasks")

    # --- One round -----------------------------------------------------------
    def results(self, miner, now):
        """key -> (state, Message)"""
        out, self.halted = {}, False
        for key in NAMES:
            if key in DEPENDING and any(out[c][0] == ERROR for c in CAUSES if c in out):
                # Afterwards they get their full time again
                self.lasting.pop(key, None)
                out[key] = IDLE, Message("health_blocked")
                continue
            try:
                out[key] = getattr(self, "drops_" if key == "drops" else key)(miner, now)
            except Exception as error:  # the check itself must never be the problem
                if key not in self.broken:
                    self.broken.add(key)
                    logger.error(f"Health check of {NAMES[key]} not possible: {error!r}", exc_info=True)
                out[key] = IDLE, Message("health_unknown")
        return out

    def round(self, miner):
        with self.lock:
            now = time.time()
            results = self.results(miner, now)
            for key, (state, message) in results.items():
                if state in (WARNING, ERROR):
                    self.rounds[key] = self.rounds.get(key, 0) + 1
                    entry = self.open.setdefault(key, {"since": now, "reported": False})
                    if self.rounds[key] >= CONFIRM:
                        if key == "watching" and self.halted:
                            self.restart(entry, now)
                        self.report(key, entry, message, now)
                else:
                    self.rounds.pop(key, None)
                    if state == OK and key in self.open:
                        self.solved(key, now)
            self.run.state.data["health"] = {"checked": now, "checks": [
                {"key": key, "state": state, "text": message.pack(),
                 "since": self.open[key]["since"] if state in (WARNING, ERROR) else None}
                for key, (state, message) in results.items()]}
            self.save()

    def report(self, key, entry, message, now):
        if entry["reported"] or now - self.reported.get(key, 0) < QUIET:
            return
        self.announce(key, entry, message, now)

    def announce(self, key, entry, message, now):
        entry["reported"], self.reported[key] = True, now
        logger.warning(f"Health check: {NAMES[key]} has a problem. {message}",
                       extra={"emoji": ":rotating_light:", "event": Events.HEALTH_PROBLEM})

    def restart(self, entry, now):
        """Watching has stopped: restart the miner. If that did not help several times, say so and leave it alone."""
        recent = [t for t in self.restarts if now - t < RESTARTS_WITHIN]
        if len(recent) >= RESTARTS:
            if not entry.get("gave_up"):
                entry["gave_up"] = True
                self.announce("watching", entry, Message("health_restart_useless"), now)
            return
        if recent and now - recent[-1] < RESTART_PAUSE:
            return
        self.restarts = [*recent, now]
        self.save()
        if self.full:  # the next process would not know about this restart and could do it over and over
            self.restarts = recent
            return
        self.announce("watching", entry, Message("health_restart"), now)
        self.save()
        self.run.restart.set()

    def solved(self, key, now):
        entry = self.open.pop(key)
        if entry["reported"]:  # nobody has to hear about the end of something they never heard of
            logger.info(f"Health check: {NAMES[key]} works again (problem lasted {minutes(now - entry['since'])} min)",
                        extra={"emoji": ":white_check_mark:", "event": Events.HEALTH_OK})

    def crashed(self):
        """Called by run.py before the process ends. The next one says when everything is fine again."""
        with self.lock:
            now = time.time()
            self.report("miner", self.open.setdefault("miner", {"since": now, "reported": False}), Message("health_crash"), now)
            self.save()

    def save(self):
        """Also the test whether the disk accepts anything, so it writes in every round."""
        try:
            mc.write_json(str(self.file), {"open": self.open, "reported": self.reported, "restarts": self.restarts}, sync=False)
            self.full = None
        except OSError as error:
            self.full = error.strerror or type(error).__name__

    def loop(self):
        while True:
            time.sleep(EVERY)
            miner = self.run.state.miner
            try:
                if miner is not None and miner.running and self.run.state.data["status"] != "stopping":
                    self.round(miner)
            except Exception as error:
                logger.error(f"Health check: {error!r}", exc_info=True)


# --- Hooks into the miner -------------------------------------------------
_post, _update_history = Twitch.post_gql_request, Streamer.update_history


def _answered(success):
    with _requests_lock:
        if success:
            _requests.update(since=None, count=0)
        else:
            _requests.update(since=_requests["since"] or time.time(), count=_requests["count"] + 1)


def post_gql_request(self, json_data):
    try:
        answer = _post(self, json_data)
    except Exception:
        _answered(False)
        raise
    # A rejected login is an answer, too. The check of the login takes care of it
    _answered(isinstance(answer, list) or bool(answer.get("data")) or answer.get("error") == "Unauthorized")
    return answer


def update_history(self, reason_code, earned, counter=1):
    global _earned
    _update_history(self, reason_code, earned, counter)
    if reason_code in ("WATCH", "CLAIM"):
        _earned = time.time()


Twitch.post_gql_request, Streamer.update_history = post_gql_request, update_history


def start(run, drops):
    health = Health(run)
    health.drops = drops
    threading.Thread(target=health.loop, name="Health check", daemon=True).start()
    return health
