"""Offline-Test: tools/demo.py hält sich in jedem Zustand an den Datenvertrag."""
import json
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request

import run

ZAHL, TEXT = (int, float), str
PLATZ = {"name": TEXT, "title": TEXT, "game": TEXT, "viewers": ZAHL, "since": ZAHL, "minutes": ZAHL, "reason": TEXT, "next_bonus_at": (*ZAHL, None), "drop": (dict, None)}
AKTIV = {"campaign": TEXT, "game": (TEXT, None), "name": TEXT, "required": ZAHL, "minutes": (*ZAHL, None), "channel": TEXT, "ends_at": ZAHL, "image": (TEXT, None)}
ANGEBOT = {"campaign": TEXT, "reward": TEXT, "game": (TEXT, None), "required": ZAHL, "ends_at": ZAHL, "channels": list, "text": TEXT, "image": (TEXT, None), "followed": bool}
ERHALTEN = {"name": TEXT, "campaign": (TEXT, None), "game": (TEXT, None), "at": (*ZAHL, None), "kind": TEXT, "claimed": (bool, None), "url": (TEXT, None), "image": (TEXT, None)}


def form(zeile, muster):
    assert set(zeile) == set(muster), set(zeile) ^ set(muster)
    for feld, arten in muster.items():
        arten = arten if isinstance(arten, tuple) else (arten,)
        assert zeile[feld] is None and None in arten or isinstance(zeile[feld], tuple(a for a in arten if a)), (feld, zeile[feld])


def hole(port, pfad):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{pfad}", timeout=5) as antwort:
        daten = antwort.read()
        return json.loads(daten) if antwort.headers["Content-Type"] == "application/json" else daten


def starten(port, *argumente):
    p = subprocess.Popen([sys.executable, "/app/tools/demo.py", "--port", str(port), "--http", *argumente], stdout=subprocess.DEVNULL)
    ende = time.time() + 30
    while time.time() < ende:
        try:
            if hole(port, "/api/state").get("status") not in (None, "offline") or "offline" in argumente and hole(port, "/api/state").get("streamers"):
                return p
        except (OSError, urllib.error.URLError):
            pass
        time.sleep(0.2)
    raise AssertionError(f"Demo startet nicht: {argumente}")


for port, status in enumerate(("running", "loading", "login", "abgelehnt", "paused", "error", "offline", "leer"), 9601):
    p = starten(port, "--status", status, "--hell")
    z = hole(port, "/api/state")
    assert z["status"] == {"leer": "error", "abgelehnt": "running"}.get(status, status) and z["login_problem"] == (status == "abgelehnt")
    assert set(run.State().data) - {"last_active"} <= set(z), "andere Felder als beim echten Miner"
    for s in z["streamers"]:
        assert set(s) == {"name", "online", "points", "gained", "title", "game", "viewers", "history", "watching", "avatar"}
    for s in z["slots"]:
        form(s, PLATZ)
        assert s["reason"] in ("streak", "drops", "order", "points", "subscribed")
    assert bool(z["login_code"]) == (status == "login") and bool(z["error"]) == (status in ("error", "leer"))
    d = hole(port, "/api/drops")
    for liste, muster in (("active", AKTIV), ("available", ANGEBOT), ("earned", ERHALTEN)):
        assert bool(d[liste]) == (status != "leer")
        for zeile in d[liste]:
            form(zeile, muster)
    assert b"demo-hell.js" in hole(port, "/")
    if status == "running":
        assert len(z["slots"]) == 2 and len(z["streamers"]) == 45 and 10 < sum(s["online"] for s in z["streamers"]) < 20
        name = z["slots"][0]["name"]
        assert {s["name"] for s in z["streamers"] if s["watching"]} == {s["name"] for s in z["slots"]}
        assert hole(port, f"/avatar/{next(s['name'] for s in z['streamers'] if s['avatar'])}").startswith(b"\x89PNG")
        assert hole(port, next(e["image"] for e in d["earned"] if e["image"])).startswith(b"\x89PNG")
        v = hole(port, "/api/history/nebelfux?days=30")
        assert 100 < len(v["points"]) <= 600 and {m["kind"] for m in v["marks"]} <= {"streak", "raid", "win", "lose", "bet"}
        arten = {e["event"] for e in hole(port, "/api/events")}
        assert len(hole(port, "/api/daily?days=30")["days"]) >= 30 and hole(port, "/api/bets")["counts"]["WIN"] > 5
        fehlen = set(run.mc.EVENTS) - arten
        assert not fehlen, fehlen
        punkte, ende = sum(s["points"] for s in z["streamers"]), time.time() + 50
        while sum(s["points"] for s in hole(port, "/api/state")["streamers"]) <= punkte:
            assert time.time() < ende, "nichts bewegt sich"
            time.sleep(1)
    p.send_signal(signal.SIGTERM)
    assert p.wait(5) == 0
    print("OK", status)
print("ALLES OK")
