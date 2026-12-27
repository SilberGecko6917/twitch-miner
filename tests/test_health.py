"""Offline test: the health check finds every kind of trouble, reports it once and reports the end of it."""
import json
import threading
import time
from types import SimpleNamespace

import miner_config as mc
import run
import health
import notify
import slots
import watchdog

CLOCK = [1_000_000.0]
CLOCK_STUB = SimpleNamespace(time=lambda: CLOCK[0], sleep=time.sleep)
health.time = slots.time = CLOCK_STUB
MINUTE = 60


def ok(text):
    print("OK", text)


log = []


class Log(run.logging.Handler):
    def emit(self, record):
        if getattr(record, "event", None):
            log.append((str(record.event), record.getMessage()))
        elif record.levelno >= run.logging.ERROR:
            raise AssertionError(record.getMessage())


run.logging.getLogger().addHandler(Log())
run.logging.getLogger().setLevel(run.logging.INFO)


class Thread:
    alive = True

    def is_alive(self):
        return self.alive


class Channel:
    def __init__(self, name):
        self.username, self.is_online, self.online_at, self.guest, self.channel_points = name, True, 0, False, 500
        self.settings = SimpleNamespace(claim_drops=True)
        self.stream = SimpleNamespace(broadcast_id="1", title="T", viewers_count=1, game_name=lambda: "G", minute_watched=0)


def world():
    """A miner in which everything works."""
    CLOCK[0] += 10 * 86400
    log.clear()
    (run.RUNTIME / "health.json").unlink(missing_ok=True)
    run.ready = lambda miner: miner.is_ready
    run.deliveries.clear()
    run.restart.clear()
    health._requests.update(since=None, count=0)
    miner = SimpleNamespace(
        is_ready=True, running=True, streamers=[Channel("a"), Channel("b")], priority=[run.Priority.ORDER],
        twitch=SimpleNamespace(login_problem=False, hls=SimpleNamespace(last_success=0)), minute_watcher_thread=Thread(), sync_campaigns_thread=Thread(),
        ws_pool=SimpleNamespace(outage={"down": {}}, outage_lock=threading.Lock()))
    run.state.miner, run.state.data["status"] = miner, "running"
    settings = mc.validate({"username": "me", "notifications": {"discord": {"enabled": True, "webhook_api": "https://example.com/x"}}})[0]
    run.state.applier = SimpleNamespace(active=settings)
    run.Settings.logger = SimpleNamespace(discord=object())
    slots.connect(miner)
    slots._entries.clear(), slots._watched.clear()
    return miner, checkup()


def checkup():
    h = health.Health(run)
    h.drops = SimpleNamespace(updated=0)
    return h


def go(miner, h, count, playing=True, earning=True, drops=True):
    for _ in range(count):
        CLOCK[0] += MINUTE
        if playing:
            miner.twitch.hls.last_success = CLOCK[0]
            for s in miner.streamers:
                slots._entries[s.username] = {"stream": "1", "base": 0, "last": 0, "since": CLOCK[0], "seen": CLOCK[0], "reason": "order", "bonus": None}
                slots._watched.add(s.username)
        if earning:
            health._earned = CLOCK[0]
        if drops:
            h.drops.updated = CLOCK[0]
        h.round(miner)


def shown():
    return {c["key"]: c["state"] for c in run.state.data["health"]["checks"]}


def expect(key, state):
    """This one check has the state, no other has a problem."""
    now = shown()
    assert now[key] == state, now
    assert not [k for k, s in now.items() if k != key and s in ("warning", "error")], now


def reported(*events):
    assert [e for e, _ in log] == list(events), log


# --- Healthy --------------------------------------------------------------
miner, h = world()
go(miner, h, 180)
assert set(shown().values()) == {"ok"} and list(shown()) == list(health.NAMES), shown()
reported()
ok("three healthy hours: everything is fine and nothing is reported")

for s in miner.streamers:
    s.is_online = False
go(miner, h, 180, playing=False, earning=False)
assert shown()["watching"] == shown()["points"] == "idle"
reported()
for s in miner.streamers:
    s.is_online = True
go(miner, h, 3, playing=False, earning=False)
reported()
ok("nobody is live for hours: no problem, and the first channel afterwards gets its time")

