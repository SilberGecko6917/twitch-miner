"""Offline test: what used to throw the miner off its stride over days and weeks. Every case runs in its own process.

    python tests/test_long_running.py              all of them
    python tests/test_long_running.py watch_loop   only one
"""
import io
import json
import logging
import os
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

CASES = {}
real_sleep, real_time = time.sleep, time.time
MINUTE = 60


def case(text):
    def remember(f):
        CASES[f.__name__] = (text, f)
        return f
    return remember


def wait(f, seconds=10):
    end = real_time() + seconds
    while real_time() < end:
        if f():
            return True
        real_sleep(0.02)
    return False


# --- Rebuilt surroundings -------------------------------------------------
messages = []  # (level, event, text)


class Catcher(logging.Handler):
    def emit(self, record):
        messages.append((record.levelname, str(getattr(record, "event", None)), record.getMessage()))


def library():
    """Loads the library with the extensions and catches all log lines."""
    import run
    from TwitchChannelPointsMiner.classes.Settings import Settings
    from TwitchChannelPointsMiner.logger import LoggerSettings
    Settings.logger, Settings.enable_analytics = LoggerSettings(), False
    logging.getLogger().addHandler(Catcher())
    logging.getLogger().setLevel(logging.INFO)
    logging.lastResort = None
    return run


class Login:
    username = "me"

    def get_auth_token(self):
        return "x"

    def get_user_id(self):
        return "99"


def new_twitch(answer):
    """The real class Twitch; answer(operation, variables) replaces the servers."""
    from TwitchChannelPointsMiner.classes.Twitch import Twitch
    Twitch.post_gql_request = lambda self, d: answer(d["operationName"], d.get("variables") or {})
    Twitch.login = lambda self: None
    Twitch.get_spade_url = lambda self, s: setattr(s.stream, "spade_url", "https://spade")
    t = Twitch("me", "UA")
    t.twitch_login = Login()
    return t


def channel(name, online=True, stream="s1", points=100, chat="NEVER"):
    from TwitchChannelPointsMiner.classes.Chat import ChatPresence
    from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer, StreamerSettings
    values = StreamerSettings()
    values.default()
    values.chat = ChatPresence[chat]
    s = Streamer(name, settings=values)
    s.channel_id, s.is_online, s.online_at, s.channel_points = name, online, 1 if online else 0, points
    s.stream.broadcast_id, s.stream.title = stream, "Title"
    s.stream.game = {"id": "7", "name": "Mistwood", "displayName": "Mistwood"}
    s.stream.spade_url, s.stream.payload, s.stream.watch_streak_missing = "https://spade", [], False
    s.stream._Stream__last_update = time.time()
    return s


def new_miner(run, twitch):
    """TwitchChannelPointsMiner without a network: only run() is real, not the threads and the WebSocket."""
    from TwitchChannelPointsMiner import TwitchChannelPointsMiner
    from TwitchChannelPointsMiner.classes.Settings import Settings
    from TwitchChannelPointsMiner.classes.Twitch import Twitch
    from TwitchChannelPointsMiner.classes.TwitchWebSocket import TwitchWebSocket
    for name in ("TwitchChannelPointsMiner.TwitchChannelPointsMiner", "TwitchChannelPointsMiner.classes.WebSocketsPool"):
        sys.modules[name].internet_connection_available = lambda: True
    TwitchWebSocket.run_forever = lambda self, **_: None
    Twitch.send_minute_watched_events = lambda *_: None
    Twitch.sync_campaigns = lambda self, streamers: drops_started.append(streamers)
    Settings.streamer_settings = run.streamer_settings(run.mc.DEFAULTS["defaults"])
    Settings.streamer_settings.chat = run.ChatPresence.NEVER
    m = TwitchChannelPointsMiner.__new__(TwitchChannelPointsMiner)
    m.username, m.twitch, m.claim_drops_startup, m.priority = "me", twitch, False, []
    m.streamers, m.original_streamers, m.events_predictions = [], [], {}
    m.minute_watcher_thread = m.sync_campaigns_thread = m.ws_pool = m.start_datetime = m.logs_file = m.queue_listener = None
    m.session_id, m.running = "test", False
    return m


drops_started = []


def launch(m, errors, **targets):
    def go():
        try:
            m.run(**targets)
        except Exception as e:
            errors.append(e)
    thread = threading.Thread(target=go, daemon=True)
    thread.start()
    return thread


def points(value):
    return {"data": {"community": {"channel": {"self": {"communityPoints": {"balance": value, "activeMultipliers": [], "availableClaim": None}}}}}}


def follows(*names):
    return {"data": {"user": {"follows": {"edges": [{"node": {"login": n}, "cursor": n} for n in names], "pageInfo": {"hasNextPage": False}}}}}


OFFLINE = {"data": {"user": {"stream": None}}}


def live(name):
    return {"data": {"user": {"stream": {"id": f"s-{name}", "tags": [], "viewersCount": 3},
                              "broadcastSettings": {"title": "T", "game": {"id": "7", "name": "Mistwood", "displayName": "Mistwood"}}}}}


# --- Crash ----------------------------------------------------------------
@case("a crash in miner.run() ends the whole process, the last state is saved")
def crash():
    import miner_config as mc
    script = """
import signal, threading, time
sleep = time.sleep
time.sleep = lambda s: sleep(min(s, 0.3))
import run
class Channel:
    username, is_online, channel_points, history, channel_id, stream, guest = "a", False, 100, {}, "1", None, False
class Miner:
    def __init__(self):
        self.streamers, self.original_streamers, self.ws_pool, self.priority = [Channel()], [100], None, []
        self.running, self.twitch, self.sync_campaigns_thread = True, None, None
    def run(self, **_):
        threading.Thread(target=lambda: [sleep(1) for _ in range(60)]).start()  # goes on running
        sleep(1)
        self.streamers[0].channel_points, self.streamers[0].history = 160, {"CLAIM": {"counter": 1, "amount": 60}}
        raise KeyError("data")
run.build = lambda settings: (Miner(), {})
run.main()
"""
    settings, errors = mc.validate({"username": "me", "analytics": {"enabled": False}})
    assert not errors
    Path("config/runtime").mkdir(parents=True, exist_ok=True)
    mc.write_json("config/settings.json", settings)
    p = subprocess.Popen([sys.executable, "-c", script], stderr=subprocess.DEVNULL)
    try:
        code = p.wait(15)
    except subprocess.TimeoutExpired:
        p.kill()
        raise AssertionError("the process lives on after the crash") from None
    assert code == 1, code
    assert mc.read_json("config/runtime/state.json")["streamers"][0]["points"] == 160
    texts = [json.loads(line)["msg"] for line in open("config/runtime/events.jsonl", encoding="utf-8")]
    assert any("has crashed" in t and "KeyError" in t for t in texts), texts


