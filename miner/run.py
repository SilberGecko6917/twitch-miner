# -*- coding: utf-8 -*-
"""Starts the miner with the settings from config/settings.json: python run.py

It also loads the extensions (drops_filter, streak_store, slots, channel_sync, drops_status, drop_hunter,
images, streak_counts, streak_rescue, health, alerts, bet_records). They hook into the library without changing it.

All settings are changed in the panel, not here. Whatever works without a restart is applied right
after saving (apply_live). Start, stop and restart come through config/control.json; the current
state is in config/runtime/. The health check can ask for a restart, too. For a restart the process ends itself, Docker then starts it again
(restart: unless-stopped).
"""
import json
import logging
import os
import re
import signal
import sys
import threading
import time
from pathlib import Path

import upgrade  # noqa: F401  first of all: the other modules read files on import
import miner_config as mc
from messages import Message
import alerts  # before the notifiers are shielded below
import bet_records
import channel_sync
import drop_hunter
import drops_filter  # only watch-time drops, one channel with priority at most
import drops_status
import health
import images
import slots
import streak_counts
import streak_rescue
import streak_store  # noqa: F401  do not chase streaks again after a restart
from TwitchChannelPointsMiner import TwitchChannelPointsMiner
from TwitchChannelPointsMiner.classes.Chat import ChatPresence, ThreadChat
from TwitchChannelPointsMiner.classes.Discord import Discord
from TwitchChannelPointsMiner.classes.Gotify import Gotify
from TwitchChannelPointsMiner.classes.Matrix import Matrix
from TwitchChannelPointsMiner.classes.Pushover import Pushover
from TwitchChannelPointsMiner.classes.Settings import Events, FollowersOrder, Priority, Settings
from TwitchChannelPointsMiner.classes.Telegram import Telegram
from TwitchChannelPointsMiner.classes.Twitch import Twitch
from TwitchChannelPointsMiner.classes.Webhook import Webhook
from TwitchChannelPointsMiner.classes.entities.Bet import (
    BetSettings, Condition, DelayMode, FilterCondition, Strategy)
from TwitchChannelPointsMiner.classes.entities.PubsubTopic import PubsubTopic
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer, StreamerSettings
from TwitchChannelPointsMiner.logger import ColorPalette, LoggerSettings

logger = logging.getLogger("miner-ui")
BASE = Path(__file__).resolve().parent
CONFIG = BASE / "config"
SETTINGS, CONTROL = CONFIG / "settings.json", CONFIG / "control.json"
RUNTIME = CONFIG / "runtime"
STATE, EVENTS_FILE = RUNTIME / "state.json", RUNTIME / "events.jsonl"
SESSIONS = RUNTIME / "sessions.json"
RUNTIME.mkdir(parents=True, exist_ok=True)

restart = threading.Event()  # set by health.py if only a restart can help
STOP_TIMEOUT = 60  # seconds until a shutdown that hangs is cut short
ACTIVE = ("starting", "loading", "running")  # counts as uptime
UPTIME_GAP = 15 * 60  # a longer break resets the uptime
KEEP_SESSIONS = 10
CRASH_PAUSE = 15  # seconds before the restart after a crash
LOGIN_PAUSE = 300  # ... and if Twitch rejects the login: only a human can help then

# --- Remove secrets from all logs ----------------------------------------
# On DEBUG the miner writes the Twitch token, and urllib3 the webhook addresses.
REDACT = [
    (re.compile(r'("auth_token"\s*:\s*")[^"]+'), r"\1***"),
    (re.compile(r"((?:access_token|token)=)[^&\s\"']+"), r"\1***"),
    (re.compile(r"(oauth:|OAuth |Bearer )[A-Za-z0-9]+"), r"\1***"),
    (re.compile(r"(/bot)\d+:[^/\s\"]+"), r"\1***"),
    (re.compile(r"(/api/webhooks/)[^\s\"?]+"), r"\1***"),
]
_factory = logging.getLogRecordFactory()


def _redacting_factory(*args, **kwargs):
    record = _factory(*args, **kwargs)
    try:
        text = record.getMessage()
    except Exception:
        return record
    clean = text
    for pattern, replacement in REDACT:
        clean = pattern.sub(replacement, clean)
    if clean != text:
        record.msg, record.args = clean, ()
    return record


logging.setLogRecordFactory(_redacting_factory)