# --- Every kind of trouble ------------------------------------------------
miner, h = world()
go(miner, h, 5)
go(miner, h, 11, playing=False)
expect("watching", "error")
go(miner, h, 8, playing=False)
reported("HEALTH_PROBLEM")
assert not run.restart.is_set()
assert "Watching has a problem. Channels are live" in log[0][1], log
go(miner, h, 1)
expect("watching", "ok")
reported("HEALTH_PROBLEM", "HEALTH_OK")
ok("no stream plays although channels are live: one message, and one when it is over")

miner, h = world()
go(miner, h, 44, earning=False)
expect("points", "ok")
go(miner, h, 5, earning=False)
expect("points", "warning")
reported("HEALTH_PROBLEM")
for s in miner.streamers:
    s.channel_points = 0
go(miner, h, 60, earning=False)
expect("points", "idle")
ok("watching without points is noticed, channels without points do not count")

miner, h = world()
miner.minute_watcher_thread.alive = False
go(miner, h, 2)
expect("watching", "error")
miner, h = world()
miner.sync_campaigns_thread.alive = False
go(miner, h, 2)
expect("drops", "error")
miner, h = world()
go(miner, h, 32, drops=False)
expect("drops", "warning")
for s in miner.streamers:
    s.settings.claim_drops = False
go(miner, h, 1, drops=False)
expect("drops", "idle")
ok("dead threads and old drops are noticed, drops that are switched off are not")

miner, h = world()
miner.twitch.login_problem = True
go(miner, h, 60, playing=False, earning=False, drops=False)
expect("login", "error")
assert shown()["watching"] == shown()["points"] == shown()["drops"] == "idle"
reported("HEALTH_PROBLEM")
miner.twitch.login_problem = False
go(miner, h, 3, earning=False)
reported("HEALTH_PROBLEM", "HEALTH_OK")
ok("a rejected login is one message, not one for everything that depends on it")

miner, h = world()
miner.is_ready, miner.ws_pool, miner.twitch.login_problem, run.state.data["status"] = False, None, None, "login"
go(miner, h, 4)
reported()
go(miner, h, 4)
expect("login", "error")
reported("HEALTH_PROBLEM")
ok("a login code that nobody enters is reported after five minutes")

miner, h = world()
go(miner, h, 1)
miner.ws_pool.outage["down"][0] = CLOCK[0]
go(miner, h, 4)
expect("connection", "ok")
go(miner, h, 3)
expect("connection", "error")
reported("HEALTH_PROBLEM")
miner.ws_pool.outage["down"].clear()
go(miner, h, 1)
reported("HEALTH_PROBLEM", "HEALTH_OK")
ok("a short drop of the connection is normal, a long one is a problem")

# --- Restart if watching has stopped ---------------------------------------
def restarted():
    """The process ends and the next one starts with what is on the disk."""
    assert run.restart.is_set()
    run.restart.clear()
    miner.twitch.hls.last_success, miner.minute_watcher_thread = 0, Thread()
    return checkup()


miner, h = world()
go(miner, h, 5)
go(miner, h, 19, playing=False)
assert not run.restart.is_set()
go(miner, h, 3, playing=False)
h = restarted()
reported("HEALTH_PROBLEM", "HEALTH_PROBLEM")
assert "restarting itself" in log[1][1], log
go(miner, h, 3, playing=False, earning=False)
assert shown()["watching"] == "idle", "a restart alone does not solve anything"
go(miner, h, 1)
expect("watching", "ok")
reported("HEALTH_PROBLEM", "HEALTH_PROBLEM", "HEALTH_OK")
ok("no stream for twenty minutes: the miner restarts itself, and only a stream that plays ends the problem")

miner, h = world()
go(miner, h, 5)
miner.minute_watcher_thread.alive = False
go(miner, h, 1)
assert not run.restart.is_set()
go(miner, h, 1)
h = restarted()
reported("HEALTH_PROBLEM")
go(miner, h, 1)
reported("HEALTH_PROBLEM", "HEALTH_OK")
ok("a dead thread is restarted right away with a single message")

miner, h = world()
times = []
for _ in range(23 * 60):
    go(miner, h, 1, playing=False, earning=False)
    if run.restart.is_set():
        times.append(CLOCK[0])
        h = restarted()