@case("a broken answer costs only that one channel, at the start and when refreshing")
def one_channel():
    run = library()
    loaded = []

    def answer(kind, v):
        name = v.get("login") or v.get("channelLogin") or v.get("channel")
        if kind == "GetIDFromLogin":
            return {"error": "service unavailable"} if name == "b" else {"data": {"user": {"id": name}}}
        if kind == "ChannelPointsContext":
            loaded.append(name)
            return {"data": {"community": {"channel": None}}} if name == "c" else points(100)
        return live(name) if kind == "VideoPlayerStreamInfoOverlayChannel" else {}

    m = new_miner(run, new_twitch(answer))
    clock = [real_time()]

    def sleep(s):
        clock[0] += s
        real_sleep(0.001)

    time.sleep, time.time = sleep, lambda: clock[0]
    errors = []
    thread = launch(m, errors, streamers=["a", "b", "c", "d"])
    assert wait(lambda: errors or m.ws_pool is not None and loaded.count("d") >= 3 and loaded.count("a") >= 3), loaded
    assert not errors and thread.is_alive(), errors
    assert [s.username for s in m.streamers] == ["a", "c", "d"] and loaded.count("c") >= 3, "c is tried again"
    m.running = False


# --- Watch loop -----------------------------------------------------------
def watching(twitch, streamers, rules, seconds):
    """Lets the real loop run, the clock jumps ahead with every pause. Returns [(time, channel)]."""
    from hls_playback import HLSPlayback
    clock, start, watched = [real_time()], real_time(), []
    original = HLSPlayback.watch
    HLSPlayback.watch = lambda self, s: watched.append((clock[0] - start, s.username)) or original(self, s)

    def sleep(s):
        if threading.current_thread() is not thread:
            return real_sleep(0.01)
        clock[0] += s
        if clock[0] - start > seconds:
            twitch.running = False

    time.sleep, time.time = sleep, lambda: clock[0]
    thread = threading.Thread(target=twitch.send_minute_watched_events, args=(streamers, rules), daemon=True)
    thread.start()
    thread.join(8)
    time.sleep, time.time = real_sleep, real_time
    hangs = thread.is_alive()
    twitch.running, HLSPlayback.watch = False, original
    assert not hangs, "the loop runs without a pause"
    return watched


@case("a channel whose check fails does not hold up the watch loop")
def watch_loop():
    library()
    import requests
    from hls_playback import HLSPlayback
    from TwitchChannelPointsMiner.classes.Settings import Priority
    requests.post = lambda *_, **__: SimpleNamespace(status_code=204)
    HLSPlayback._HLSPlayback__poll = lambda self, state: None
    for reply in ({"error": "Unauthorized", "status": 401}, {"data": {"user": None}}, {"data": None, "errors": [{"message": "x"}]},
                  {"data": {"user": {"stream": {"id": "1"}}}}):
        t = new_twitch(lambda kind, v: reply)
        old, fresh = channel("old"), channel("fresh")
        old.stream._Stream__last_update = time.time() - 1000
        watched = watching(t, [old, fresh], [Priority.ORDER], 100)
        assert sum(n == "fresh" for _, n in watched) >= 3, (reply, watched)
        assert old.is_online == (reply != {"data": {"user": None}}), "only a banned channel is offline for sure"


@case("after an unexpected error the watch loop takes a break")
def pause():
    library()
    t = new_twitch(lambda kind, v: {})
    watching(t, [channel("a")], None, 100)  # no rules: TypeError in every round
    assert 1 <= sum("send minute watched" in m[2] for m in messages) <= 10, len(messages)


@case("a rejected login shows as login_problem in the state until something works again")
def rejected_login():
    run = library()
    import requests
    from TwitchChannelPointsMiner.classes.Twitch import Twitch
    reply = [401, {"error": "Unauthorized", "status": 401, "message": "The \"Authorization\" token is invalid."}]
    requests.post = lambda *_, **__: SimpleNamespace(status_code=reply[0], text="", json=lambda: reply[1])
    Twitch.update_client_version = lambda self: "1"
    t = Twitch("me", "UA")
    t.twitch_login = Login()
    run.state.miner = SimpleNamespace(twitch=t, streamers=[], original_streamers=[], ws_pool=None)
    shown = lambda: json.loads(run.STATE.read_text())["login_problem"]  # noqa: E731
    run.state.write()
    assert shown() is False
    for _ in range(3):
        t.post_gql_request({"operationName": "x"})
    run.state.write()
    assert shown() is True and sum("rejects the login" in m[2] for m in messages) == 1
    run.state = run.State()  # restart: no request yet, so nothing new is known
    run.state.write()
    assert shown() is True
    reply[:] = [200, {"data": {"user": None}}]
    t.post_gql_request({"operationName": "x"})
    run.state.miner = SimpleNamespace(twitch=t, streamers=[], original_streamers=[], ws_pool=None)
    run.state.write()
    assert shown() is False


# --- Online only after a real answer --------------------------------------
@case("without an answer from Twitch a channel does not count as online")
def not_online():
    library()
    reply = [{}]
    t = new_twitch(lambda kind, v: reply[0] if kind == "VideoPlayerStreamInfoOverlayChannel" else {})
    for nothing in ({}, {"error": "Unauthorized"}, {"data": {"user": {"stream": None}}, "errors": [{"message": "service timeout"}]}):
        s = channel("a", online=False)
        s.stream._Stream__last_update, reply[0] = 0, nothing
        t.check_streamer_online(s)
        assert s.is_online is False, nothing
    s, reply[0] = channel("a", online=False), live("a")
    s.stream._Stream__last_update = time.time() - 30  # up to date a moment ago, ask anyway
    t.check_streamer_online(s)
    assert s.is_online is True and s.stream.broadcast_id == "s-a"
    s, reply[0] = channel("b", online=False), OFFLINE
    s.stream._Stream__last_update = time.time() - 30
    t.check_streamer_online(s)
    assert s.is_online is False


