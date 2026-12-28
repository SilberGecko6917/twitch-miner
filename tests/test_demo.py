"""Offline test: tools/demo.py keeps the contract with the panel in every state."""
import json
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request

import run

NUMBER, TEXT = (int, float), str
SLOT = {"name": TEXT, "title": TEXT, "game": TEXT, "viewers": NUMBER, "since": NUMBER, "minutes": NUMBER, "reason": TEXT, "guest": bool, "avatar": (TEXT, None),
        "next_bonus_at": (*NUMBER, None), "drop": (dict, None)}
CHANNEL = {"name": TEXT, "online": bool, "points": NUMBER, "gained": NUMBER, "title": (TEXT, None), "game": (TEXT, None), "viewers": (*NUMBER, None), "history": dict,
           "watching": bool, "avatar": (TEXT, None), "streak": (dict, None)}
STREAK = {"count": int, "state": TEXT, "bonus": (int, None), "missed": (int, None), "expires_at": (*NUMBER, None)}
ACTIVE = {"campaign": TEXT, "game": (TEXT, None), "name": TEXT, "required": NUMBER, "minutes": (*NUMBER, None), "channel": TEXT, "ends_at": NUMBER, "image": (TEXT, None), "check": dict}
AVAILABLE = {"id": TEXT, "kind": TEXT, "campaign": TEXT, "reward": TEXT, "game": (TEXT, None), "categories": list, "required": NUMBER, "ends_at": NUMBER, "channels": list,
             "text": TEXT, "image": (TEXT, None), "followed": bool, "hunt": dict, "check": dict}
DROP_CHECK = {"state": TEXT, "reasons": list, "counts": (TEXT, None), "minutes": (int, None), "required": NUMBER, "day": (int, None), "days": (int, None),
              "again": (int, None), "fits": (TEXT, None), "start_by": (int, None)}
CHECK = {"key": TEXT, "state": TEXT, "since": (*NUMBER, None), "text": TEXT}
HUNT = {"state": TEXT, "channel": (TEXT, None), "minutes": (int, None), "until": (*NUMBER, None)}
EARNED = {"key": TEXT, "watched": list, "redeemed": bool, "name": TEXT, "campaign": (TEXT, None), "game": (TEXT, None), "at": (*NUMBER, None), "kind": TEXT, "claimed": (bool, None), "ends_at": (*NUMBER, None), "url": (TEXT, None), "image": (TEXT, None)}


def shape(row, pattern):
    assert set(row) == set(pattern), set(row) ^ set(pattern)
    for field, kinds in pattern.items():
        kinds = kinds if isinstance(kinds, tuple) else (kinds,)
        assert row[field] is None and None in kinds or isinstance(row[field], tuple(k for k in kinds if k)), (field, row[field])


def get(port, path):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as response:
        data = response.read()
        return json.loads(data) if response.headers["Content-Type"] == "application/json" else data


def start(port, *arguments):
    p = subprocess.Popen([sys.executable, "/app/tools/demo.py", "--port", str(port), "--http", *arguments], stdout=subprocess.DEVNULL)
    end = time.time() + 30
    while time.time() < end:
        try:
            if get(port, "/api/state").get("status") not in (None, "offline") or "offline" in arguments and get(port, "/api/state").get("streamers"):
                return p
        except (OSError, urllib.error.URLError):
            pass
        time.sleep(0.2)
    raise AssertionError(f"the demo does not start: {arguments}")


def put_hunt(port, **wish):
    current = get(port, "/api/settings")
    current["settings"]["hunt"].update(wish)
    request = urllib.request.Request(f"http://127.0.0.1:{port}/api/settings", json.dumps(current).encode(), {"Content-Type": "application/json", "X-Miner-UI": "1"}, method="PUT")
    urllib.request.urlopen(request, timeout=5).read()


def wait(f, seconds, what):
    end = time.time() + seconds
    while not f():
        assert time.time() < end, what
        time.sleep(0.5)