assert len(times) == 3 and all(b - a >= health.RESTART_PAUSE for a, b in zip(times, times[1:])), times
reported(*["HEALTH_PROBLEM"] * 5)
assert "did not help" in log[-1][1] and [text for _, text in log].count(log[-1][1]) == 1, log
expect("watching", "error")
go(miner, h, 1)
reported(*["HEALTH_PROBLEM"] * 5, "HEALTH_OK")
ok("three restarts a day at most, an hour apart, then one message that they did not help")

for trouble in ("login", "connection", "nobody", "loading", "disk"):
    miner, h = world()
    go(miner, h, 1)
    write = mc.write_json
    if trouble == "login":
        miner.twitch.login_problem = True
    elif trouble == "connection":
        miner.ws_pool.outage["down"][0] = CLOCK[0]
    elif trouble == "nobody":
        for s in miner.streamers:
            s.is_online = False
    elif trouble == "loading":
        miner.is_ready = False
    else:
        def refuse(*_, **__):
            raise OSError(28, "No space left on device")
        mc.write_json = refuse
    go(miner, h, 180, playing=False, earning=False)
    mc.write_json = write
    assert not run.restart.is_set() and not h.restarts, trouble
ok("no restart if the reason is somewhere else or the restart could not be remembered")

# --- Requests to Twitch: through the real hook ----------------------------
answers = []


def post(self, json_data):
    answer = answers[-1]
    if isinstance(answer, Exception):
        raise answer
    return answer


health._post = post
ask = lambda: run.Twitch.post_gql_request(None, {})  # noqa: E731
miner, h = world()
for bad in ({}, {"errors": [1], "data": None}):
    answers.append(bad)
    ask()
answers.append(ValueError("no JSON"))
try:
    ask()
    raise AssertionError("the error is gone")
except ValueError:
    pass
go(miner, h, 4)
expect("twitch", "ok")
go(miner, h, 3)
expect("twitch", "error")
for good in ([{}], {"data": {"x": 1}}, {"error": "Unauthorized"}):
    health._requests.update(since=1, count=9)
    answers.append(good)
    assert ask() == good
    assert health._requests == {"since": None, "count": 0}, good
go(miner, h, 1)
expect("twitch", "ok")
reported("HEALTH_PROBLEM", "HEALTH_OK")
ok("failed requests are counted, every usable answer ends that")

# --- Alerts, disk, tasks --------------------------------------------------
miner, h = world()


class Service:
    events = ["BET_WIN"]
    fails = True


def send(self, message, event):
    if str(event) in self.events and self.fails:
        raise OSError("gone")


guarded = run.shielded("discord", send)
service = Service()
guarded(service, "x", run.Events.BET_LOSE)
assert run.deliveries == {}
guarded(service, "x", run.Events.BET_WIN)
go(miner, h, 1)
expect("alerts", "warning")
guarded(service, "x", run.Events.BET_LOSE)
assert run.deliveries == {"discord": False}, "an event nobody wants says nothing about the service"
service.fails = False
guarded(service, "x", run.Events.BET_WIN)
go(miner, h, 1)
expect("alerts", "ok")
run.Settings.logger.discord = None
go(miner, h, 1)
expect("alerts", "warning")
ok("a service that cannot be reached shows up until a message gets through")

miner, h = world()
usage = health.shutil.disk_usage
for free, state in ((400, "warning"), (40, "error"), (4000, "ok")):
    health.shutil.disk_usage = lambda _, free=free: SimpleNamespace(free=free * 2**20)
    go(miner, h, 1)
    expect("storage", state)
write = mc.write_json


def full(*_, **__):
    raise OSError(28, "No space left on device")


mc.write_json = full
go(miner, h, 2)
expect("storage", "error")
mc.write_json = write
go(miner, h, 2)
expect("storage", "ok")
health.shutil.disk_usage = usage
ok("little space and a disk that accepts nothing are noticed")

miner, h = world()
stop = threading.Event()
task = threading.Thread(target=stop.wait, name="Images")
task.start()
go(miner, h, 1)
expect("tasks", "ok")
stop.set()
task.join()
go(miner, h, 1)
expect("tasks", "error")
ok("a background task that ends is noticed")

