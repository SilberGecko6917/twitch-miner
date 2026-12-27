"""Offline-Test: der ganze Miner mit nachgebautem Twitch, vom Start über einen Neustart bis zum Ende. Zeitraffer."""
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

RAFFER = 30
PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 300
KANAELE = ["mondgurke", "nebelfux", "moorkauz", "tintenwal"]
LIVE = {"mondgurke": "7", "nebelfux": "8", "moorkauz": "7"}  # Kanal -> Spiel
BILD = "https://static-cdn.jtvnw.net/"


# --- Der Prozess: echtes run.py, nur Netz und Uhr sind ersetzt ------------
def miner():
    import socket

    import requests

    echt_zeit, echt_schlafen, beginn = time.time, time.sleep, time.time()
    versatz = float(os.environ.get("VERSATZ", "0"))
    time.time = lambda: beginn + versatz + (echt_zeit() - beginn) * RAFFER
    time.sleep = lambda s: echt_schlafen(s / RAFFER)
    socket.gethostbyname = lambda _: "127.0.0.1"

    class Antwort:
        def __init__(self, daten=None, text="", code=200, url="", roh=b""):
            self.daten, self.text, self.status_code, self.url, self.roh = daten, text or json.dumps(daten), code, url, roh

        def json(self):
            return self.daten

        def iter_content(self, *_, **__):
            yield self.roh

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

    def drop(nummer, minuten):
        return {"id": f"d{nummer}", "name": f"Drop {nummer}", "startAt": "2020-01-01T00:00:00Z", "endAt": "2099-01-01T00:00:00Z",
                "requiredMinutesWatched": minuten, "requiredSubs": 0, "benefitEdges": [{"benefit": {"name": "Hut", "imageAssetURL": BILD + "hut.png"}}],
                "self": {"currentMinutesWatched": 0, "isClaimed": False, "hasPreconditionsMet": True}}

    def gql(frage):
        art, v = frage["operationName"], frage.get("variables") or {}
        name = v.get("login") or v.get("channel") or v.get("channelLogin")
        if art == "GetIDFromLogin":
            return {"user": {"id": str(KANAELE.index(name) + 1)}}
        if art == "ChannelFollows":
            return {"user": {"follows": {"edges": [{"node": {"login": n}, "cursor": n} for n in KANAELE], "pageInfo": {"hasNextPage": False}}}}
        if art == "ChannelPointsContext":
            return {"community": {"channel": {"self": {"communityPoints": {"balance": 1000, "activeMultipliers": [], "availableClaim": None}}}}}
        if art == "VideoPlayerStreamInfoOverlayChannel":
            spiel = LIVE.get(name)
            return {"user": {"stream": spiel and {"id": f"stream-{name}", "tags": [], "viewersCount": 12},
                             "broadcastSettings": {"title": f"Titel {name}", "game": spiel and {"id": spiel, "name": f"Spiel {spiel}", "displayName": f"Spiel {spiel}"}}}}
        if art == "PlaybackAccessToken":
            return {"streamPlaybackAccessToken": {"signature": "s", "value": "v"}}
        if art == "DropsFilter":  # die Aktion gehört zu Spiel 7, nebelfux nimmt teil, streamt aber etwas anderes
            return {"channel": {"viewerDropCampaigns": [{"id": "c1", "name": "Aktion", "game": {"id": "7", "displayName": "Spiel 7"}, "timeBasedDrops": [drop(1, 60)]}]}}
        if art == "Inventory":
            return {"currentUser": {"inventory": {"dropCampaignsInProgress": None, "completedRewardCampaigns": [], "gameEventDrops": [
                {"id": "g1", "name": "Alter Hut", "imageURL": BILD + "alt.png", "lastAwardedAt": "2026-01-01T00:00:00Z", "game": {"displayName": "Spiel 7"}, "isConnected": True}]}}}
        if art == "ViewerDropsDashboard":
            return {"currentUser": {"dropCampaigns": None}, "rewardCampaignsAvailableToUser": [
                {"id": "r1", "name": "Sommer", "startsAt": "2020-01-01T00:00:00Z", "endsAt": "2099-01-01T00:00:00Z", "summary": "Watch 15 minutes of /mondgurke!", "game": None,
                 "unlockRequirements": {"subsGoal": 0, "minuteWatchedGoal": 15}, "image": {"image1xURL": BILD + "r.png"}, "rewards": [{"name": "Code", "thumbnailImage": None}]}]}
        if art == "Profilbilder":
            return {"users": [{"login": n, "profileImageURL": f"{BILD}{n}.png"} for n in re.findall(r'"(\w+)"', frage["query"])]}
        return {}

    def post(url, json=None, **kw):
        if "gql.twitch.tv" not in url:
            return Antwort(code=204)
        return Antwort([{"data": gql(f)} for f in json] if isinstance(json, list) else {"data": gql(json)})

    def get(url, **kw):
        if url.startswith(BILD):
            return Antwort(roh=PNG)
        if "usher" in url:
            return Antwort(text="#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=2\nhttps://v.example.net/low.m3u8\n", url=url)
        if "low.m3u8" in url:
            n = int(time.time() / 2)
            return Antwort(text="#EXTM3U\n" + "".join(f"#EXTINF:2,\nseg{i}.ts\n" for i in range(n - 9, n)), url=url)
        if "settings" in url:
            return Antwort(text='"spade_url":"https://spade.example.net"')
        return Antwort(text="https://assets.twitch.tv/config/settings.abc.js")

    class Sitzung:
        def get(self, url, **kw):
            return get(url, **kw)

        def head(self, url, **kw):
            return Antwort()

        def close(self):
            pass

    requests.post, requests.get, requests.Session = post, get, Sitzung
    import run
    from TwitchChannelPointsMiner.classes.Twitch import Twitch
    from TwitchChannelPointsMiner.classes.TwitchLogin import TwitchLogin
    from TwitchChannelPointsMiner.classes.TwitchWebSocket import TwitchWebSocket
    from TwitchChannelPointsMiner.classes.WebSocketsPool import WebSocketsPool
    Twitch.login = lambda self: None
    TwitchLogin.get_auth_token, TwitchLogin.get_user_id = lambda self: "x", lambda self: "99"
    TwitchWebSocket.run_forever = lambda self, **_: None
    TwitchWebSocket.close = lambda self: None

    def verdienen(kanal, punkte, grund, zaehler=[1000]):
        zaehler[0] += punkte
        nachricht = {"type": "points-earned", "data": {"timestamp": str(time.time()), "channel_id": str(KANAELE.index(kanal) + 1),
                     "balance": {"balance": zaehler[0], "channel_id": str(KANAELE.index(kanal) + 1)}, "point_gain": {"total_points": punkte, "reason_code": grund}}}
        WebSocketsPool.on_message(run.state.miner.ws_pool.ws[0], json.dumps({"type": "MESSAGE", "data": {
            "topic": "community-points-user-v1.99", "message": json.dumps(nachricht)}}))

    def zuschauer():
        while run.state.data["status"] != "running" or not run.ready(run.state.miner):
            echt_schlafen(0.1)
        verdienen("mondgurke", 10, "WATCH")
        verdienen("mondgurke", 50, "CLAIM")
        Path("/app/bereit").write_text("ja")
        while not Path("/app/ende").exists():
            echt_schlafen(0.05)
        # in letzter Sekunde kommt noch etwas dazu
        verdienen("mondgurke", 300, "WATCH_STREAK")
        os.kill(os.getpid(), signal.SIGTERM)

    threading.Thread(target=zuschauer, daemon=True).start()
    run.main()


