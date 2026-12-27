"""Offline-Test: Panel-Backend. Datenvertrag, Bilder, Verlauf, Aussehen, beschädigte Dateien."""
import json
import os
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ORDNER = Path(tempfile.mkdtemp())
CONFIG, ANALYTICS = ORDNER / "config", ORDNER / "analytics"
(CONFIG / "runtime").mkdir(parents=True)
ANALYTICS.mkdir()
os.environ.update(CONFIG_DIR=str(CONFIG), ANALYTICS_DIR=str(ANALYTICS))

import miner_config as mc  # noqa: E402
import app as panel  # noqa: E402
import timeline  # noqa: E402
from bets import BetBook  # noqa: E402
from eventlog import EventLog  # noqa: E402
from ledger import Ledger  # noqa: E402

KOPF = {"X-Miner-UI": "1"}
jetzt = time.time()


def ok(text):
    print("OK", text)


web = panel.app.test_client()
gast = panel.app.test_client()
passwort = (CONFIG / "initial_password.txt").read_text().strip()
assert web.post("/api/login", json={"password": passwort}, headers=KOPF, base_url="https://localhost").status_code == 200


def hole(pfad, status=200):
    antwort = web.get(pfad, base_url="https://localhost")
    assert antwort.status_code == status, (pfad, antwort.status_code, antwort.data[:200])
    return antwort.get_json() if antwort.mimetype == "application/json" else antwort


# --- Aussehen -------------------------------------------------------------
assert gast.get("/api/me").get_json() == {"logged_in": False, "protected": True, "name": "Twitch Miner", "color": "#9146ff", "variant": "expressive"}
alt = json.loads(json.dumps(mc.DEFAULTS))  # vollständige Datei der alten Version, mit den damaligen Werten
alt["username"], alt["appearance"] = "ich", {"name": "Mein Miner", "logo": ""}
alt["defaults"]["make_predictions"] = True
alt["defaults"]["bet"].update(percentage=5, max_points=50000)
alt["streamers"] = [{"username": "a", "enabled": True, "overrides": {"bet": {"percentage": 7}}}]
geprueft, fehler = mc.validate(alt)
assert not fehler and {**geprueft, "appearance": None} == {**alt, "appearance": None}
assert geprueft["appearance"] == {"name": "Mein Miner", "logo": "", "color": "#9146ff", "variant": "expressive"}
mc.write_json(str(panel.SETTINGS), alt)
gelesen = hole("/api/settings")
assert gelesen["settings"]["defaults"] == alt["defaults"]
ok("alte settings.json gilt unverändert, neue Felder bekommen den Standard")
neu = mc.validate({})[0]["defaults"]
vorlage = json.loads(panel.TEMPLATE.read_text("utf-8"))
for werte in (neu, vorlage["defaults"]):
    assert werte["make_predictions"] is False and werte["bet"]["percentage"] == 2 and werte["bet"]["max_points"] == 5000
assert vorlage["appearance"] == mc.DEFAULTS["appearance"]
ok("neue Installationen starten ohne Wetten")


def speichern(werte, status):
    antwort = web.put("/api/settings", json={"settings": werte, "rev": hole("/api/settings")["rev"]}, headers=KOPF, base_url="https://localhost")
    assert antwort.status_code == status, antwort.data
    return antwort.get_json()


e = gelesen["settings"]
e["appearance"].update(color="#7C4DFF", variant="tonal")
assert speichern(e, 200)["settings"]["appearance"]["color"] == "#7c4dff"
me = gast.get("/api/me").get_json()
assert me["color"] == "#7c4dff" and me["variant"] == "tonal"
for feld, werte in {"color": ["rot", "#fff", "#12345g", "#7c4dff;x", "", None, 5, "#7c4dff\n"], "variant": ["neon", "", None, 5, ["tonal"]]}.items():
    for wert in werte:
        e["appearance"] = {"name": "x", "logo": "", "color": "#7c4dff", "variant": "tonal", feld: wert}
        assert f"appearance.{feld}" in speichern(e, 422)["fields"], (feld, wert)