miner, h = world()
del miner.ws_pool
run.logging.getLogger().handlers[-1].emit = lambda record: log.append(("LOG", record.getMessage())) if record.levelno >= run.logging.ERROR else None
go(miner, h, 5)
assert shown()["connection"] == "idle" and shown()["watching"] == "ok" and [e for e, _ in log] == ["LOG"], log
ok("a check that fails itself is logged once and does not stop the others")
run.logging.getLogger().handlers[-1].emit = lambda record: log.append((str(record.event), record.getMessage())) if getattr(record, "event", None) else None

# --- Crashes and restarts -------------------------------------------------
miner, h = world()
for _ in range(20):  # crashes on every start
    h.crashed()
    CLOCK[0] += 30
    h = checkup()
reported("HEALTH_PROBLEM")
go(miner, h, 9)
expect("miner", "warning")
go(miner, h, 3)
expect("miner", "ok")
reported("HEALTH_PROBLEM", "HEALTH_OK")
ok("twenty crashes in a row are one message, ten minutes later it counts as healthy again")

miner, h = world()
for _ in range(10):  # breaks and recovers all the time
    miner.minute_watcher_thread.alive = False
    go(miner, h, 2)
    miner.minute_watcher_thread.alive = True
    go(miner, h, 1)
reported("HEALTH_PROBLEM", "HEALTH_OK")
ok("something that comes and goes does not send a message every time")
for nonsense in ('["list"]', '{"restarts": 5}', '{"restarts": [null, "x"]}', '{"open": {"miner": 5, "x": {}}, "reported": null}', '{"half'):
    (run.RUNTIME / "health.json").write_text(nonsense)
    assert health.Health(run).open == {} and checkup().restarts == []
ok("an unusable file does not hold up the start")

# --- Settings of older versions -------------------------------------------
old = json.loads(json.dumps(mc.DEFAULTS))
old["username"] = "me"
for event in mc.HEALTH:
    del old["logger"]["colors"][event]
for n in old["notifications"].values():
    n["events"] = ["BET_WIN"]
old["notifications"]["gotify"]["events"] = []
new, errors = mc.validate(old)
assert not errors and new["notifications"]["discord"]["events"] == ["BET_WIN", *mc.HEALTH] and new["notifications"]["gotify"]["events"] == []
new["notifications"]["discord"]["events"] = ["BET_WIN"]
assert mc.validate(new)[0]["notifications"]["discord"]["events"] == ["BET_WIN"]
for odd in (None, [], {"logger": 5, "notifications": 5}, {"logger": {"colors": {}}, "notifications": {"discord": 5, "matrix": {"events": 5}}}):
    mc.validate(odd)
ok("older settings get the new alerts once, switching them off afterwards lasts")

# --- The panel looks after the miner --------------------------------------
sent, calls = [], []
real_send = notify.send_alert
notify.send_alert = lambda text, event, settings: sent.append((event, text)) or []
start = CLOCK[0]
dog = watchdog.Watchdog(start)
dog.check({}, new, start + 9999)
beat = {"heartbeat": start - 86400, "status": "running"}
dog.check(beat, new, start + 200)
assert not sent, "after a reboot the miner needs a moment"
for i in range(6, 60):
    dog.check(beat, new, start + i * MINUTE)
assert len(sent) == 1 and sent[0][0] == "HEALTH_PROBLEM", sent
dog.check({"heartbeat": start + 7200, "status": "loading"}, new, start + 7205)
assert [e for e, _ in sent] == ["HEALTH_PROBLEM", "HEALTH_OK"], sent
watchdog.Watchdog(start).check({"heartbeat": start, "status": "paused"}, new, start + 9999)
assert len(sent) == 2
ok("a miner that is gone is reported by the panel, once, a stopped one is not")

notify.send_alert = real_send
notify.SENDERS = {n: lambda v, text, title, *extra, n=n: calls.append((n, *extra)) or SimpleNamespace(ok=n != "gotify") for n in notify.SENDERS}
for n in ("discord", "gotify", "telegram"):
    new["notifications"][n].update(enabled=True, events=["HEALTH_PROBLEM"])
new["notifications"]["telegram"]["events"] = ["BET_WIN"]
assert notify.send_alert("x", "HEALTH_PROBLEM", new) == ["gotify"] and calls == [("discord", "HEALTH_PROBLEM", new["appearance"]["language"]), ("gotify",)], calls
ok("only services that are on and want this event get it")
print("ALL OK")
