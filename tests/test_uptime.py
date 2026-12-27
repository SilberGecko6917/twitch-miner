"""Offline test: uptime and points survive restarts, quick and unclean ones as well."""
import json
import os
import signal
import subprocess
import sys
import time

import miner_config as mc
import run
from ledger import Ledger

CLOCK = [time.time()]
run.time = type("Clock", (), {"time": staticmethod(lambda: CLOCK[0]), "sleep": time.sleep})
MINUTE = 60


def ok(text):
    print("OK", text)


def restart():
    run.state = run.State()
    return run.state


def running(minutes, status="running"):
    """The process writes every 5 seconds, once per minute is enough here."""
    run.state.data["status"] = status
    for _ in range(minutes):
        CLOCK[0] += MINUTE
        run.state.write()


# --- Uptime ---------------------------------------------------------------
run.STATE.unlink(missing_ok=True)
s = restart()
s.set(status="starting", started=CLOCK[0], streamers=[])
begin = CLOCK[0]
assert s.data["uptime_since"] == begin
running(30)
CLOCK[0] += 14 * MINUTE
s = restart()
s.set(status="starting", started=CLOCK[0], streamers=[])
assert s.data["uptime_since"] == begin and s.data["started"] > begin
ok("restart after 14 minutes: the uptime goes on, started is new")

running(1, "stopping")
s = restart()
running(10, "paused")
s = restart()  # an update while it is stopped
running(3, "paused")
s.set(status="starting", started=CLOCK[0], streamers=[])
assert s.data["uptime_since"] == begin
ok("stopped for a moment with an update in between: the uptime stays")

running(1, "stopping")
s = restart()
running(20, "paused")
assert s.data["uptime_since"] == begin, "nothing runs while stopped, so nothing changes"
s.set(status="starting", started=CLOCK[0], streamers=[])
assert s.data["uptime_since"] == CLOCK[0]
ok("stopped for 20 minutes: the uptime starts over")

CLOCK[0] += 16 * MINUTE  # the machine was off, nobody stopped anything
s = restart()
s.set(status="starting", started=CLOCK[0], streamers=[])
assert s.data["uptime_since"] == CLOCK[0]
ok("away for 16 minutes: the uptime starts over")

run.STATE.write_text(json.dumps({"status": "running", "started": CLOCK[0] - 9000, "heartbeat": CLOCK[0] - 60, "streamers": []}))
s = restart()
s.set(status="starting", started=CLOCK[0], streamers=[])
assert s.data["uptime_since"] == CLOCK[0] - 9000
ok("a state from an old version is taken over")
for nonsense in ('["list"]', '{"started": 1, "streamers": [{"name": "a"}]}', '{"half'):
    run.STATE.write_text(nonsense)
    s = restart()
    s.set(status="starting", started=CLOCK[0], streamers=[])
    assert s.data["uptime_since"] == CLOCK[0]
ok("an unusable state does not hold up the start")


# --- Points ---------------------------------------------------------------
class Stream:
    title, viewers_count = "Title", 5
    game_name = staticmethod(lambda: "Game")


class Channel:
    guest, stream = False, Stream()

    def __init__(self, name):
        self.username, self.is_online, self.channel_points, self.history = name, False, 100, {}

    def earns(self, points, reason="WATCH"):
        self.channel_points += points
        h = self.history.setdefault(reason, {"counter": 0, "amount": 0})
        h["counter"] += 1
        h["amount"] += points


class Miner:
    def __init__(self):
        self.streamers = [Channel("a"), Channel("b")]
        self.original_streamers, self.ws_pool, self.priority, self.twitch = [100, 100], object(), [], None


def new_run():
    s = restart()
    CLOCK[0] += 1
    s.set(status="starting", started=CLOCK[0], streamers=[])
    s.miner = Miner()
    return s


def panel_reads():
    """Like book_points in app.py."""
    state = mc.read_json(str(run.STATE), {})
    book.finish(mc.read_json(str(run.SESSIONS), []), "Europe/Berlin", state.get("started"))
    book.update(state, "Europe/Berlin")


def total(name, kind="watch"):
    return book.rows(None)[0].get(name, {}).get(kind, [0, 0])