panel.SETTINGS.write_text(json.dumps({**alt, "appearance": {"name": "x", "color": "url(x)", "variant": {}}}))
assert {k: gast.get("/api/me").get_json()[k] for k in ("color", "variant")} == {"color": "#9146ff", "variant": "expressive"}
ok("Farbe und Art werden geprüft, die Anmeldeseite bekommt nie etwas Ungültiges")
mc.write_json(str(panel.SETTINGS), alt)
sicherung = json.dumps({"appearance": {"color": "#00ff00", "variant": "vibrant"}})
importiert = web.post("/api/settings/import", json={"text": sicherung}, headers=KOPF, base_url="https://localhost").get_json()
assert importiert["settings"]["appearance"] == {"name": "Mein Miner", "logo": "", "color": "#00ff00", "variant": "vibrant"}
assert hole("/api/meta")["variants"] == mc.VARIANTS
ok("Sicherung und Import kennen Farbe und Art")

# --- Zustand --------------------------------------------------------------
zeile = {"points": 5, "gained": 0, "title": None, "game": None, "viewers": None, "history": {}}
platz = {"name": "a", "title": "T", "game": "G", "viewers": 3, "since": jetzt, "minutes": 4, "reason": "order", "next_bonus_at": None, "drop": None}
stand = {"status": "running", "started": jetzt - 50, "uptime_since": jetzt - 90000, "last_active": jetzt, "heartbeat": jetzt, "slots": [platz],
         "streamers": [{"name": "a", "online": True, **zeile}, {"name": "b", "online": False, **zeile}]}
bilder = panel.AVATARS
bilder.mkdir(parents=True)
panel.DROP_IMAGES.mkdir()
(bilder / "a").write_bytes(b"\x89PNG\r\n\x1a\nbild")
mc.write_json(str(panel.STATE), stand)
z = hole("/api/state")
assert z["uptime_since"] == jetzt - 90000 and z["started"] == jetzt - 50 and z["slots"] == [platz] and z["watching"] == ["a"] and "last_active" not in z
assert [(s["watching"], s["avatar"]) for s in z["streamers"]] == [(True, True), (False, False)]
mc.write_json(str(panel.STATE), {**stand, "heartbeat": jetzt - 60})
z = hole("/api/state")
assert z["status"] == "offline" and z["slots"] == [] and not z["streamers"][0]["watching"] and z["uptime_since"] == jetzt - 90000
mc.write_json(str(panel.STATE), {**stand, "heartbeat": jetzt - 1000, "last_active": jetzt - 1000})
assert hole("/api/state")["uptime_since"] is None
alter_stand = {k: v for k, v in stand.items() if k not in ("slots", "uptime_since", "last_active")}
mc.write_json(str(panel.STATE), alter_stand)
z = hole("/api/state")
assert z["slots"] == [] and z["uptime_since"] == jetzt - 50
panel.STATE.unlink()
z = hole("/api/state")
assert z["status"] == "offline" and z["slots"] == [] and z["uptime_since"] is None
ok("Zustand mit Plätzen, Laufzeit und Bildern, auch offline, von der alten Version und ganz leer")

# --- Bilder ---------------------------------------------------------------
antwort = hole("/avatar/a")
assert antwort.data.endswith(b"bild") and antwort.mimetype == "image/png" and "max-age=86400" in antwort.headers["Cache-Control"]
assert antwort.headers["X-Content-Type-Options"] == "nosniff"
assert web.get("/avatar/a", headers={"If-None-Match": antwort.headers["ETag"]}, base_url="https://localhost").status_code == 304
(bilder / "boese").write_bytes(b"<svg onload=alert(1)>")
(panel.DROP_IMAGES / ("f" * 32)).write_bytes(b"\xff\xd8\xffjpg")
assert hole("/avatar/A").status_code == 200 and hole("/dropimg/" + "f" * 32).mimetype == "image/jpeg"
for pfad in ("/avatar/b", "/avatar/boese", "/avatar/..", "/avatar/../web_auth.json", "/avatar/..%2fweb_auth.json", "/avatar/%2e%2e%2f%2e%2e%2fweb_auth.json",
             "/avatar/.tmp-x", "/avatar/a%00", "/avatar/a%0a", "/dropimg/" + "e" * 32, "/dropimg/" + "F" * 32, "/dropimg/..%2favatare%2fa", "/dropimg/a"):
    hole(pfad, 404)