# --- Starting without channels --------------------------------------------
@case("if the follow list does not load, there are several attempts and then a restart")
def start_without_answer():
    run = library()
    attempts = []
    time.sleep = lambda s: real_sleep(0.001)

    def answer(kind, v):
        if kind == "ChannelFollows":
            attempts.append(kind)
            return failure if len(attempts) < 100 else {}
        return {}

    for failure in ({}, {"error": "Unauthorized"}, {"data": {"user": None}}):
        attempts.clear()
        m, errors = new_miner(run, new_twitch(answer)), []
        thread = launch(m, errors, followers=True)
        assert wait(lambda: not thread.is_alive(), 3), "runs forever without channels"
        assert len(errors) == 1 and len(attempts) >= 4, (errors, attempts)
    # A list of its own, but no usable answer for any channel
    m, errors = new_miner(run, new_twitch(lambda kind, v: {})), []
    thread = launch(m, errors, streamers=["a", "b"])
    assert wait(lambda: not thread.is_alive(), 3) and errors
    # Once Twitch answers again, it starts as usual
    errors, attempts[:] = [], []

    def recovered(kind, v):
        name = v.get("login") or v.get("channelLogin")
        if kind == "ChannelFollows":
            attempts.append(kind)
            return follows("a", "b") if len(attempts) > 2 else {}
        return {"GetIDFromLogin": {"data": {"user": {"id": name}}}, "ChannelPointsContext": points(5)}.get(kind, OFFLINE)

    m = new_miner(run, new_twitch(recovered))
    launch(m, errors, followers=True)
    assert wait(lambda: m.ws_pool is not None) and [s.username for s in m.streamers] == ["a", "b"] and not errors
    m.running = False


@case("whoever does not follow anybody yet gets no restart loop, and the first channel starts right away")
def nobody_followed():
    run = library()
    import channel_sync
    import miner_config as mc
    listing = []

    def answer(kind, v):
        name = v.get("login") or v.get("channelLogin") or v.get("channel")
        return {"ChannelFollows": follows(*listing), "GetIDFromLogin": {"data": {"user": {"id": name}}}, "ChannelPointsContext": points(50),
                "VideoPlayerStreamInfoOverlayChannel": live(name)}.get(kind, {})

    settings, errors = mc.validate({"username": "me", "defaults": {**mc.DEFAULTS["defaults"], "chat": "NEVER"}})
    assert not errors
    mc.write_json(str(run.SETTINGS), settings)
    channel_sync.AFTER_ERROR = 0.3
    time.sleep = lambda s: real_sleep(min(s, 0.02))
    m, errors = new_miner(run, new_twitch(answer)), []
    run.state.miner, run.state.applier = m, run.Applier(settings)
    channel_sync.start(run)
    launch(m, errors, followers=True)
    assert wait(lambda: m.ws_pool is not None) and not m.streamers
    real_sleep(1)
    assert m.running and not errors and not drops_started
    run.state.write()
    assert run.state.data["status"] in ("running", "starting") and any("No channels yet" in x[2] for x in messages)
    listing.append("new")
    assert wait(lambda: [s.username for s in m.streamers] == ["new"], 5), "the new channel never arrives"
    assert wait(lambda: m.streamers[0].is_online, 3) and m.original_streamers == [50]
    assert wait(lambda: drops_started, 3) and drops_started[0] is m.streamers and len(drops_started) == 1
    m.running = False


# --- Unknown balance ------------------------------------------------------
@case("a balance that did not load at the start does not count as earned later")
def balance():
    run = library()
    from ledger import Ledger
    value = [{}]

    def answer(kind, v):
        name = v.get("login") or v.get("channelLogin")
        return {"GetIDFromLogin": {"data": {"user": {"id": name}}}, "ChannelPointsContext": value[0] if name == "a" else points(100)}.get(kind, OFFLINE)

    time.sleep = lambda s: real_sleep(0.005)
    m, errors = new_miner(run, new_twitch(answer)), []
    launch(m, errors, streamers=["a", "b"])
    assert wait(lambda: m.ws_pool is not None) and not errors
    m.running = False
    a = m.streamers[0]
    run.state.set(status="running", started=1000.0)
    run.state.miner = m
    book, clock = Ledger(run.CONFIG / "points"), [real_time()]
    run.time = SimpleNamespace(time=lambda: clock[0], sleep=time.sleep)

    def look(seconds=5):
        clock[0] += seconds
        run.state.write()
        z = json.loads(run.STATE.read_text())
        book.update(z, "Europe/Berlin")
        return next(s for s in z["streamers"] if s["name"] == "a")

    assert (look()["points"], look()["gained"]) == (0, 0)
    # Points come in: first the balance, a moment later the history
    a.channel_points = 5010
    assert look()["gained"] == 0 and look(0.1)["points"] == 5010
    a.update_history("WATCH", 10)
    for _ in range(4):
        look()
    assert look()["gained"] == 10, look()
    a.channel_points += 50
    a.update_history("CLAIM", 50)
    assert look()["gained"] == 60
    a.channel_points -= 1000  # spent on Twitch
    assert look()["gained"] == -940
    assert book.rows(None)[0]["a"] == {"watch": [10, 1], "claim": [50, 1], "other": [-1000, 0]}, book.rows(None)[0]
    assert next(s for s in run.state.data["streamers"] if s["name"] == "b")["gained"] == 0


