"""Offline-Test: Laufzeit und Punkte überstehen Neustarts, auch schnelle und unsaubere."""
import json
import os
import signal
import subprocess
import sys
import time

import miner_config as mc
import run
from ledger import Ledger

ZEIT = [time.time()]
run.time = type("Uhr", (), {"time": staticmethod(lambda: ZEIT[0]), "sleep": time.sleep})
MINUTE = 60


def ok(text):
    print("OK", text)


def neustart():
    run.state = run.State()
    return run.state


def laeuft(minuten, status="running"):
    """Der Prozess schreibt alle 5 Sekunden, hier reicht einmal pro Minute."""
    run.state.data["status"] = status
    for _ in range(minuten):
        ZEIT[0] += MINUTE
        run.state.write()


# --- Laufzeit -------------------------------------------------------------
run.STATE.unlink(missing_ok=True)
s = neustart()
s.set(status="starting", started=ZEIT[0], streamers=[])
anfang = ZEIT[0]
assert s.data["uptime_since"] == anfang
laeuft(30)
ZEIT[0] += 14 * MINUTE
s = neustart()
s.set(status="starting", started=ZEIT[0], streamers=[])
assert s.data["uptime_since"] == anfang and s.data["started"] > anfang
ok("Neustart nach 14 Minuten: Laufzeit läuft weiter, started ist neu")

laeuft(1, "stopping")
s = neustart()
laeuft(10, "paused")
s = neustart()  # Update, während er gestoppt ist
laeuft(3, "paused")
s.set(status="starting", started=ZEIT[0], streamers=[])
assert s.data["uptime_since"] == anfang
ok("kurz gestoppt, dazwischen ein Update: Laufzeit bleibt")

laeuft(1, "stopping")
s = neustart()
laeuft(20, "paused")
assert s.data["uptime_since"] == anfang, "gestoppt läuft nichts, also ändert sich auch nichts"
s.set(status="starting", started=ZEIT[0], streamers=[])
assert s.data["uptime_since"] == ZEIT[0]
ok("20 Minuten gestoppt: Laufzeit beginnt neu")

ZEIT[0] += 16 * MINUTE  # Rechner war aus, ohne dass jemand gestoppt hat
s = neustart()
s.set(status="starting", started=ZEIT[0], streamers=[])
assert s.data["uptime_since"] == ZEIT[0]
ok("16 Minuten weg: Laufzeit beginnt neu")

run.STATE.write_text(json.dumps({"status": "running", "started": ZEIT[0] - 9000, "heartbeat": ZEIT[0] - 60, "streamers": []}))
s = neustart()
s.set(status="starting", started=ZEIT[0], streamers=[])
assert s.data["uptime_since"] == ZEIT[0] - 9000
ok("Stand der alten Version wird übernommen")
for unsinn in ('["liste"]', '{"started": 1, "streamers": [{"name": "a"}]}', '{"halb'):
    run.STATE.write_text(unsinn)
    s = neustart()
    s.set(status="starting", started=ZEIT[0], streamers=[])
    assert s.data["uptime_since"] == ZEIT[0]
ok("unbrauchbarer Stand hält den Start nicht auf")


# --- Punkte ---------------------------------------------------------------
class Kanal:
    def __init__(self, name):
        self.username, self.is_online, self.channel_points, self.history = name, False, 100, {}
        self.stream = None

    def verdient(self, punkte, grund="WATCH"):
        self.channel_points += punkte
        h = self.history.setdefault(grund, {"counter": 0, "amount": 0})
        h["counter"] += 1
        h["amount"] += punkte


class Stream:
    title, viewers_count = "Titel", 5
    game_name = staticmethod(lambda: "Spiel")


class Miner:
    def __init__(self):
        self.streamers = [Kanal("a"), Kanal("b")]
        for s in self.streamers:
            s.stream = Stream()
        self.original_streamers, self.ws_pool, self.priority, self.twitch = [100, 100], object(), [], None


def lauf():
    s = neustart()
    ZEIT[0] += 1
    s.set(status="starting", started=ZEIT[0], streamers=[])
    s.miner = Miner()
    return s


def panel_liest():
    """Wie book_points in app.py."""
    stand = mc.read_json(str(run.STATE), {})
    buch.finish(mc.read_json(str(run.SESSIONS), []), "Europe/Berlin")
    buch.update(stand, "Europe/Berlin")


def summe(name, art="watch"):
    return buch.rows(None)[0].get(name, {}).get(art, [0, 0])