assert gast.get("/avatar/a").status_code == 401 and gast.get("/dropimg/" + "f" * 32).status_code == 401 and gast.get("/api/drops").status_code == 401
ok("Bilder nur angemeldet, nur mit gültigem Namen und Inhalt")

# --- Drops ----------------------------------------------------------------
assert hole("/api/drops") == {"updated": None, "active": [], "available": [], "earned": []}
mc.write_json(str(panel.DROPS), {"updated": 5, "active": [{"ends_at": jetzt - 1}, {"ends_at": jetzt + 60}], "available": [{"ends_at": None}, {"ends_at": 1}],
                                 "earned": [{"name": str(i)} for i in range(80)], "bestand": [{"geheim": 1}]})
d = hole("/api/drops")
assert set(d) == {"updated", "active", "available", "earned"} and len(d["active"]) == 1 and len(d["available"]) == 1 and len(d["earned"]) == 60
ok("Drops: Abgelaufenes fällt weg, höchstens 60 erhaltene")

# --- Verlauf --------------------------------------------------------------
rng, ms = random.Random(1), int(jetzt * 1000)
reihe, stand_punkte = [], 1000
for i in range(5000):
    stand_punkte += rng.choice([10, 10, 50, -5])
    reihe.append({"x": ms - (5000 - i) * 60000, "y": stand_punkte, "z": "Watch"})
reihe[2000]["y"], reihe[3000]["y"] = 999999, -5
reihe[4000] = {"x": reihe[4000]["x"], "y": reihe[3999]["y"] + 250, "z": "Raid"}
notizen = [{"borderColor": f, "label": {"style": {}, "text": t}, "x": reihe[n]["x"]} for f, t, n in (
    ("#45c1ff", "+300 - WATCH_STREAK", 10), ("#ffe045", "Decision: 0 - Schaffen wir es?", 20), ("#36b535", "Schaffen wir es?", 30),
    ("#ff4545", "Noch mal?", 40), ("#123456", "unbekannt", 50))]
(ANALYTICS / "ich").mkdir()
(ANALYTICS / "ich/a.json").write_text(json.dumps({"series": reihe[::-1] + [{"x": 5}, "kaputt"], "annotations": notizen}))
v = hole("/api/history/A?days=30")
p = v["points"]
assert len(p) == 600 and p[0] == reihe[0] and p[-1] == reihe[-1] and [q["x"] for q in p] == sorted(q["x"] for q in p)
assert max(q["y"] for q in p) == 999999 and min(q["y"] for q in p) == -5 and set(p[0]) == {"x", "y", "z"}
assert [(m["kind"], m["text"]) for m in v["marks"]] == [("streak", "+300"), ("bet", "Schaffen wir es?"), ("win", "Schaffen wir es?"), ("lose", "Noch mal?"), ("raid", "+250")]
kurz = hole("/api/history/a?days=1")
assert len(kurz["points"]) in range(598, 601) and kurz["points"][0]["x"] >= ms - 86400000
for n in (0, 1, 2, 599, 600, 601, 1200):
    duenn = timeline.thin(reihe[:n])
    assert len(duenn) == min(n, 600) or n > 600 and 300 < len(duenn) <= 600
    assert not n or duenn[0] == reihe[0] and duenn[-1] == reihe[n - 1]
assert hole("/api/history/gibtsnicht") == {"points": [], "marks": []}
hole("/api/history/..%2fx", 404)
ok("Verlauf: höchstens 600 Punkte mit Anfang, Ende und Extremen, Markierungen mit Art")

# --- Protokoll ------------------------------------------------------------
datei = panel.EVENTS