# --- Notifications --------------------------------------------------------
@case("a dead notification service holds up nothing and gives away no token")
def notifications():
    run = library()
    import requests
    timeouts = []

    def dead(*a, **kw):
        timeouts.append(kw.get("timeout"))
        if "login" in str(a) + str(kw.get("url")):
            return SimpleNamespace(json=lambda: {"access_token": "SECRET"})
        raise requests.ConnectionError("https://service.example/SECRET cannot be reached")

    requests.post = requests.get = dead
    event = run.Events.BET_WIN
    values = {"telegram": dict(chat_id="1", token="SECRET", disable_notification=True), "discord": dict(webhook_api="https://d/SECRET"),
              "webhook": dict(endpoint="https://w/SECRET", method="POST"), "matrix": dict(username="u", password="SECRET", homeserver="m", room_id="r"),
              "pushover": dict(userkey="SECRET", token="SECRET", priority=0, sound="x"), "gotify": dict(endpoint="https://g/SECRET", priority=1)}
    from TwitchChannelPointsMiner.classes.Settings import Settings
    from TwitchChannelPointsMiner.logger import LoggerSettings, configure_loggers
    services = {n: run.notifier(n, {"enabled": True, "events": ["BET_WIN"], **v}) for n, v in values.items()}
    assert all(services.values())
    for s in services.values():
        s.send("Text", event)
        s.send("Text", run.Events.BET_LOSE)  # not subscribed
    assert len(timeouts) == 7 and set(timeouts) == {20}, timeouts
    warnings = [m for m in messages if m[0] == "WARNING"]
    assert len(warnings) == 6 and all(m[1] == "None" and "ConnectionError" in m[2] and "SECRET" not in m[2] for m in warnings), warnings

    # The whole way: log thread, console, and the warning, which must not cause a message itself
    stdout, sys.stderr, sys.stdout = sys.stdout, io.StringIO(), io.StringIO()
    messages.clear(), timeouts.clear()
    Settings.logger = LoggerSettings(save=False, console_level=logging.INFO, **services)
    _, listener = configure_loggers("me", Settings.logger)
    logging.getLogger("x").info("Bet won", extra={"event": event})
    logging.getLogger("x").debug("huge answer")
    listener.stop()
    text, sys.stdout = sys.stdout.getvalue() + sys.stderr.getvalue(), stdout
    assert "Bet won" in text and "SECRET" not in text and "Traceback" not in text, text
    assert len(timeouts) == 6, timeouts


@case("what nobody writes does not end up in the queue of the log")
def log_queue():
    library()
    from logging.handlers import QueueHandler
    from TwitchChannelPointsMiner.logger import LoggerSettings, configure_loggers
    for console, file, save, expected in ((20, 20, True, 20), (30, 10, True, 10), (30, 10, False, 30)):
        configure_loggers("me", LoggerSettings(save=save, console_level=console, file_level=file))
        handler = [h for h in logging.getLogger().handlers if isinstance(h, QueueHandler)][-1]
        assert handler.level == expected, (console, file, save, handler.level)


# --- Drops filter ---------------------------------------------------------
def drop(minutes, end="2099-01-01T00:00:00Z", progress=0):
    return {"id": f"d{minutes}", "name": f"Drop {minutes}", "startAt": "2020-01-01T00:00:00Z", "endAt": end, "requiredMinutesWatched": minutes,
            "requiredSubs": 0, "self": {"currentMinutesWatched": progress, "isClaimed": False, "hasPreconditionsMet": True}}


def filter_with(campaigns):
    """Drops filter with its own clock: (module, clock, reply, ask)"""
    library()
    import drops_filter as df
    from TwitchChannelPointsMiner.classes.Twitch import Twitch
    clock, reply = [real_time()], [{"data": {"channel": {"viewerDropCampaigns": campaigns}}}]
    df.time = SimpleNamespace(time=lambda: clock[0], sleep=time.sleep)
    net = SimpleNamespace(post_gql_request=lambda data: reply[0])
    request = getattr(Twitch, "_Twitch__get_campaign_ids_from_streamer")

    def ask(s):
        s.stream.campaigns_ids = request(net, s)
        return s.stream.campaigns_ids

    return df, clock, reply, ask


def campaign(name, *drops):
    return {"id": name, "name": name, "game": {"id": "7", "displayName": "Mistwood"}, "timeBasedDrops": list(drops)}


@case("the patience counter runs at the same speed however many channels have the campaign, and survives restarts")
def patience():
    df, clock, _, ask = filter_with([campaign("long", drop(60))])
    watched, others = channel("a"), [channel(f"k{i}") for i in range(9)]
    ask(watched)
    minutes = 0
    while "long" in watched.stream.campaigns_ids and minutes < 400:
        for s in others:  # requests for the other channels are spread over the two minutes
            clock[0] += 12
            ask(s)
        clock[0] += 12
        minutes += 2
        watched.stream.minute_watched += 2
        ask(watched)
        if minutes == 60:  # a restart in the middle
            df.save(now=True)
            df._patience.clear(), df._last_minutes.clear()
            watched.stream.minute_watched = 0
            df._load()
    assert 88 <= minutes <= 92, minutes
    # After the next restart the same campaign does not hold the slot for another 90 minutes
    df.save(now=True)
    df._patience.clear(), df._last_minutes.clear()
    df._load()
    assert ask(channel("new")) == []
    # Two channels watched at the same time do not count twice
    df._patience.clear(), df._last_minutes.clear()
    x, y = channel("x"), channel("y")
    ask(x), ask(y)
    for _ in range(20):
        clock[0] += 120
        for s in (x, y):
            s.stream.minute_watched += 2
            ask(s)
    assert 39 <= df._patience["long"][2] <= 41, df._patience


@case("if Twitch refuses the request for drops, old campaigns do not freeze, and there is a warning")
def frozen():
    soon = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(real_time() + 600))
    df, clock, reply, ask = filter_with([campaign("nearly-over", drop(60, end=soon)), campaign("long", drop(60))])
    df.datetime = type("Clock", (df.datetime,), {"now": classmethod(lambda cls, tz=None: cls.fromtimestamp(clock[0], tz))})
    s = channel("a")
    assert ask(s) == ["nearly-over", "long"] and s.drops_condition() is True
    reply[0] = {"errors": [{"message": "PersistedQueryNotFound"}]}
    clock[0] += 120
    assert ask(s) == ["nearly-over", "long"], "a short hiccup changes nothing"
    clock[0] += 600
    assert ask(s) == ["long"] and [c["id"] for c, _ in df.running(s)] == ["long"]
    clock[0] += 1300
    assert s.drops_condition() is False, "even if nobody asks any more"
    assert ask(s) == [] and df.running(s) == []
    warnings = [m for m in messages if m[0] == "WARNING"]
    assert len(warnings) == 1 and "PersistedQueryNotFound" in warnings[0][2], warnings
    reply[0] = {"data": {"channel": {"viewerDropCampaigns": [campaign("long", drop(60))]}}}
    assert ask(s) == ["long"] and s.drops_condition() is True