def archive(old):
    """Keeps the last state of the previous run before the new one overwrites it.

    The panel only looks every few seconds. If the restart is quicker, the points ledger would
    miss the last points otherwise (see ledger.finish).
    """
    if not old.get("started") or not old.get("streamers"):
        return
    sessions = [s for s in mc.read_json(str(SESSIONS), []) or [] if s["started"] != old["started"]]
    sessions.append({"started": old["started"], **{part: [
        {"name": s["name"], "gained": s["gained"], "history": s["history"]}
        for s in old.get(part, []) if s["history"] or s["gained"]] for part in ("streamers", "guests")}})
    mc.write_json(str(SESSIONS), sessions[-KEEP_SESSIONS:])


def last_seen(old):
    """The channels with their last balance, until they are loaded again, for example while stopped."""
    return [{"name": s["name"], "online": False, "points": s["points"], "gained": 0, "title": None, "game": None,
             "viewers": None, "history": {}, "watching": False, "streak": streak_counts.get(s["name"])} for s in old.get("streamers", [])]


def brief(error):
    """An error for comparing and reporting, without the changing name of the temporary file."""
    return f"{type(error).__name__}({error.strerror})" if isinstance(error, OSError) and error.strerror else repr(error)


class State:
    """State for the panel."""

    def __init__(self):
        for rest in RUNTIME.glob(".tmp-*"):  # from an interrupted run
            rest.unlink(missing_ok=True)
        old, channels = mc.read_json(str(STATE), {}) or {}, []
        try:
            archive(old)
            channels = last_seen(old)
        except (OSError, KeyError, TypeError, AttributeError) as error:
            print(f"Last state not readable: {error!r}", file=sys.stderr, flush=True)
            old = {}
        self.lock = threading.Lock()
        self.problem = None  # last trouble with writing, so that it is only reported once
        self.unsure = {}  # channel -> (preliminary starting value, since when), see _gained
        self.data = {"status": "starting", "error": None, "login_code": None,
                     # Twitch rejects the stored login. Stays until a request works again
                     "login_problem": old.get("login_problem") is True, "login_expires": None, "started": None, "applied_rev": None,
                     "username": None, "pending": [], "waiting": False,
                     "total": 0, "progress": 0, "slots": [], "streamers": channels, "guests": [], "health": None,
                     "wanted_guests": old.get("wanted_guests"),  # guests the panel lists, None: not known
                     # Uptime across restarts. Older states only know started and heartbeat
                     "uptime_since": old.get("uptime_since") or old.get("started"),
                     "last_active": old.get("last_active") or (old.get("heartbeat") if old.get("started") else None)}
        self.miner = self.applier = self.hunter = None

    def set(self, **values):
        """A full disk must not hold up anything here, the next regular state is only seconds away."""
        with self.lock:
            self.data.update(values)
        try:
            self.write()
        except OSError as error:
            if brief(error) != self.problem:
                self.problem = brief(error)
                print(f"State not saved: {self.problem}", file=sys.stderr, flush=True)

    def _gained(self, start, i, streamer):
        """Earned since the start. If the starting value is unknown (None), only what was reported counts.

        The starting value is filled in as soon as the balance is there. It has to stay the same for a
        few seconds: when points come in, the library changes the balance first and the history a
        moment later.
        """
        counted = sum(h["amount"] for h in list(streamer.history.values()))
        if i >= len(start) or streamer.channel_points < 0:
            return counted if i < len(start) else 0
        if start[i] is None:
            now, value = time.time(), streamer.channel_points - counted
            before, since = self.unsure.get(streamer.username, (None, 0))
            if value != before:
                self.unsure[streamer.username] = (value, now)
            if value != before or now - since < 3:
                return counted
            start[i] = value
        return streamer.channel_points - start[i]

    def _streamers(self):
        start = self.miner.original_streamers
        rows = []
        for i, s in enumerate(list(self.miner.streamers)):
            if s.guest:  # only watched for a drop, see drop_hunter.py
                continue
            stream = s.stream
            rows.append({
                "name": s.username, "online": bool(s.is_online),
                "points": max(0, s.channel_points),  # -1: not known yet
                "gained": self._gained(start, i, s),
                "title": stream.title if s.is_online else None,
                "game": stream.game_name() if s.is_online else None,
                "viewers": stream.viewers_count if s.is_online else None,
                "history": {k: dict(v) for k, v in list(s.history.items())},
                "streak": streak_counts.get(s.username),
            })
        return rows

    def write(self, sync=False):
        with self.lock:
            now = time.time()
            if self.miner is not None:
                rows = self.data["streamers"] = self._streamers()
                taken = self.data["slots"] = slots.slots()
                if self.hunter:
                    self.data.update(guests=self.hunter.guests(), wanted_guests=self.hunter.wanted())
                watched = {s["name"] for s in taken}
                for row in rows:
                    row["watching"] = row["name"] in watched
                if self.data["total"]:
                    # Two passes: first the channel ids, then the balances
                    done = len(rows) + sum(1 for r in rows if r["points"])
                    self.data["progress"] = min(99, round(50 * done / self.data["total"]))
                login_problem = getattr(self.miner.twitch, "login_problem", None)
                if login_problem is not None:
                    self.data["login_problem"] = login_problem
                if self.data["status"] in ("loading", "login") and self.miner.ws_pool is not None:
                    self.data["status"] = "running"
            if self.data["status"] in ACTIVE:
                if not self.data["uptime_since"] or now - (self.data["last_active"] or 0) > UPTIME_GAP:
                    self.data["uptime_since"] = now
                self.data["last_active"] = now
            self.data["heartbeat"] = now
            mc.write_json(str(STATE), self.data, sync)

    def finish(self):
        """The last state before the process ends."""
        try:
            self.write(sync=True)
            slots.save(now=True)
            drops_filter.save(now=True)
        except Exception as error:
            print(f"Last state not saved: {error!r}", file=sys.stderr, flush=True)