if len(sys.argv) > 1:
    miner()
    sys.exit(0)

# --- Der Test: sieht nur, was auch das Panel sieht -------------------------
import miner_config as mc  # noqa: E402

CONFIG = Path("/app/config")
os.environ.update(CONFIG_DIR=str(CONFIG), ANALYTICS_DIR="/app/analytics")
import app as panel  # noqa: E402

panel.auth["open"] = True
web = panel.app.test_client()
einst, fehler = mc.validate({"username": "ich", "streamers": [{"username": "mondgurke", "enabled": True}],
                             "defaults": {**mc.DEFAULTS["defaults"], "chat": "NEVER"}})
assert not fehler, fehler
mc.write_json(str(CONFIG / "settings.json"), einst)


def ok(text):
    print("OK", text)


def warte(f, sekunden, was):
    ende = time.time() + sekunden
    while time.time() < ende:
        if f():
            return
        assert p.poll() is None, f"{was}: der Miner hat sich beendet"
        time.sleep(0.2)
    print((CONFIG / "runtime/events.jsonl").read_text()[-3000:])
    raise AssertionError(f"{was}: {json.dumps(zustand(), ensure_ascii=False)[:1500]}")


def zustand():
    return web.get("/api/state").get_json()


def drops():
    return web.get("/api/drops").get_json()