@case("a channel whose playback Twitch refuses gives up its slot and gets another chance later")
def refused():
    library()
    import requests
    import slots
    from TwitchChannelPointsMiner.classes.Settings import Priority
    net_down = [False]

    class Answer:
        def __init__(self, code=200, text="", url=""):
            self.status_code, self.text, self.url = code, text, url

    def get(url, **kw):
        if net_down[0]:
            raise requests.ConnectionError("gone")
        if "usher" in url:
            return Answer(403) if "/locked" in url else Answer(200, f"#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=2\nhttps://v/{url.rsplit('/', 1)[1]}\n", url)
        n = int(time.time() / 2)
        return Answer(200, "".join(f"#EXTINF:2,\nhttps://v/s{i}.ts\n" for i in range(n - 5, n)), url)

    requests.get, requests.post = get, lambda *_, **__: Answer(204)
    requests.Session = lambda: SimpleNamespace(get=get, head=lambda *_, **__: Answer(), close=lambda: None)
    token = {"data": {"streamPlaybackAccessToken": {"signature": "s", "value": "v"}}}
    answer = lambda kind, v: {} if net_down[0] else token if kind == "PlaybackAccessToken" else live("x")  # noqa: E731
    channels = [channel("locked"), channel("good"), channel("spare")]
    channels[0].stream.campaigns_ids = ["c"]  # would even have priority for drops
    slots.connect(SimpleNamespace(streamers=channels, priority=[Priority.ORDER]))
    watched = watching(new_twitch(answer), channels, [Priority.ORDER], 50 * MINUTE)

    def between(a, b):
        return {n for t, n in watched if a * MINUTE <= t < b * MINUTE}

    assert between(0, 4) == {"locked", "good"}
    assert between(7, 19) == {"good", "spare"}, "the slot stays blocked"
    assert "locked" in between(20, 23), "no second chance"
    assert between(28, 39) == {"good", "spare"}
    assert sum("locked: Twitch does not hand out" in m[2] for m in messages) in (2, 3)

    # A new stream is back in right away. And the display makes the same choice
    import hls_playback
    s = channels[0]
    hls_playback._trouble["locked"] = {"stream": s.stream.broadcast_id, "since": 0, "last": 0, "until": time.time() + 900}
    assert slots.selection(channels, [Priority.ORDER]).keys() == {1, 2} and s.drops_condition() is False
    s.stream.broadcast_id = "new"
    assert slots.selection(channels, [Priority.ORDER]).keys() == {0, 1}

    # If only our own connection is down, nobody loses their slot
    net_down[0] = True
    hls_playback._trouble.clear()
    watched = watching(new_twitch(answer), channels, [Priority.ORDER], 20 * MINUTE)
    assert between(0, 20) == {"locked", "good"}, between(0, 20)


# --- Signing in to the panel ----------------------------------------------
def load_panel():
    import tempfile
    folder = Path(tempfile.mkdtemp())
    for n in ("config/runtime", "analytics"):
        (folder / n).mkdir(parents=True)
    os.environ.update(CONFIG_DIR=str(folder / "config"), ANALYTICS_DIR=str(folder / "analytics"))
    import app as panel
    return panel, (folder / "config/initial_password.txt").read_text().strip()


HEAD = {"headers": {"X-Miner-UI": "1", "X-Miner-Lang": "en"}, "base_url": "https://localhost"}


@case("attempts to sign in at the same time do not get around the limit, nobody locks out those who are signed in")
def password():
    panel, right = load_panel()
    checked, parallel, current, lock = [], [0], [0], threading.Lock()
    original = panel.check_password_hash

    def slow(hash_, word):
        with lock:
            current[0] += 1
            parallel[0] = max(parallel[0], current[0])
            checked.append(word)
        real_sleep(0.15)
        with lock:
            current[0] -= 1
        return original(hash_, word)

    panel.check_password_hash = slow
    me = panel.app.test_client()
    assert me.post("/api/login", json={"password": right}, **HEAD).status_code == 200
    checked.clear()
    results = []

    def guess(i):
        results.append(panel.app.test_client().post("/api/login", json={"password": f"wrong{i}"}, **HEAD).status_code)

    for n in range(4):
        threads = [threading.Thread(target=guess, args=(n * 10 + i,)) for i in range(10)]
        [t.start() for t in threads], [t.join() for t in threads]
    assert parallel[0] <= 2 and len(checked) <= 5, (parallel, len(checked))
    assert set(results) == {403, 429} and results.count(403) == len(checked) == 5
    # Strangers are locked out now, even with the right password. Whoever is signed in is not
    assert panel.app.test_client().post("/api/login", json={"password": right}, **HEAD).status_code == 429
    new = "a new password"
    assert me.post("/api/password", json={"current": right, "new": new}, **HEAD).status_code == 200
    # A session may not guess forever either, and after the lock it works again
    codes = [me.post("/api/password", json={"current": "wrong", "new": new}, **HEAD).status_code for _ in range(7)]
    assert codes == [403] * 5 + [429] * 2, codes
    later = real_time() + 301
    panel.time = SimpleNamespace(time=lambda: later, sleep=time.sleep)
    assert panel.app.test_client().post("/api/login", json={"password": new}, **HEAD).status_code == 200
    assert panel.fails.keys() <= {"signed in"}