def schreiben(nummern, art="a", ende="\n"):
    with open(datei, art, encoding="utf-8") as f:
        f.write("".join(json.dumps({"id": n, "t": n, "level": "INFO", "event": None, "msg": f"Zeile {n} äöü"}, ensure_ascii=False) + "\n" for n in nummern[:-1]))
        f.write(json.dumps({"id": nummern[-1], "t": 1, "level": "INFO", "event": None, "msg": "letzte"}) + ende)


assert hole("/api/events") == []
schreiben([1, 2, 3])
assert [r["id"] for r in hole("/api/events")] == [1, 2, 3] and [r["id"] for r in hole("/api/events?after=2")] == [3]
with open(datei, "a") as f:
    f.write('{"id": 4, "t": 1, "le')
assert [r["id"] for r in hole("/api/events?after=2")] == [3]
with open(datei, "a") as f:
    f.write('vel": "INFO", "event": null, "msg": "fertig"}\nkeine Zeile\n{"id": "x"}\n')
schreiben([5])
assert [r["id"] for r in hole("/api/events?after=3")] == [4, 5]
log = EventLog(datei)
log.after()
vorher = log.offset
schreiben([6])
log.after()
assert log.offset > vorher and len(log.rows) == 6 and log.after(5)[0]["id"] == 6
tmp = datei.with_suffix(".neu")
tmp.write_text(datei.read_text().split("\n", 3)[3])  # der Miner kürzt vorn
os.replace(tmp, datei)
assert [r["id"] for r in log.after()] == [4, 5, 6]
datei.unlink()
assert log.after() == [] and log.last_id() == 0
schreiben([1, 2], "w")
assert [r["id"] for r in log.after()] == [1, 2]
schreiben([1], "w")
assert [r["id"] for r in log.after()] == [1]
schreiben(list(range(2, 3000)))
assert len(hole("/api/events")) == 1500 and hole("/api/events")[-1]["id"] == 2999
t = time.perf_counter()
for _ in range(50):
    log.after(2998)
assert time.perf_counter() - t < 0.5
ok("Protokoll wird nur weitergelesen, übersteht halbe Zeilen, Kürzen und Neuanlegen")

# --- Wettbuch -------------------------------------------------------------
wette = "EventPrediction(event_id=1, streamer=Streamer(username=a, channel_id=1, channel_points=1k), title=Klappt es?) - Decision: 0: Ja (BLUE) - Result: WIN, Gained: +1.2k"


def ereignis(nummer, art, text):
    with open(datei, "a", encoding="utf-8") as f:
        f.write(json.dumps({"id": nummer, "t": nummer, "level": "INFO", "event": art, "msg": text}) + "\n")


buch = BetBook(CONFIG / "points" / "wetten.json")
buch.update(log)
ereignis(3000, "BET_WIN", wette)
ereignis(3001, "BET_FAILED", "Failed")
buch.update(log), buch.update(log)
assert buch.summary()["counts"] == {"WIN": 1, "FAILED": 1} and buch.summary()["rows"][0]["pick"] == "Ja"
assert BetBook(CONFIG / "points" / "wetten.json").summary() == buch.summary()
datei.unlink()
ereignis(1, "BET_WIN", wette)
buch.update(log)
assert buch.summary()["counts"]["WIN"] == 2
ok("Wettbuch zählt jede Wette einmal, auch wenn das Protokoll neu beginnt")

# --- Punkte-Tagebuch und Wettbuch hängen nicht voneinander ab --------------
gerufen, schlaf = [], panel.time.sleep


class Ende(BaseException):
    pass


def einmal(sekunden):
    raise Ende


def kaputt(*_):
    raise RuntimeError("Tagebuch kaputt")


echtes_buch, panel.ledger.update = panel.ledger.update, kaputt
mc.write_json(str(panel.STATE), stand)
panel.bets.update = lambda log: gerufen.append(log)
panel.time.sleep = einmal
try:
    panel.keep_books()
except Ende:
    pass
panel.time.sleep, panel.ledger.update = schlaf, echtes_buch
assert gerufen == [panel.log]
ok("ein Fehler im Punkte-Tagebuch hält das Wettbuch nicht auf")