run.STATE.unlink()
run.SESSIONS.unlink(missing_ok=True)
book = Ledger(run.CONFIG / "points")
s = new_run()
s.miner.streamers[0].earns(10)
s.write()
panel_reads()
assert total("a") == [10, 1]
s.miner.streamers[0].earns(10)          # after the last regular write
s.miner.streamers[1].earns(300, "WATCH_STREAK")
s.finish()
s = new_run()                           # the new run starts before the panel looks again
s.write()
panel_reads()
assert total("a") == [20, 2] and total("b", "streak") == [300, 1], book.rows(None)
panel_reads()
panel_reads()
assert total("a") == [20, 2], "booked twice"
ok("the last points before a quick restart are not missing and do not count twice")

for _ in range(3):                      # three restarts while the panel is off
    s.miner.streamers[0].earns(50, "CLAIM")
    s.finish()
    s = new_run()
s.write()
panel_reads()
assert total("a", "claim") == [150, 3], book.rows(None)
ok("several runs in a row without the panel are booked later")

s.miner.streamers[1].earns(10)
s.write()                               # then a crash: no finish()
s = new_run()
s.write()
panel_reads()
assert total("b") == [10, 1]
ok("after a crash the last written state counts")

assert Ledger(run.CONFIG / "points").rows(None) == book.rows(None)
fresh = Ledger(run.CONFIG / "empty")
fresh.finish(mc.read_json(str(run.SESSIONS), []), "Europe/Berlin")
assert fresh.rows(None)[0] == {}, "a new ledger must not book old runs to today"
ok("the ledger survives a restart of the panel")

s.finish()
s = restart()
s.set(status="paused")
z = mc.read_json(str(run.STATE))
assert [c["points"] for c in z["streamers"]] == [100, 100] and z["started"] is None and not z["slots"]
assert all(not c["online"] and c["history"] == {} and c["gained"] == 0 for c in z["streamers"])
ok("stopped: the channels stay visible with their balance")

for i in range(15):
    new_run().miner.streamers[0].earns(1)
    run.state.finish()
assert len(mc.read_json(str(run.SESSIONS))) == run.KEEP_SESSIONS
ok("ten old runs are kept at most")


# --- A real process -------------------------------------------------------
def wait(f, t=20):
    end = time.time() + t
    while time.time() < end:
        if f():
            return True
        time.sleep(0.1)
    return False


def state():
    return mc.read_json(str(run.STATE), {}) or {}


run.STATE.unlink()
mc.write_json(str(run.CONTROL), {"paused": True})
p = subprocess.Popen([sys.executable, "/app/start.py"], cwd="/")
assert wait(lambda: state().get("status") == "paused")
p.send_signal(signal.SIGTERM)
assert p.wait(5) == 0
ok("start.py works from any folder, waits while stopped and ends on SIGTERM right away")

STAND_IN = """
import signal, sys, time
import run
class Channel:
    username, is_online, channel_points, history, channel_id, stream, guest = "a", False, 100, {}, "1", None, False
class Miner:
    def __init__(self):
        self.streamers, self.original_streamers, self.ws_pool, self.priority = [Channel()], [100], None, []
        self.running, self.twitch = True, None
        signal.signal(signal.SIGTERM, self.end)
    def end(self, *_):
        c = self.streamers[0]
        c.channel_points, c.history = 160, {"CLAIM": {"counter": 1, "amount": 60}}
        sys.exit(0)
    def run(self, **_):
        while True:
            time.sleep(0.2)
run.build = lambda settings: (Miner(), {})
run.main()
"""
mc.write_json(str(run.CONTROL), {"paused": False})
settings = mc.validate({"username": "me", "analytics": {"enabled": False}})
assert not settings[1], settings[1]
mc.write_json(str(run.SETTINGS), settings[0])
for how, end in (("docker stop", lambda p: p.send_signal(signal.SIGTERM)),
                 ("restart in the panel", lambda p: mc.write_json(str(run.CONTROL), {"paused": False, "restart": "new"}))):
    p = subprocess.Popen([sys.executable, "-c", STAND_IN], cwd="/app", env={**os.environ, "PYTHONPATH": "/app"})
    assert wait(lambda: state().get("streamers") and state()["streamers"][0]["points"] == 100 and state()["started"])
    time.sleep(0.5)
    end(p)
    assert p.wait(15) == 0
    assert state()["streamers"][0]["points"] == 160 and state()["streamers"][0]["history"]["CLAIM"]["amount"] == 60, state()
    ok(f"{how}: the last state is still written before the end")
print("ALL OK")