def starten(versatz=0):
    for n in ("bereit", "ende"):
        Path("/app", n).unlink(missing_ok=True)
    # der erste Lauf hat im Zeitraffer schon Vorsprung, der zweite schließt daran an
    return subprocess.Popen([sys.executable, "/app/tests/test_gesamt.py", "miner"], cwd="/app", stdout=subprocess.DEVNULL,
                            env={**os.environ, "VERSATZ": str(versatz), "PYTHONPATH": "/app"})


def jetzt_im_miner():
    return mc.read_json(str(CONFIG / "runtime/state.json"))["heartbeat"]


# Das Panel rechnet mit der echten Uhr, der Miner mit seiner schnellen
echte_uhr = panel.time
panel.time = type("Uhr", (), {"time": staticmethod(lambda: mc.read_json(str(CONFIG / "runtime/state.json"), {"heartbeat": 0})["heartbeat"]),
                              "sleep": echte_uhr.sleep})
p = starten()
warte(lambda: Path("/app/bereit").exists() and len(zustand().get("slots", [])) == 2, 60, "nicht bereit")
z = zustand()
assert z["status"] == "running" and [s["name"] for s in z["streamers"]] == KANAELE and z["total"] == 4
plaetze = {s["name"]: s for s in z["slots"]}
assert set(plaetze) <= set(LIVE) and all(s["reason"] in ("streak", "drops", "order") and s["title"] == f"Titel {s['name']}" for s in z["slots"]), z["slots"]
assert {s["name"] for s in z["streamers"] if s["watching"]} == set(plaetze)
ok("Start: Kanäle geladen, zwei Plätze belegt")
warte(lambda: zustand()["slots"] and {s["name"]: s["reason"] for s in zustand()["slots"]}.get("mondgurke") in ("streak", "drops")
      and all(s["minutes"] >= 1 for s in zustand()["slots"]), 60, "Minuten zählen nicht")
mond = next(s for s in zustand()["slots"] if s["name"] == "mondgurke")
assert mond["drop"] == {"campaign": "Aktion", "name": "Drop 1", "required": 60, "minutes": None} and mond["next_bonus_at"], mond
ok("Drop und nächster Bonus stehen am Platz")
warte(lambda: drops()["earned"] and drops()["available"] and drops()["earned"][0]["image"] and drops()["active"] and drops()["active"][0]["image"], 60, "Drops fehlen")
d = drops()
assert [(a["campaign"], a["name"], a["channel"], a["minutes"]) for a in d["active"]] == [("Aktion", "Drop 1", "mondgurke", None)], d["active"]
assert d["available"][0]["channels"] == ["mondgurke"] and d["available"][0]["followed"] and d["earned"][0]["name"] == "Alter Hut"
assert web.get(d["earned"][0]["image"]).data == PNG
ok("Drops, Belohnungen und Bilder kommen im Panel an, der Kanal mit anderem Spiel zählt nicht")
warte(lambda: all(s["avatar"] for s in zustand()["streamers"]), 30, "Profilbilder fehlen")
assert web.get("/avatar/tintenwal").data == PNG
ok("Profilbilder sind da")
panel.book_points()
vorher = zustand()
Path("/app/ende").touch()
assert p.wait(40) == 0
z = mc.read_json(str(CONFIG / "runtime/state.json"))
assert next(s for s in z["streamers"] if s["name"] == "mondgurke")["points"] == 1360, z["streamers"]
ok("die Punkte aus der letzten Sekunde stehen im letzten Stand")

p = starten(jetzt_im_miner() - time.time() + 60)
warte(lambda: Path("/app/bereit").exists() and len(zustand().get("slots", [])) == 2, 60, "nach dem Neustart nicht bereit")
n = zustand()
assert n["started"] > vorher["started"] and n["uptime_since"] == vorher["uptime_since"]
panel.book_points()
heute = web.get("/api/points/all").get_json()["rows"]["mondgurke"]
assert heute == {"watch": [20, 2], "claim": [100, 2], "streak": [300, 1]}, heute
ok("Neustart: Laufzeit läuft weiter, im Tagebuch fehlt nichts und zählt nichts doppelt")
meldungen = [e for e in web.get("/api/events").get_json() if e["level"] in ("WARNING", "ERROR")]
assert not [m for m in meldungen if "Traceback" in m["msg"] or "Drops-" in m["msg"] or "Einstellungen oder Zustand" in m["msg"]], meldungen
assert not [e for e in web.get("/api/events").get_json() if "Drop erhalten" in e["msg"]]
Path("/app/ende").touch()
assert p.wait(40) == 0
ok(f"sauberes Ende, keine Fehler aus den Erweiterungen ({len(meldungen)} andere Warnungen)")
for m in meldungen:
    print("   ", m["level"], m["msg"][:160])
print("ALLES OK")