# --- Beschädigte Dateien --------------------------------------------------
punkte = CONFIG / "points"


def beiseite(name):
    return [p.read_text() for p in sorted(CONFIG.rglob(f"{name}.defekt-*"))]


for inhalt in ('{"session": 1, "se', "", '["falsche Form"]'):
    for p in punkte.glob("current.json*"):
        p.unlink()
    (punkte / "current.json").write_text(inhalt)
    buch = Ledger(punkte)
    assert buch.rows(None) == ({}, None) and beiseite("current.json") == [inhalt], inhalt
    buch.update({"started": 1, "streamers": [{"name": "a", "gained": 10, "history": {"WATCH": {"amount": 10, "counter": 1}}}]}, "Europe/Berlin")
    assert Ledger(punkte).rows(None)[0] == {"a": {"watch": [10, 1]}} and beiseite("current.json") == [inhalt]
for n in (1, 2):
    (punkte / "doppelt.json").write_text(f"{{{n}")
    assert mc.read_json(punkte / "doppelt.json", "nichts") == "nichts"
assert sorted(beiseite("doppelt.json")) == ["{1", "{2"]
(punkte / "bets.json").write_text("{kaputt")
assert BetBook(punkte / "bets.json").summary()["counts"] == {} and beiseite("bets.json") == ["{kaputt"]
panel.SETTINGS.write_bytes(b"\xff\xfe kaputt")
assert hole("/api/settings")["settings"]["username"] == "" and not panel.SETTINGS.exists() and len(list(CONFIG.glob("settings.json.defekt-*"))) == 1
panel.CONTROL.write_text("{")
assert web.post("/api/miner/stop", headers=KOPF, base_url="https://localhost").status_code == 200
assert mc.read_json(str(panel.CONTROL)) == {"paused": True} and beiseite("control.json") == ["{"]
ok("beschädigte Dateien landen als *.defekt-<zeit> daneben und werden nie überschrieben")

gesichert = []
echt_fsync, os.fsync = os.fsync, lambda fd: gesichert.append(fd)
mc.write_json(str(CONFIG / "x.json"), {"a": "ä"})
mc.write_json(str(CONFIG / "x.json"), {"a": "ö"}, sync=False)
os.fsync = echt_fsync
assert len(gesichert) == 1 and mc.read_json(str(CONFIG / "x.json")) == {"a": "ö"} and (CONFIG / "x.json").stat().st_mode & 0o777 == 0o600
try:
    mc.write_json(str(CONFIG / "x.json"), {"a": object()})
    raise SystemExit("Fehler nicht gemeldet")
except TypeError:
    pass
assert mc.read_json(str(CONFIG / "x.json")) == {"a": "ö"} and not list(CONFIG.glob(".tmp-*"))
ok("Schreiben ist atomar, wartet auf die Platte und lässt nichts liegen")

# --- Meldung im Miner, Reihenfolge der Module -----------------------------
lauf = """
import run, miner_config as mc
class Stopp(BaseException): pass
def stopp(_): raise Stopp
run.SETTINGS.write_text('{"username": ')
run.time.sleep = stopp
try: run.load_settings()
except Stopp: pass
print(run.state.data["status"], run.state.data["error"])
"""
aus = subprocess.run([sys.executable, "-c", lauf], cwd="/app", capture_output=True, text=True)
assert aus.stdout.startswith("error settings.json war beschädigt und liegt jetzt als config/settings.json.defekt-"), (aus.stdout, aus.stderr)
ok("der Miner sagt, wo die beschädigte settings.json liegt")
for modul in ("hls_playback", "drops_filter", "plaetze", "streak_speicher", "kanal_sync", "drops_stand", "bilder", "run"):
    aus = subprocess.run([sys.executable, "-c", f"import {modul}, run"], cwd="/app", capture_output=True, text=True)
    assert aus.returncode == 0, (modul, aus.stderr[-800:])
ok("jedes Modul darf zuerst geladen werden, auch hls_playback")
print("ALLES OK")