# --- Claiming drops -------------------------------------------------------
@case("a claimed drop shows up in the log only after it worked, and only once")
def claiming():
    run = library()
    import drops_status
    from TwitchChannelPointsMiner.classes.entities import Campaign, Drop
    reply, wishes = [{}], []

    def entry(number, start="2020-01-01T00:00:00.123456789Z", **more):
        return {"id": number, "name": f"Drop {number}", "benefitEdges": [{"benefit": {"name": f"Hat {number}"}}], "requiredMinutesWatched": 30, "startAt": start,
                "endAt": "2099-01-01T00:00:00Z", "self": {"hasPreconditionsMet": True, "currentMinutesWatched": 30, "dropInstanceID": f"i{number}", "isClaimed": False}, **more}

    drops = [entry(1)]
    times = {"2026-12-20T18:03:12Z", "2026-12-20T18:03:12.1Z", "2026-12-20T18:03:12.123Z", "2026-12-20T18:03:12.123456789Z"}
    for module in (Campaign, Drop):
        assert len({module.parse_datetime(t) for t in times}) == 1

    def answer(kind, v):
        if kind == "Inventory":
            return {"data": {"currentUser": {"inventory": {"dropCampaignsInProgress": [{"id": "c", "timeBasedDrops": drops}], "completedRewardCampaigns": None, "gameEventDrops": treasure}}}}
        wishes.append(v)
        return reply[0]

    treasure = [{"id": "old", "name": "Old Hat", "lastAwardedAt": "2026-12-01T00:00:00Z", "game": None}]
    t = new_twitch(answer)
    time.sleep = lambda s: None
    status = drops_status.DropsStatus(run)
    status.load_inventory(t)  # the very first run
    claims = lambda: [m for m in messages if m[1] == "DROP_CLAIM"]  # noqa: E731
    warnings = lambda: [m for m in messages if m[0] == "WARNING"]  # noqa: E731
    for refusal in ({}, {"data": {"claimDropRewards": None}}, {"data": {"claimDropRewards": {"status": "DROP_INSTANCE_INELIGIBLE"}}}):
        reply[0] = refusal
        for _ in range(3):
            t.claim_all_drops_from_inventory()
    assert len(wishes) == 9 and not claims(), claims()
    assert len(warnings()) == 1 and "Hat 1" in warnings()[0][2], warnings()
    # An unreadable entry at the top does not hold up the others
    drops[:] = [entry(9, start=None), entry(1), entry(2)]
    reply[0] = {"data": {"claimDropRewards": {"status": "ELIGIBLE_FOR_ALL"}}}
    for _ in range(2):
        t.claim_all_drops_from_inventory()
    assert len(claims()) == 2 and all(m[2].startswith("Claim ") for m in claims()), claims()
    # Shortly afterwards the inventory lists both as received, plus one the miner did not claim
    treasure += [{"id": n, "name": n, "lastAwardedAt": "2026-12-27T00:00:00Z", "game": None} for n in ("Hat 1", "Hat 2", "By itself")]
    status.load_inventory(t)
    assert [m[2] for m in claims()[2:]] == ["Drop received: By itself"], claims()
    # Already claimed somewhere else: no error, but no log line either
    reply[0], drops[:] = {"data": {"claimDropRewards": {"status": "DROP_INSTANCE_ALREADY_CLAIMED"}}}, [entry(5)]
    t.claim_all_drops_from_inventory()
    assert len(claims()) == 3 and len(warnings()) == 1
    treasure.append({"id": "5", "name": "Hat 5", "lastAwardedAt": "2026-12-27T01:00:00Z", "game": None})
    status.load_inventory(t)
    assert claims()[-1][2] == "Drop received: Hat 5"


# --- Points ledger --------------------------------------------------------
def book_with_clock(name):
    import tempfile
    import ledger
    day, original = ["2026-12-21T12:00:00"], ledger.datetime
    ledger.datetime = type("Clock", (original,), {"now": classmethod(lambda cls, tz=None: cls.fromisoformat(day[0]).replace(tzinfo=tz))})
    folder = Path(tempfile.mkdtemp()) / name
    return ledger, ledger.Ledger(folder), day, folder