state = State()


class EventLog(logging.Handler):
    """Writes INFO and above as JSON lines, limited to KEEP entries."""

    KEEP = 3000

    def __init__(self):
        super().__init__(logging.INFO)
        lines = self._lines()[-self.KEEP:]
        self.next_id = (json.loads(lines[-1])["id"] + 1) if lines else 1
        self._rewrite(lines)

    @staticmethod
    def _lines():
        if not EVENTS_FILE.exists():
            return []
        good = []
        for line in EVENTS_FILE.read_text(encoding="utf-8").splitlines():
            try:
                json.loads(line)["id"]
                good.append(line)
            except (ValueError, KeyError, TypeError):
                pass
        return good

    def _rewrite(self, lines):
        tmp = EVENTS_FILE.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.writelines(line + "\n" for line in lines)
        os.replace(tmp, EVENTS_FILE)
        self.count = len(lines)

    def emit(self, record):
        if record.name.startswith("werkzeug"):
            return
        try:
            text = record.getMessage().strip()
            code = re.search(r"enter this code: (\S+)", text)
            if code:
                # Update the state without waiting for the file to be written
                state.data.update(status="login", login_code=code.group(1),
                                  login_expires=time.time() + 1800)
            elif record.funcName in ("run", "mine") and text.startswith(("Load ", "Loading data")):
                state.data.update(status="loading", login_code=None, login_expires=None)
                total = re.match(r"Loading data for (\d+)", text)
                if total:
                    state.data["total"] = int(total.group(1))
            event = getattr(record, "event", None)
            entry = {"id": self.next_id, "t": record.created, "level": record.levelname,
                     "event": str(event) if event else None, "msg": text[:2000]}
            self.next_id += 1
            with open(EVENTS_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            self.count += 1
            if self.count > self.KEEP * 2:
                self._rewrite(self._lines()[-self.KEEP:])
        except Exception:
            self.handleError(record)


def retired(name):
    """Has the channel been removed from the list? channel_sync.py answers this once it is running."""
    return False


def release_guest(name):
    """Counterpart in drop_hunter.py: the guest with this name, if there is one."""
    return None


def control():
    data = mc.read_json(CONTROL, {})
    return data if isinstance(data, dict) else {}


# --- Turn settings into objects of the miner -----------------------------
# Always true. The miner would understand None as "use the default filter".
NO_FILTER = {"by": "total_users", "where": "GTE", "value": 0}
NOTIFIERS = {"telegram": Telegram, "discord": Discord, "webhook": Webhook,
             "matrix": Matrix, "pushover": Pushover, "gotify": Gotify}
TOPICS = {"follow_raid": "raid", "make_predictions": "predictions-channel-v1",
          "claim_moments": "community-moments-channel-v1",
          "community_goals": "community-points-channel-v1"}


deliveries = {}  # service -> did the last message get through? For the health check


def shielded(name, send):
    """A service that does not answer costs this one message only.

    Messages are sent by the only thread that writes the log. If nobody caught the error, it would end
    up on the console together with address and token, so only its kind is mentioned here.
    """
    def guarded(self, message, event):
        try:
            send(self, message, event)  # also gets what is not wanted: a card can depend on the line before
            if str(event) in self.events:  # otherwise nothing was sent
                deliveries[name] = True
        except Exception as error:
            deliveries[name] = False
            logger.warning(f"{type(self).__name__}: message not sent ({type(error).__name__})")

    return guarded


for _name, _service in NOTIFIERS.items():
    _service.send = shielded(_name, _service.send)


def effective(settings, name=None):
    """Default values plus the deviations of the streamer."""
    result = {**settings["defaults"], "bet": dict(settings["defaults"]["bet"])}
    for s in settings["streamers"]:
        if s["username"] == name:
            result.update({k: v for k, v in s["overrides"].items() if k != "bet"})
            result["bet"].update(s["overrides"].get("bet", {}))
    return result


def bet_values(bet):
    values = dict(bet)
    flt = values.pop("filter")
    flt = flt if flt["enabled"] else NO_FILTER
    values["filter_condition"] = FilterCondition(
        by=flt["by"], where=Condition[flt["where"]], value=flt["value"])
    values["strategy"] = Strategy[values["strategy"]]
    values["delay_mode"] = DelayMode[values["delay_mode"]]
    return values


def streamer_settings(values):
    values = dict(values)
    bet = BetSettings(**bet_values(values.pop("bet")))
    return StreamerSettings(chat=ChatPresence[values.pop("chat")], bet=bet, **values)


def notifier(name, values):
    values = dict(values)
    if not values.pop("enabled"):
        return None
    values.pop("weekly", None)  # the weekly report is sent by the panel (webui/weekly.py)
    values["events"] = [Events[e] for e in values["events"]]
    if name == "telegram" and not values["chat_id"].startswith("@"):
        values["chat_id"] = int(values["chat_id"])
    try:
        return NOTIFIERS[name](**values)
    except Exception as error:  # for example if the Matrix server cannot be reached
        logger.error(f"{name}: notifications not available ({type(error).__name__})")
        return None


def build(settings):
    log = dict(settings["logger"])
    colors = log.pop("colors")
    log["console_level"] = getattr(logging, log["console_level"])
    log["file_level"] = getattr(logging, log["file_level"])
    miner = TwitchChannelPointsMiner(
        username=settings["username"],
        claim_drops_startup=settings["claim_drops_startup"],
        priority=[Priority[p] for p in settings["priority"]],
        enable_analytics=settings["analytics"]["enabled"],
        disable_ssl_cert_verification=settings["disable_ssl_cert_verification"],
        disable_at_in_nickname=settings["disable_at_in_nickname"],
        logger_settings=LoggerSettings(
            color_palette=ColorPalette(**colors), **log,
            **{name: notifier(name, n) for name, n in settings["notifications"].items()}),
        streamer_settings=streamer_settings(settings["defaults"]),
    )
    targets = dict(
        streamers=[
            Streamer(s["username"], settings=streamer_settings(effective(settings, s["username"])))
            for s in settings["streamers"] if s["enabled"]
        ],
        blacklist=settings["blacklist"]
        + [s["username"] for s in settings["streamers"] if not s["enabled"]],
        followers=settings["followers"],
        followers_order=FollowersOrder[settings["followers_order"]],
    )
    return miner, targets


# --- Changes while running ------------------------------------------------
def gate(method, switch):
    """The miner only checks these switches on start; here "off" works right away."""
    original = getattr(Twitch, method)

    def guarded(self, target, *args):
        streamer = getattr(target, "streamer", target)
        if getattr(streamer.settings, switch):
            return original(self, target, *args)

    setattr(Twitch, method, guarded)


gate("make_predictions", "make_predictions")
gate("update_raid", "follow_raid")
gate("claim_moment", "claim_moments")


def restart_part(settings):
    """Everything the miner only reads on start: part (key in messages.py) -> value."""
    log = {k: v for k, v in settings["logger"].items() if k != "colors"}
    return {
        "account": settings["username"],
        "channels": [
            [s["username"] for s in settings["streamers"] if s["enabled"]],
            sorted(settings["blacklist"]
                   + [s["username"] for s in settings["streamers"] if not s["enabled"]]),
            settings["followers"], settings["followers_order"] if settings["followers"] else None],
        "log": log,
        "analytics": settings["analytics"],
        "certificates": settings["disable_ssl_cert_verification"],
    }


def topics(miner):
    return {str(t) for ws in miner.ws_pool.ws for t in ws.topics}


def ready(miner):
    """Only once the miner itself has subscribed to all channels."""
    if miner.ws_pool is None:
        return False
    regular = [s for s in list(miner.streamers) if not s.guest]
    if not regular:  # no channels yet: the channel sync adds them as soon as there are any
        return any(t.startswith("community-points-user-v1.") for t in topics(miner))
    last = PubsubTopic("video-playback-by-id", streamer=regular[-1])
    return str(last) in topics(miner)


def start_drops(miner, lock=threading.Lock()):
    """The drop sync only starts once a channel needs it."""
    with lock:  # channel sync and settings can arrive here at the same time
        if miner.sync_campaigns_thread is None and any(s.settings.claim_drops for s in miner.streamers):
            miner.start_sync_campaigns()


def apply_live(miner, old, new):
    """Applies everything that works without a restart."""
    miner.priority[:] = [Priority[p] for p in new["priority"]]
    Settings.disable_at_in_nickname = new["disable_at_in_nickname"]
    Settings.logger.color_palette = ColorPalette(**new["logger"]["colors"])
    for name, values in new["notifications"].items():
        if values != old["notifications"][name]:
            deliveries.pop(name, None)  # new credentials, new chance
            setattr(Settings.logger, name, notifier(name, values))

    known, pool = topics(miner), miner.ws_pool

    def subscribe(topic):
        if str(topic) not in known:
            known.add(str(topic))
            pool.submit(topic)

    for streamer in [s for s in list(miner.streamers) if not s.guest]:
        before, after = effective(old, streamer.username), effective(new, streamer.username)
        if before == after:
            continue
        # Keep the objects: running bets refer to the same settings
        for key, value in bet_values(after["bet"]).items():
            setattr(streamer.settings.bet, key, value)
        for key in mc.SWITCHES:
            setattr(streamer.settings, key, after[key])
        for key, topic in TOPICS.items():
            if after[key]:
                subscribe(PubsubTopic(topic, streamer=streamer))
        if after["make_predictions"]:
            subscribe(PubsubTopic("predictions-user-v1",
                                  user_id=miner.twitch.twitch_login.get_user_id()))
        if before["chat"] != after["chat"]:
            streamer.settings.chat = ChatPresence[after["chat"]]
            if after["chat"] == "NEVER":
                streamer.leave_chat()
            else:
                if streamer.irc_chat is None:
                    streamer.irc_chat = ThreadChat(
                        miner.username, miner.twitch.twitch_login.get_auth_token(), streamer.username)
                streamer.toggle_chat()


class Applier:
    """Compares stored settings with the active ones and applies changes."""

    def __init__(self, settings):
        self.started_with = self.active = settings
        self.mtime = None

    def check(self):
        mtime = SETTINGS.stat().st_mtime_ns
        if mtime == self.mtime:
            return
        new, errors = mc.validate(mc.read_json(SETTINGS, {}) or {})
        if errors:
            self.mtime = mtime
            return
        if new != self.active:
            if state.miner is None or not ready(state.miner):
                state.set(waiting=True)  # try again after loading
                return
            apply_live(state.miner, self.active, new)
            self.active = new
            logger.info("New settings applied")
        self.mtime = mtime
        a, b = restart_part(self.started_with), restart_part(new)
        pending = [Message(key).pack() for key in a if a[key] != b[key]]
        if state.miner is not None and ready(state.miner):
            start_drops(state.miner)
        state.set(applied_rev=mc.revision(new), pending=pending, waiting=False)


def watch(initial, running):
    """Reacts to stop, restart and changed settings."""
    ticks, problems = 0, {}

    def attempt(name, task):
        """Every task on its own: if one gets stuck, heartbeat and stop go on anyway."""
        try:
            result, problem = task(), None
        except Exception as error:
            result, problem = None, brief(error)
        if problem and problem != problems.get(name):  # report the same error only once
            logger.error(f"{name}: {problem}", exc_info=True)
        problems[name] = problem
        return result

    def stop_wanted():
        now = control()
        return restart.is_set() or bool(now.get("paused")) or now.get("restart") != initial.get("restart")

    while True:
        time.sleep(1)
        if attempt("control.json not readable", stop_wanted):
            attempt("State not saved", lambda: state.set(status="stopping"))
            if running.is_set():
                os.kill(os.getpid(), signal.SIGTERM)
                # The clean shutdown ends the process. If it hangs, STOP_TIMEOUT is the limit
                for _ in range(STOP_TIMEOUT // 5):
                    time.sleep(5)
                    state.finish()
            os._exit(0)
        ticks += 1
        if state.applier is not None:
            attempt("Settings not applied", state.applier.check)
        if ticks % 5 == 0:
            attempt("State not saved", state.write)
            attempt("Slots not saved", slots.save)


def wait_while_paused():
    while control().get("paused"):
        state.set(status="paused")
        time.sleep(2)


def load_settings():
    """Waits until there are valid settings."""
    while True:
        raw = mc.read_json(SETTINGS)
        settings, errors = mc.validate(raw or {})
        if raw is not None and not errors:
            return settings
        broken = sorted(CONFIG.glob(f"{SETTINGS.name}.corrupt-*"))
        if raw is not None:
            problem = [[path, text] for path, text in list(errors.items())[:5]]
        elif broken:
            problem = [[None, Message("settings_corrupt", file=broken[-1].name)]]
        else:
            problem = [[None, Message("nothing_saved")]]
        # The panel translates "problem", "error" is for everybody else
        state.set(status="error", error="; ".join(f"{path}: {text}" if path else str(text) for path, text in problem),
                  problem=[[path, text.pack()] for path, text in problem])
        time.sleep(3)


def check_analytics(folder):
    """Moves half-written history files aside.

    With such a file the library fails every time points come in, even before they are counted.
    """
    for path in folder.glob("*.json"):
        with open(path, "rb") as f:
            size = f.seek(0, os.SEEK_END)
            f.seek(max(0, size - 64))
            if not f.read().rstrip().endswith(b"}"):
                mc.set_aside(str(path))


def main():
    os.chdir(BASE)  # the library creates cookies/, logs/ and analytics/ in the working directory
    # Until the miner sets up its own handler. As the first process in a container, Python
    # would ignore the signal otherwise
    signal.signal(signal.SIGTERM, lambda *_: os._exit(0))
    channel_sync.start(sys.modules[__name__])
    alerts.start(sys.modules[__name__])
    bet_records.install()
    wait_while_paused()
    initial, running = control(), threading.Event()
    threading.Thread(target=watch, args=(initial, running), name="Control", daemon=True).start()
    settings = load_settings()

    if initial.get("relogin"):
        # Confirmed in the panel: throw away the stored login. Tick off the order first, otherwise the
        # miner would sign out again after every restart if the disk is full
        initial.pop("relogin")
        mc.write_json(str(CONTROL), initial)
        (BASE / "cookies" / f"{settings['username']}.pkl").unlink(missing_ok=True)
        state.data["login_problem"] = False

    logging.getLogger().addHandler(EventLog())
    state.set(status="starting", error=None, problem=None, started=time.time(), streamers=[],
              applied_rev=mc.revision(settings), username=settings["username"])
    if settings["analytics"]["enabled"]:
        check_analytics(BASE / "analytics" / settings["username"])
    miner, targets = build(settings)
    if settings["analytics"]["enabled"]:
        try:
            miner.analytics(host="0.0.0.0", port=5000, refresh=settings["analytics"]["refresh"],
                            days_ago=settings["analytics"]["days_ago"])
        except Exception as error:  # loads files from GitHub on the first start
            logger.error(f"Old dashboard not available ({type(error).__name__})")
    slots.connect(miner)
    state.miner, state.applier = miner, Applier(settings)
    running.set()
    module = sys.modules[__name__]
    drops = drops_status.start(module)
    drop_hunter.start(module, drops)
    checkup = health.start(module, drops)
    images.start(module)
    streak_rescue.start(module, streak_counts.start(module))
    try:
        # run() instead of mine(): mine() does not pass on followers_order
        miner.run(**targets)
        problem = "has ended"
    except Exception as error:
        problem = f"has crashed: {error!r}"
        logger.error("Unexpected error", exc_info=True)
    finally:  # also for the clean shutdown, which comes by here as SystemExit
        state.finish()
    # Only an error gets here. Other threads are still running, the process would stay around half
    # dead and look healthy. So end it completely, Docker starts it again
    pause = LOGIN_PAUSE if state.data["login_problem"] else CRASH_PAUSE
    logger.error(f"The miner {problem}. Restart in {pause} seconds")
    if not state.data["login_problem"]:  # that one is reported on its own
        checkup.crashed()
    time.sleep(pause)
    state.finish()
    os._exit(1)


if __name__ == "__main__":
    main()