run.STATE.unlink()
run.SESSIONS.unlink(missing_ok=True)
buch = Ledger(run.CONFIG / "points")
s = lauf()
s.miner.streamers[0].verdient(10)
s.write()
panel_liest()
assert summe("a") == [10, 1]
s.miner.streamers[0].verdient(10)       # nach dem letzten regelmäßigen Schreiben
s.miner.streamers[1].verdient(300, "WATCH_STREAK")
s.finish()
s = lauf()                              # neuer Lauf, bevor das Panel wieder nachsieht
s.write()
panel_liest()
assert summe("a") == [20, 2] and summe("b", "streak") == [300, 1], buch.rows(None)
panel_liest()
panel_liest()
assert summe("a") == [20, 2], "doppelt verbucht"
ok("letzte Punkte vor einem schnellen Neustart fehlen nicht und zählen nicht doppelt")

for _ in range(3):                      # drei Neustarts, ohne dass das Panel läuft
    s.miner.streamers[0].verdient(50, "CLAIM")
    s.finish()
    s = lauf()
s.write()
panel_liest()
assert summe("a", "claim") == [150, 3], buch.rows(None)
ok("mehrere Läufe hintereinander ohne Panel werden nachgetragen")

s.miner.streamers[1].verdient(10)
s.write()                               # danach Absturz: kein finish()
s = lauf()
s.write()
panel_liest()
assert summe("b") == [10, 1]
ok("nach einem Absturz zählt der letzte geschriebene Stand")

buch2 = Ledger(run.CONFIG / "points")
assert buch2.rows(None) == buch.rows(None)
frisch = run.CONFIG / "leer"
buch3 = Ledger(frisch)
buch3.finish(mc.read_json(str(run.SESSIONS), []), "Europe/Berlin")
assert buch3.rows(None)[0] == {}, "ein neues Tagebuch darf alte Läufe nicht auf heute buchen"
ok("Tagebuch übersteht den Neustart des Panels")

s.finish()
s = neustart()
s.set(status="paused")
z = mc.read_json(str(run.STATE))
assert [k["points"] for k in z["streamers"]] == [100, 100] and z["started"] is None and not z["slots"]
assert all(not k["online"] and k["history"] == {} and k["gained"] == 0 for k in z["streamers"])
ok("gestoppt: die Kanäle bleiben mit ihrem Punktestand sichtbar")

for i in range(15):
    lauf().miner.streamers[0].verdient(1)
    run.state.finish()
assert len(mc.read_json(str(run.SESSIONS))) == run.KEEP_SESSIONS
ok("höchstens zehn alte Läufe werden aufgehoben")


# --- Echter Prozess -------------------------------------------------------
def warte(f, t=20):
    ende = time.time() + t
    while time.time() < ende:
        if f():
            return True
        time.sleep(0.1)
    return False


def zustand():
    return mc.read_json(str(run.STATE), {}) or {}


run.STATE.unlink()
mc.write_json(str(run.CONTROL), {"paused": True})
p = subprocess.Popen([sys.executable, "/app/start.py"], cwd="/")
assert warte(lambda: zustand().get("status") == "paused")
p.send_signal(signal.SIGTERM)
assert p.wait(5) == 0
ok("start.py läuft aus jedem Ordner, wartet gestoppt und endet auf SIGTERM sofort")

ERSATZ = """
import signal, sys, time
import run
class Kanal:
    username, is_online, channel_points, history, channel_id, stream = "a", False, 100, {}, "1", None
class Miner:
    def __init__(self):
        self.streamers, self.original_streamers, self.ws_pool, self.priority = [Kanal()], [100], None, []
        self.running, self.twitch = True, None
        signal.signal(signal.SIGTERM, self.end)
    def end(self, *_):
        k = self.streamers[0]
        k.channel_points, k.history = 160, {"CLAIM": {"counter": 1, "amount": 60}}
        sys.exit(0)
    def run(self, **_):
        while True:
            time.sleep(0.2)
run.build = lambda settings: (Miner(), {})
run.main()
"""
mc.write_json(str(run.CONTROL), {"paused": False})
einst = mc.validate({"username": "ich", "analytics": {"enabled": False}})
assert not einst[1], einst[1]
mc.write_json(str(run.SETTINGS), einst[0])
umgebung = {**os.environ, "PYTHONPATH": "/app"}
for art, beenden in (("docker stop", lambda p: p.send_signal(signal.SIGTERM)),
                     ("Neustart im Panel", lambda p: mc.write_json(str(run.CONTROL), {"paused": False, "restart": "neu"}))):
    p = subprocess.Popen([sys.executable, "-c", ERSATZ], cwd="/app", env=umgebung)
    assert warte(lambda: zustand().get("streamers") and zustand()["streamers"][0]["points"] == 100 and zustand()["started"])
    time.sleep(0.5)
    beenden(p)
    assert p.wait(15) == 0
    assert zustand()["streamers"][0]["points"] == 160 and zustand()["streamers"][0]["history"]["CLAIM"]["amount"] == 60, zustand()
    ok(f"{art}: der letzte Stand wird vor dem Ende noch geschrieben")
print("ALLES OK")