def session(start, amount, name="a"):
    return {"started": start, "streamers": [{"name": name, "gained": amount, "history": {"WATCH": {"amount": amount, "counter": amount // 10}}}]}


ZONE = "Europe/Berlin"


@case("if the clock goes back, the ledger counts nothing twice and overwrites no day")
def clock_back():
    ledger, book, day, folder = book_with_clock("points")

    def look(ended, now):  # like book_points in app.py
        book.finish(ended, ZONE, now["started"])
        book.update(now, ZONE)

    a, b = session(1000, 50), session(900, 30)  # b ran later, but with the clock set back
    look([], a)
    for _ in range(5):
        look([a], b)
    assert book.rows(None)[0]["a"]["watch"] == [80, 8], book.rows(None)
    c = session(950, 10)
    for _ in range(3):  # between two looks: b ends with a bit more, c begins
        look([a, session(900, 40)], c)
    assert book.rows(None)[0]["a"]["watch"] == [100, 10], book.rows(None)
    new = ledger.Ledger(folder)
    new.finish([a, session(900, 40)], ZONE)
    assert new.rows(None)[0]["a"]["watch"] == [100, 10]
    # The day jumps across midnight and back: nothing is lost, nothing is overwritten
    day[0] = "2026-12-22T00:05:00"
    look([a, b], session(950, 20))
    day[0] = "2026-12-21T23:55:00"
    look([a, b], session(950, 30))
    assert book.now["day"] == "2026-12-22" and book.rows(1)[0]["a"]["watch"] == [20, 2]
    day[0] = "2026-12-22T00:01:00"
    look([a, b], session(950, 40))
    assert book.rows(None)[0]["a"]["watch"] == [130, 13] and book.rows(1)[0]["a"]["watch"] == [30, 3], book.rows(None)
    # After switching on, the clock was years ahead, then it is set: do not get stuck until that date
    day[0] = "2031-01-01T00:00:00"
    look([a, b], session(950, 50))
    day[0] = "2026-12-22T09:00:00"
    look([a, b], session(950, 60))
    assert book.now["day"] == "2026-12-22" and book.rows(1)[0]["a"]["watch"] == [40, 4], (book.now, book.rows(1))


@case("stopped across midnight: today is empty, the periods are right")
def midnight():
    _, book, day, _ = book_with_clock("points")
    book.update({"started": None, "streamers": []}, ZONE)
    assert book.rows(None) == ({}, None), "never ran"
    book.update(session(1000, 12340), ZONE)  # Monday
    assert book.rows(1)[0]["a"]["watch"][0] == 12340
    stopped = {"started": None, "streamers": [{"name": "a", "gained": 0, "history": {}}]}
    book.update(stopped, ZONE)
    assert book.rows(1)[0]["a"]["watch"][0] == 12340, "on the same day everything stays"
    day[0] = "2026-12-24T08:00:00"  # Thursday
    book.update(stopped, ZONE)
    assert book.rows(1)[0] == {} and book.daily(7)["today"] == "2026-12-24", book.daily(7)
    assert book.rows(7)[0]["a"]["watch"][0] == 12340 and book.daily(7)["days"]["2026-12-21"]["watch"][0] == 12340
    day[0] = "2026-12-28T08:00:00"
    book.update(stopped, ZONE)
    assert book.rows(7)[0] == {} and book.rows(30)[0]["a"]["watch"][0] == 12340
    book.update(session(2000, 10), ZONE)
    assert book.rows(1)[0]["a"]["watch"] == [10, 1]


def bet_session(start, balance, refund=0, count=0, bets=0, watch=100):
    """balance: change since the start. refund and count: as the library leaves them after a refunded bet."""
    history = {"WATCH": {"amount": watch, "counter": watch // 10}}
    if refund:
        history["REFUND"] = {"amount": refund, "counter": count}
    if bets or not count and refund:
        history["PREDICTION"] = {"amount": bets, "counter": 1}
    return {"started": start, "streamers": [{"name": "a", "gained": balance, "history": history}]}


@case("a refunded bet is neither a win nor a loss, also across a restart")
def refund():
    ledger, book, day, _ = book_with_clock("points")
    book.update(bet_session(1000, 100 - 448), ZONE)
    assert book.rows(1)[0]["a"]["other"] == [-448, 0], "an open stake"
    book.update(bet_session(1000, 100, 448, 1), ZONE)  # the points are back, the result follows a moment later
    book.update(bet_session(1000, 100, 448, 0), ZONE)
    row = book.rows(1)[0]["a"]
    assert row["bets"] == [0, 1] and row["other"] == [0, 0] and row["watch"] == [100, 10], row
    # Staked before the restart, refunded after it: the new run starts without the stake
    book.update(bet_session(1000, 100 - 200, 448, 0), ZONE)
    book.update(bet_session(2000, 100 + 200, 200, 1), ZONE)
    row = book.rows(1)[0]["a"]
    assert row["bets"][0] == 0 and row["other"][0] == 0 and row["watch"] == [200, 20], row


@case("refunds that were booked as a win are moved once, wins and losses stay")
def move_refunds():
    import timeline
    import miner_config as mc
    ledger, _, day, folder = book_with_clock("points")
    at = lambda text: datetime.fromisoformat(text + "+01:00").timestamp() * 1000  # noqa: E731
    history = {"series": [
        {"x": at("2026-12-20T12:00"), "y": 1000, "z": "Watch"},
        {"x": at("2026-12-20T23:20"), "y": 552, "z": "Spent"}, {"x": at("2026-12-20T23:40"), "y": 1000, "z": "Refund"},
        {"x": at("2026-12-21T09:00"), "y": 900, "z": "Spent"}, {"x": at("2026-12-21T09:10"), "y": 1000, "z": "Refund"},
        {"x": at("2026-12-21T09:30"), "y": 1777, "z": "Refund"}]}  # its stake is unknown
    found = timeline.refunds(history, ZONE)
    assert found == [("2026-12-20", 448), ("2026-12-21", 100)], found
    # As an older version left it: 700 won on the first day, a refund of 100 in the current run
    mc.write_json(str(folder / "2026-12-20.json"), {"a": {"watch": [50, 5], "bets": [1148, 2], "other": [-448, 0]}, "b": {"bets": [9, 1]}})
    mc.write_json(str(folder / "current.json"), {
        "session": 1000, "day": "2026-12-21", "seen": {"a": {"watch": [100, 10], "bets": [100, 1], "other": [-100, 0]}},
        "data": {"a": {"watch": [100, 10], "bets": [100, 1], "other": [-100, 0]}}})
    book, now = ledger.Ledger(folder), bet_session(1000, 110, 100, 0, watch=110)
    book.rows(None)  # the past day is in memory already
    book.update(now, ZONE)
    assert not book.now["refunds"] and book.rows(1)[0]["a"]["bets"] == [100, 1], "until then it counts as before"
    book.move_refunds([now], [("a", *f) for f in found] + [("nobody", "2026-12-20", 5), ("a", "2026-12-01", 5)])
    for book in (book, ledger.Ledger(folder)):
        for _ in range(2):
            book.update(now, ZONE)
        days = book.daily(7)["days"]
        assert book.now["refunds"] and days["2026-12-20"] == {"watch": [50, 5], "bets": [709, 3], "other": [0, 0]}, days
        assert days["2026-12-21"] == {"watch": [110, 11], "bets": [0, 1], "other": [0, 0]}, days
    assert not (folder / "2026-12-01.json").exists()
    assert ledger.Ledger(folder.parent / "fresh").now["refunds"], "a new ledger has nothing to move"


# --- Smaller things -------------------------------------------------------
@case("the stored Matrix password never goes to another server")
def matrix():
    panel, right = load_panel()
    mc, sent = panel.mc, []
    panel.notify.send_test = lambda name, values, *_: sent.append((name, values)) or None
    web = panel.app.test_client()
    web.post("/api/login", json={"password": right}, **HEAD)
    settings = mc.validate({"username": "me"})[0]
    settings["notifications"]["matrix"].update(enabled=True, username="u", password="SECRET", homeserver="matrix.org", room_id="!r")
    settings["notifications"]["pushover"].update(enabled=True, userkey="SECRET", token="SECRET")
    mc.write_json(str(panel.SETTINGS), settings)
    form = mc.mask(settings)["notifications"]["matrix"]
    test = lambda **more: web.post("/api/notify/matrix/test", json={**form, **more}, **HEAD)  # noqa: E731
    assert test().status_code == 200 and sent.pop()[1]["password"] == "SECRET"
    assert test(homeserver=" Matrix.org ").status_code == 200 and sent.pop()
    for target in ("evil.example", "", None):
        response = test(homeserver=target)
        assert response.status_code == 422 and not sent, (target, sent)
    assert "different server" in test(homeserver="evil.example").get_json()["fields"]["notifications.matrix.password"]
    assert test(homeserver="evil.example", password="__gesetzt__").status_code == 422, "the old placeholder as well"
    without = {k: v for k, v in form.items() if k != "homeserver"}
    settings["notifications"]["matrix"]["homeserver"] = "private.example"
    mc.write_json(str(panel.SETTINGS), settings)
    assert web.post("/api/notify/matrix/test", json=without, **HEAD).status_code == 422 and not sent
    assert test(homeserver="evil.example", password="new one").status_code == 200 and sent.pop()[1]["password"] == "new one"
    # The same when saving: otherwise the miner would sign in over there
    read = web.get("/api/settings", base_url="https://localhost").get_json()
    read["settings"]["notifications"]["matrix"]["homeserver"] = "evil.example"
    response = web.put("/api/settings", json=read, **HEAD)
    assert response.status_code == 422 and "different server" in response.get_json()["fields"]["notifications.matrix.password"]
    # Services with a fixed target are not affected
    assert web.post("/api/notify/pushover/test", json=mc.mask(settings)["notifications"]["pushover"], **HEAD).status_code == 200
    assert sent.pop()[1]["token"] == "SECRET"


@case("a missing settings.json and a full disk hold up neither the heartbeat nor the stop")
def control():
    run = library()
    mc = run.mc
    settings = mc.validate({"username": "me"})[0]
    mc.write_json(str(run.SETTINGS), settings)
    ended, signals = [], []
    run.os = SimpleNamespace(**{n: getattr(os, n) for n in dir(os) if not n.startswith("__")})
    run.os.kill, run.os._exit = lambda *a: signals.append(a), lambda code: ended.append(code) or sys.exit()
    time.sleep = lambda s: real_sleep(min(s, 0.01))
    run.state.applier = run.Applier(settings)
    run.SETTINGS.unlink()
    running = threading.Event()
    running.set()
    thread = threading.Thread(target=run.watch, args=({}, running), daemon=True)
    thread.start()
    run.STATE.unlink(missing_ok=True)
    assert wait(run.STATE.exists, 3), "no heartbeat without settings.json"
    real_sleep(0.3)
    assert sum("Settings" in m[2] for m in messages) == 1, messages
    # Full disk: nothing can be written any more
    original, mc.write_json = mc.write_json, lambda *_, **__: (_ for _ in ()).throw(OSError(28, "No space left on device", f"/tmp/{real_time()}"))
    messages.clear()
    real_sleep(0.5)
    assert thread.is_alive() and len(messages) <= 3, messages
    run.state.set(status="running")  # must not raise anywhere else either
    run.CONTROL.write_text('["nonsense"]')
    real_sleep(0.1)
    assert thread.is_alive()
    run.CONTROL.write_text('{"paused": true}')
    assert wait(lambda: ended, 5) and signals, "stop does not work with a full disk"
    mc.write_json = original


@case("an expired login code leads to a fresh one instead of staying there forever")
def login_code():
    library()
    from datetime import datetime, timedelta, timezone
    from TwitchChannelPointsMiner.classes import TwitchLogin as module
    clock = [datetime.now(timezone.utc)]
    module.datetime = SimpleNamespace(now=lambda tz=None: clock[0])

    def sleep(s):
        clock[0] += timedelta(seconds=s)
        if clock[0] > end:
            raise SystemExit("the dead code stays")

    end, module.sleep = clock[0] + timedelta(hours=2), sleep
    login = module.TwitchLogin("c", "d", "me", "UA")
    module.TwitchLogin.send_oauth_request = lambda self, url, data: SimpleNamespace(status_code=200 if url.endswith("device") else 400, json=lambda: {
        "device_code": "x", "user_code": "ABCDEFGH", "interval": 5, "expires_in": 1800})
    try:
        login.login_flow()
        raise AssertionError("no error")
    except RuntimeError as e:
        assert "expired" in str(e)


# --- Dropped connections --------------------------------------------------
@case("a dropped connection is one quiet line, only a long outage is a warning, missed bonuses are claimed")
def connection():
    run = library()
    from TwitchChannelPointsMiner.classes import WebSocketsPool as module
    from TwitchChannelPointsMiner.classes.TwitchWebSocket import TwitchWebSocket
    Pool = module.WebSocketsPool
    clock, online, loaded, opened = [real_time()], [True], [], []

    def sleep(s):
        if threading.current_thread() is main:
            clock[0] += s
        else:
            real_sleep(0.001)

    main = threading.current_thread()
    module.internet_connection_available = lambda: online[0] or clock[0] > back_at[0]
    module.time = SimpleNamespace(sleep=sleep, time=lambda: clock[0])
    TwitchWebSocket.run_forever = lambda self, **_: opened.append(self) or setattr(self, "is_opened", True)
    TwitchWebSocket.close = TwitchWebSocket.send = lambda self, *_: None
    module.Thread = lambda target, **kw: SimpleNamespace(start=target)  # one after the other
    back_at = [0]

    def answer(kind, v):
        loaded.append(v["channelLogin"])
        return points(700)

    streamers = [channel("a"), channel("b", online=False), channel("c")]
    pool = Pool(new_twitch(answer), streamers, {})
    pool.submit(run.PubsubTopic("community-points-user-v1", user_id="99"))
    for i in range(60):  # a second connection for all the topics
        pool.submit(run.PubsubTopic(f"raid{i}", streamer=streamers[0]))
    assert len(pool.ws) == 2 and not messages

    def drop_out(ws):
        Pool.on_error(ws, "Connection to remote host was lost.")
        Pool.on_close(ws, None, None)

    drop_out(pool.ws[0])
    assert [m[::2] for m in messages] == [("INFO", "Connection to Twitch dropped, reconnected after 60 s")], messages
    assert loaded == ["a", "c"] and streamers[0].channel_points == 700, "points of live channels once"
    assert len(pool.ws[0].topics) == 50
    drop_out(pool.ws[1])
    assert len(messages) == 2 and loaded == ["a", "c"], "nothing can be missed on this connection"

    # Both at once: still one line, once the last one is back
    messages.clear()
    pool.connection_lost(pool.ws[0]), pool.connection_lost(pool.ws[1])
    clock[0] += 40
    pool.connection_back(0)
    assert not messages
    clock[0] += 22
    pool.connection_back(1)
    assert [m[2] for m in messages] == ["Connection to Twitch dropped, reconnected after 62 s"] and loaded == ["a", "c"] * 2

    # Longer than five minutes: one warning, with the reason
    messages.clear()
    online[0], back_at[0] = False, clock[0] + 1500
    drop_out(pool.ws[0])
    kinds = [m[0] for m in messages]
    assert kinds == ["WARNING", "INFO"] and "down for" in messages[0][2] and "remote host was lost" in messages[0][2], messages
    # Shutting down is not an interruption
    messages.clear()
    pool.ws[0].forced_close = True
    Pool.on_close(pool.ws[0], None, None)
    assert not messages
    assert logging.getLogger("websocket").level == logging.CRITICAL, "the library's own goodbye line"


# --- Running it -----------------------------------------------------------
if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--single":
        CASES[sys.argv[2]][1]()
        os._exit(0)
    bad = 0
    for name in sys.argv[1:] or CASES:
        for place in ("config", "logs"):  # every case starts empty
            subprocess.run(["sh", "-c", f"rm -rf ./{place}/*"], cwd="/app", check=True)
        try:
            p = subprocess.run([sys.executable, __file__, "--single", name], cwd="/app", capture_output=True, text=True, timeout=60)
            reason = "" if p.returncode == 0 else (p.stderr.strip().splitlines() or [f"code {p.returncode}"])[-1][:300]
        except subprocess.TimeoutExpired:
            reason = "hangs"
        bad += bool(reason)
        print("FAILED" if reason else "OK", CASES[name][0], f"[{name}] {reason}" if reason else "")
        if reason and os.environ.get("VERBOSE"):
            print(p.stderr[-3000:])
    print("ALL OK" if not bad else f"{bad} FAILURES")
    sys.exit(bool(bad))