for port, status in enumerate(("running", "loading", "login", "rejected", "paused", "error", "offline", "empty"), 9601):
    p = start(port, "--status", status, "--light", "--lang", "de")
    z = get(port, "/api/state")
    assert z["status"] == {"empty": "error", "rejected": "running"}.get(status, status) and z["login_problem"] == (status == "rejected")
    assert set(run.State().data) - {"last_active", "guests", "wanted_guests"} <= set(z), "other fields than the real miner"
    for s in z["streamers"]:
        shape(s, CHANNEL)
        if s["streak"]:
            shape(s["streak"], STREAK)
    for s in z["slots"]:
        shape(s, SLOT)
        assert s["reason"] in ("streak", "drops", "order", "points", "subscribed")
    assert bool(z["health"]) == (status in ("running", "rejected", "offline"))
    for row in z["health"]["checks"] if z["health"] else []:
        shape(row, CHECK)
        assert row["key"] in run.health.NAMES and row["state"] in ("ok", "warning", "error", "idle")
    assert bool(z["login_code"]) == (status == "login") and bool(z["error"]) == (status in ("error", "empty"))
    assert get(port, "/api/me")["language"] == ("auto" if status == "empty" else "de")
    d = get(port, "/api/drops")
    for part, pattern in (("active", ACTIVE), ("available", AVAILABLE), ("earned", EARNED)):
        assert bool(d[part]) == (status != "empty")
        for row in d[part]:
            shape(row, pattern)
    for row in d["available"]:
        shape(row["hunt"], HUNT)
    assert b"demo-light.js" in get(port, "/")
    if status == "running":
        assert len(z["slots"]) == 2 and z["slots"][0]["guest"] and len(z["streamers"]) == 45 and 10 < sum(s["online"] for s in z["streamers"]) < 20
        assert {s["name"] for s in z["streamers"] if s["watching"]} == {s["name"] for s in z["slots"] if not s["guest"]}
        assert {a["hunt"]["state"] for a in d["available"]} == {"watching", "waiting", "searching", "paused", "skipped", "impossible", "paid"}
        for row in [*d["active"], *d["available"]]:
            shape(row["check"], DROP_CHECK)
        assert {r["key"] for a in d["available"] for r in a["check"]["reasons"]} == {"choose", "account", "nothing", "subscription"} and d["twitch"]["at"]
        assert {g["state"] for g in d["games"]} == {"open", "nothing", "not_found"} and {e["kind"] for e in d["earned"]} == {"drop", "reward"}
        assert d["suggestions"]["state"] == "ok" and d["suggestions"]["games"] and any(e["watched"] for e in d["earned"])
        streaks = [s["streak"] for s in z["streamers"]]
        assert None in streaks and any(s and s["count"] == 0 for s in streaks) and sum(1 for s in streaks if s and s["missed"]) == 2
        picture = next(s for s in z["streamers"] if s["avatar"])
        assert get(port, f"/avatar/{picture['name']}?v={picture['avatar']}").startswith(b"\x89PNG")
        assert get(port, next(e["image"] for e in d["earned"] if e["image"])).startswith(b"\x89PNG")
        v = get(port, "/api/history/misty_fox?days=30")
        assert 100 < len(v["points"]) <= 600 and {"streak", "raid", "bet", "bonus", "watch"} <= {m["kind"] for m in v["marks"]}
        kinds = {e["event"] for e in get(port, "/api/events")}
        assert len(get(port, "/api/daily?days=30")["days"]) >= 30 and get(port, "/api/bets")["counts"]["WIN"] > 5
        assert not set(run.mc.EVENTS) - kinds, set(run.mc.EVENTS) - kinds
        total = lambda: sum(s["points"] for s in get(port, "/api/state")["streamers"])  # noqa: E731
        points = total()
        wait(lambda: total() > points, 50, "nothing moves")
        put_hunt(port, enabled=False)
        assert {a["hunt"]["state"] for a in get(port, "/api/drops")["available"]} == {"off", "skipped"}
        wait(lambda: not any(s["guest"] for s in get(port, "/api/state")["slots"]), 10, "the guest stays")
        put_hunt(port, enabled=True, skip=["r-pretzel"])
        assert {a["id"]: a["hunt"]["state"] for a in get(port, "/api/drops")["available"]}["r-pretzel"] == "skipped"
    p.send_signal(signal.SIGTERM)
    assert p.wait(5) == 0
    print("OK", status)
print("ALL OK")
