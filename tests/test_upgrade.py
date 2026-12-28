"""Offline test: an installation from before December 2026, with its German names on disk, simply goes on."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import miner_config as mc

CONFIG = Path("/app/config")
now = time.time()


def ok(text):
    print("OK", text)


def write(path, data):
    path = CONFIG / path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data) if isinstance(data, bytes) else path.write_text(json.dumps(data))


PNG = b"\x89PNG\r\n\x1a\nold picture"
KEY = "ab" * 16
settings = mc.validate({"username": "me", "streamers": [{"username": "misty_fox"}]})[0]
del settings["hunt"], settings["appearance"]["language"]
state = {"status": "running", "started": now - 5000, "uptime_since": now - 90000, "last_active": now - 60, "heartbeat": now - 60,
         "slots": [{"name": "misty_fox", "since": now - 900, "minutes": 15}],
         "streamers": [{"name": "misty_fox", "online": True, "points": 700, "gained": 60, "title": "T", "game": "G", "viewers": 3,
                        "history": {"WATCH": {"counter": 1, "amount": 10}, "CLAIM": {"counter": 1, "amount": 50}}, "watching": True}]}
FILES = {
    "settings.json": settings,
    "runtime/state.json": state,
    "runtime/sessions.json": [{"started": now - 9000, "streamers": []}],
    "runtime/streaks.json": {"misty_fox": "s1"},
    "runtime/drops_geduld.json": {"c1": [0, 2, 130.5, now - 100]},
    "runtime/plaetze.json": {"misty_fox": {"stream": "s1", "basis": 5, "letzte": 10, "seit": now - 900, "zuletzt": now - 70, "grund": "order", "bonus": now - 300}},
    "runtime/drops.json": {"updated": now - 100, "active": [], "available": [], "earned": [{"name": "Code", "kind": "belohnung", "image": f"/dropimg/{KEY}"}],
                           "bestand": [{"key": "belohnung:r1:b1", "name": "Code", "campaign": "C", "game": None, "at": 5, "kind": "belohnung", "claimed": None, "url": None, "bild": None, "aktion": "r1", "sort": 5}], "angebot": []},
    "bilder/avatare/misty_fox": PNG, f"bilder/drops/{KEY}": PNG,
    "bilder/stand.json": {"misty_fox": {"url": "https://static-cdn.jtvnw.net/a.png", "naechste": now + 5000}},
    "points/current.json": {"session": now - 5000, "seen": {"misty_fox": {"watch": [10, 1], "claim": [50, 1]}}, "day": "2026-12-20", "data": {"misty_fox": {"watch": [10, 1], "claim": [50, 1]}}},
    "points/2026-12-19.json": {"misty_fox": {"streak": [450, 1]}},
    "points/bets.json": {"last": 1, "since": 5, "counts": {"WIN": 1}, "rows": [{"t": 5, "streamer": "misty_fox", "title": "?", "pick": "Yes", "result": "WIN", "gain": "+5"}]},
    "settings.json.defekt-20261220-101010": {"old": 1},
}
for path, data in FILES.items():
    write(path, data)
(CONFIG / "runtime/events.jsonl").write_text(json.dumps({"id": 1, "t": now, "level": "INFO", "event": None, "msg": "Neuer Kanal: misty_fox (640 Punkte)"}, ensure_ascii=False) + "\n")

# --- The miner starts -----------------------------------------------------
script = """
import json, run, slots, drops_filter, streak_store, images, drops_status
status = drops_status.DropsStatus(run)
print(json.dumps({"uptime": run.state.data["uptime_since"], "points": run.state.data["streamers"][0]["points"], "slot": slots._entries, "patience": drops_filter._patience,
    "streaks": streak_store._done, "index": images.Images(run).index, "completed": list(status.completed()), "known": status.known, "image": images.drop_image("x")}))
"""
out = subprocess.run([sys.executable, "-c", script], cwd="/app", capture_output=True, text=True)
assert out.returncode == 0, out.stderr[-2000:]
seen = json.loads(out.stdout)
assert seen["uptime"] == now - 90000 and seen["points"] == 700 and seen["streaks"] == {"misty_fox": "s1"}
assert seen["patience"] == {"c1": [0, 2, 130.5, now - 100]}
assert seen["slot"]["misty_fox"] == {"stream": "s1", "base": 5, "last": 10, "since": now - 900, "seen": now - 70, "reason": "order", "bonus": now - 300}
assert seen["index"] == {"misty_fox": {"url": "https://static-cdn.jtvnw.net/a.png", "next": now + 5000}}
assert seen["completed"] == ["r1"] and seen["known"] == {"reward:r1:b1": 5}
names = {str(p.relative_to(CONFIG)) for p in CONFIG.rglob("*") if p.is_file()}
assert {"images/avatars/misty_fox", f"images/drops/{KEY}", "images/index.json", "runtime/drops_patience.json", "runtime/slots.json"} <= names, names
assert not [n for n in names if any(w in n for w in ("bilder", "avatare", "stand.json", "geduld", "plaetze"))], names
assert "settings.json.defekt-20261220-101010" in names, "files that were moved aside back then stay where they are"
ok("the miner renames files and folders once and reads the old field names")

# --- The panel, on the same data ------------------------------------------
os.environ.update(CONFIG_DIR=str(CONFIG), ANALYTICS_DIR="/app/analytics")
import app as panel  # noqa: E402

panel.auth["open"] = True
web = panel.app.test_client()
get = lambda path: web.get(path, headers={"X-Miner-Lang": "de"}).get_json()  # noqa: E731
assert web.get("/avatar/misty_fox").data == PNG and web.get(f"/dropimg/{KEY}").data == PNG
assert get("/api/drops")["earned"][0]["kind"] == "reward"
assert get("/api/settings")["settings"]["hunt"] == {"enabled": True, "games": [], "skip": [], "languages": ["de", "en"], "suggest": False}
assert get("/api/events")[0]["msg"] == "Neuer Kanal: misty_fox (640 Punkte)"
panel.book_points()
rows = get("/api/points/all")["rows"]["misty_fox"]
assert rows == {"watch": [10, 1], "claim": [50, 1], "streak": [450, 1]}, rows
assert get("/api/bets")["counts"] == {"WIN": 1}
ok("the panel shows pictures, points, bets, drops and log as before")

# --- Both at the same time ------------------------------------------------
late = {"misty_fox": {"stream": "s1", "basis": 9, "letzte": 9, "seit": 1, "zuletzt": now, "grund": "order", "bonus": None}}
write("runtime/plaetze.json", late)  # the old miner saves once more while the new panel is already running
os.utime(CONFIG / "runtime/plaetze.json", (now + 100, now + 100))
mc.upgrade_layout(CONFIG)
assert json.loads((CONFIG / "runtime/slots.json").read_text()) == late and not (CONFIG / "runtime/plaetze.json").exists()
write("runtime/drops_geduld.json", {"old": 1})  # ... but a file left behind long ago does not come back
os.utime(CONFIG / "runtime/drops_geduld.json", (now - 9999, now - 9999))
mc.upgrade_layout(CONFIG)
assert "c1" in json.loads((CONFIG / "runtime/drops_patience.json").read_text())
mc.upgrade_layout(CONFIG / "nowhere")
ok("the newer file wins, nothing is renamed twice")
print("ALL OK")
