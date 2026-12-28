"""Offline test: the whole miner with a rebuilt Twitch, from the start across a restart to the end. In time lapse."""
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

SPEED = 30
PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 300
CHANNELS = ["moon_pickle", "misty_fox", "mossy_owl", "inkwhale"]
STRANGERS = ["stranger_fr", "stranger_de"]
LIVE = {"moon_pickle": "7", "misty_fox": "8", "mossy_owl": "8", "stranger_fr": "9", "stranger_de": "9"}  # channel -> game
IMAGE = "https://static-cdn.jtvnw.net/"


# --- The process: the real run.py, only network and clock are replaced ----
def miner():
    import socket

    import requests

    real_time, real_sleep, begin = time.time, time.sleep, time.time()
    offset = float(os.environ.get("OFFSET", "0"))
    time.time = lambda: begin + offset + (real_time() - begin) * SPEED
    time.sleep = lambda s: real_sleep(s / SPEED)
    socket.gethostbyname = lambda _: "127.0.0.1"
    everyone = CHANNELS + STRANGERS

    class Answer:
        def __init__(self, data=None, text="", code=200, url="", raw=b""):
            self.data, self.text, self.status_code, self.url, self.raw = data, text or json.dumps(data), code, url, raw

        def json(self):
            return self.data

        def iter_content(self, *_, **__):
            yield self.raw

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

    def drop(number, minutes):
        return {"id": f"d{number}", "name": f"Drop {number}", "startAt": "2020-01-01T00:00:00Z", "endAt": "2099-01-01T00:00:00Z",
                "requiredMinutesWatched": minutes, "requiredSubs": 0, "benefitEdges": [{"benefit": {"name": "Hat", "imageAssetURL": IMAGE + "hat.png"}}],
                "self": {"currentMinutesWatched": 0, "isClaimed": False, "hasPreconditionsMet": True}}

    def gql(request):
        kind, v = request["operationName"], request.get("variables") or {}
        name = v.get("login") or v.get("channel") or v.get("channelLogin")
        if kind == "GetIDFromLogin":
            return {"user": {"id": str(everyone.index(name) + 1)}}
        if kind == "ChannelFollows":
            return {"user": {"follows": {"edges": [{"node": {"login": n}, "cursor": n} for n in CHANNELS], "pageInfo": {"hasNextPage": False}}}}
        if kind == "ChannelPointsContext":
            return {"community": {"channel": {"self": {"communityPoints": {"balance": 1000, "activeMultipliers": [], "availableClaim": None}}}}}
        if kind == "VideoPlayerStreamInfoOverlayChannel":
            game = LIVE.get(name)
            return {"user": {"stream": game and {"id": f"stream-{name}", "tags": [], "viewersCount": 12},
                             "broadcastSettings": {"title": f"Title {name}", "game": game and {"id": game, "name": f"Game {game}", "displayName": f"Game {game}"}}}}
        if kind == "PlaybackAccessToken":
            return {"streamPlaybackAccessToken": {"signature": "s", "value": "v"}}
        if kind == "DropsFilter":  # the campaign belongs to game 7 and is over in the second run
            campaign = {"id": "c1", "name": "Campaign", "game": {"id": "7", "displayName": "Game 7"}, "timeBasedDrops": [drop(1, 60)]}
            return {"channel": {"viewerDropCampaigns": [] if offset else [campaign]}}
        if kind == "Inventory":
            return {"currentUser": {"inventory": {"dropCampaignsInProgress": None, "completedRewardCampaigns": [], "gameEventDrops": [
                {"id": "g1", "name": "Old Hat", "imageURL": IMAGE + "old.png", "lastAwardedAt": "2026-01-01T00:00:00Z", "game": {"displayName": "Game 7"}, "isConnected": True}]}}}
        if kind == "ViewerDropsDashboard":
            return {"currentUser": {"dropCampaigns": None}, "rewardCampaignsAvailableToUser": [
                {"id": "r1", "name": "Summer", "startsAt": "2020-01-01T00:00:00Z", "endsAt": "2099-01-01T00:00:00Z", "game": None,
                 "summary": "Watch 20 minutes on a participating channel in the following Categories: Game 9, Game 10",
                 "unlockRequirements": {"subsGoal": 0, "minuteWatchedGoal": 20}, "image": {"image1xURL": IMAGE + "r.png"}, "rewards": [{"name": "Code", "thumbnailImage": None}]}]}
        if kind == "DropHunter":
            number = v["n"].rsplit(" ", 1)[1]
            return {"game": {"id": number, "slug": "x", "displayName": v["n"], "streams": {"edges": [{"node": {"viewersCount": 5, "broadcaster": {
                "login": n, "broadcastSettings": {"language": n[-2:].upper()}, "channel": {"viewerDropCampaigns": None}}}} for n in STRANGERS if LIVE[n] == number]}}}
        if kind == "RewardList":
            return {"channel": {"self": {"watchStreakMilestone": {"watchStreakMilestone": {"value": str(int(v["channelID"]) * 10)}, "watchStreakCopoBonus": 450, "state": "ACTIVE",
                                                                  "missedStreams": None, "expiresAt": None}}}}
        if kind == "ProfileImages":
            return {"users": [{"login": n, "profileImageURL": f"{IMAGE}{n}.png"} for n in re.findall(r'"(\w+)"', request["query"])]}
        return {}

    def post(url, json=None, **kw):
        if "gql.twitch.tv" not in url:
            return Answer(code=204)
        return Answer([{"data": gql(f)} for f in json] if isinstance(json, list) else {"data": gql(json)})

    def get(url, **kw):
        if url.startswith(IMAGE):
            return Answer(raw=PNG)
        if "usher" in url:
            return Answer(text="#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=2\nhttps://v.example.net/low.m3u8\n", url=url)
        if "low.m3u8" in url:
            n = int(time.time() / 2)
            return Answer(text="#EXTM3U\n" + "".join(f"#EXTINF:2,\nseg{i}.ts\n" for i in range(n - 9, n)), url=url)
        if "settings" in url:
            return Answer(text='"spade_url":"https://spade.example.net"')
        return Answer(text="https://assets.twitch.tv/config/settings.abc.js")

    class Session:
        def get(self, url, **kw):
            return get(url, **kw)

        def head(self, url, **kw):
            return Answer()

        def close(self):
            pass

    requests.post, requests.get, requests.Session = post, get, Session
    import run
    import streak_counts
    from TwitchChannelPointsMiner.classes.Twitch import Twitch
    from TwitchChannelPointsMiner.classes.TwitchLogin import TwitchLogin
    from TwitchChannelPointsMiner.classes.TwitchWebSocket import TwitchWebSocket
    from TwitchChannelPointsMiner.classes.WebSocketsPool import WebSocketsPool
    streak_counts.SPACING = 5
    Twitch.login = lambda self: None
    TwitchLogin.get_auth_token, TwitchLogin.get_user_id = lambda self: "x", lambda self: "99"
    TwitchWebSocket.run_forever = lambda self, **_: None
    TwitchWebSocket.close = lambda self: None

    def earn(channel, points, reason, balance={}):
        balance[channel] = balance.get(channel, 1000) + points
        number = str(everyone.index(channel) + 1)
        message = {"type": "points-earned", "data": {"timestamp": str(time.time()), "channel_id": number, "balance": {"balance": balance[channel], "channel_id": number},
                                                     "point_gain": {"total_points": points, "reason_code": reason}}}
        WebSocketsPool.on_message(run.state.miner.ws_pool.ws[0], json.dumps({"type": "MESSAGE", "data": {
            "topic": "community-points-user-v1.99", "message": json.dumps(message)}}))

    def viewer():
        while run.state.data["status"] != "running" or not run.ready(run.state.miner):
            real_sleep(0.1)
        earn("moon_pickle", 10, "WATCH")
        earn("moon_pickle", 50, "CLAIM")
        Path("/app/ready").write_text("yes")
        while not Path("/app/end").exists():
            if Path("/app/guest").exists():
                Path("/app/guest").unlink()
                earn("stranger_de", 10, "WATCH")
            if Path("/app/broken").exists():  # the thread that watches the streams dies
                Path("/app/broken").unlink()
                run.state.miner.minute_watcher_thread = finished = threading.Thread(target=str)
                finished.start()
            real_sleep(0.05)
        # something comes in at the last second
        earn("moon_pickle", 300, "WATCH_STREAK")
        os.kill(os.getpid(), signal.SIGTERM)

    threading.Thread(target=viewer, daemon=True).start()
    run.main()


if len(sys.argv) > 1:
    miner()
    sys.exit(0)

# --- The test: only sees what the panel sees ------------------------------
import miner_config as mc  # noqa: E402

CONFIG = Path("/app/config")
os.environ.update(CONFIG_DIR=str(CONFIG), ANALYTICS_DIR="/app/analytics")
import app as panel  # noqa: E402

panel.auth["open"] = True
web = panel.app.test_client()
settings, errors = mc.validate({"username": "me", "streamers": [{"username": "moon_pickle", "enabled": True}],
                                "defaults": {**mc.DEFAULTS["defaults"], "chat": "NEVER"}})
assert not errors, errors
mc.write_json(str(CONFIG / "settings.json"), settings)


def ok(text):
    print("OK", text)


def wait(f, seconds, what):
    end = time.time() + seconds
    while time.time() < end:
        if f():
            return
        assert p.poll() is None, f"{what}: the miner has ended"
        time.sleep(0.2)
    print((CONFIG / "runtime/events.jsonl").read_text()[-3000:])
    raise AssertionError(f"{what}: {json.dumps(state(), ensure_ascii=False)[:1500]}")


def state():
    return web.get("/api/state").get_json()


def drops():
    return web.get("/api/drops").get_json()


def start(offset=0):
    for n in ("ready", "end"):
        Path("/app", n).unlink(missing_ok=True)
    # The first run is ahead because of the time lapse, the second one goes on from there
    return subprocess.Popen([sys.executable, "/app/tests/test_full_run.py", "miner"], cwd="/app", stdout=subprocess.DEVNULL,
                            env={**os.environ, "OFFSET": str(offset), "PYTHONPATH": "/app"})


def heartbeat():
    return mc.read_json(str(CONFIG / "runtime/state.json"), {"heartbeat": 0})["heartbeat"]


# The panel uses the real clock, the miner its fast one
real_clock = panel.time
panel.time = type("Clock", (), {"time": staticmethod(heartbeat), "sleep": real_clock.sleep})
p = start()
wait(lambda: Path("/app/ready").exists() and len(state().get("slots", [])) == 2, 60, "not ready")
z = state()
assert z["status"] == "running" and [s["name"] for s in z["streamers"]] == CHANNELS and z["total"] == 4
taken = {s["name"]: s for s in z["slots"]}
assert set(taken) <= set(CHANNELS) and all(s["reason"] in ("streak", "drops", "order") and s["title"] == f"Title {s['name']}" for s in z["slots"]), z["slots"]
assert {s["name"] for s in z["streamers"] if s["watching"]} == set(taken)
ok("start: channels loaded, two slots taken")
wait(lambda: state()["slots"] and {s["name"]: s["reason"] for s in state()["slots"]}.get("moon_pickle") in ("streak", "drops")
     and all(s["minutes"] >= 1 for s in state()["slots"]), 60, "minutes do not count")
moon = next(s for s in state()["slots"] if s["name"] == "moon_pickle")
assert moon["drop"] == {"campaign": "Campaign", "name": "Drop 1", "required": 60, "minutes": None} and moon["next_bonus_at"] and not moon["guest"], moon
ok("drop and next bonus are in the slot")
wait(lambda: drops()["earned"] and drops()["available"] and drops()["earned"][0]["image"] and drops()["active"] and drops()["active"][0]["image"], 60, "no drops")
d = drops()
assert [(a["campaign"], a["name"], a["channel"], a["minutes"]) for a in d["active"]] == [("Campaign", "Drop 1", "moon_pickle", None)], d["active"]
assert d["available"][0]["categories"] == ["Game 9", "Game 10"] and d["available"][0]["hunt"]["state"] == "waiting" and d["earned"][0]["name"] == "Old Hat", d
assert web.get(d["earned"][0]["image"]).data == PNG
ok("drops, rewards and images arrive in the panel, the hunter waits for the followed channel with a drop")
wait(lambda: all(s["avatar"] and s["streak"] for s in state()["streamers"]), 60, "no pictures or streaks")
assert web.get("/avatar/inkwhale").data == PNG and [s["streak"]["count"] for s in state()["streamers"]] == [10, 20, 30, 40]
ok("profile pictures and streak counts are there")
wait(lambda: state()["health"], 30, "no health check")
checks = {c["key"]: c["state"] for c in state()["health"]["checks"]}
assert checks["watching"] == checks["connection"] == checks["tasks"] == "ok" and not {"warning", "error"} & set(checks.values()), state()["health"]
ok("the health check runs and is content")
panel.book_points()
before = state()
Path("/app/end").touch()
assert p.wait(40) == 0
z = mc.read_json(str(CONFIG / "runtime/state.json"))
assert next(s for s in z["streamers"] if s["name"] == "moon_pickle")["points"] == 1360, z["streamers"]
ok("the points of the last second are in the last state")

p = start(heartbeat() - time.time() + 60)
wait(lambda: Path("/app/ready").exists() and len(state().get("slots", [])) == 2, 60, "not ready after the restart")
n = state()
assert n["started"] > before["started"] and n["uptime_since"] == before["uptime_since"]
assert [s["streak"]["count"] for s in n["streamers"]] == [10, 20, 30, 40]
panel.book_points()
total = web.get("/api/points/all").get_json()["rows"]["moon_pickle"]
assert total == {"watch": [20, 2], "claim": [100, 2], "streak": [300, 1]}, total
ok("restart: the uptime goes on, nothing is missing in the ledger and nothing counts twice")

# No followed channel has a drop any more: now it is the hunter's turn
wait(lambda: any(s["guest"] for s in state()["slots"]), 90, "no guest")
guest = next(s for s in state()["slots"] if s["guest"])
assert guest["name"] == "stranger_de" and guest["reason"] == "drops" and guest["drop"]["name"] == "Code" and guest["drop"]["required"] == 20, guest
assert [s["name"] for s in state()["streamers"]] == CHANNELS
wait(lambda: drops()["available"][0]["hunt"]["state"] == "watching" and drops()["available"][0]["hunt"]["minutes"] >= 2, 60, "the hunt is not counted")
wait(lambda: next((s["avatar"] for s in state()["slots"] if s["guest"]), None), 60, "no picture of the guest")
Path("/app/guest").touch()
wait(lambda: panel.book_points() or web.get("/api/points/all").get_json()["guests"] == ["stranger_de"], 60, "points of the guest are not booked")
assert web.get("/api/points/all").get_json()["rows"]["stranger_de"] == {"watch": [10, 1]}
ok("the drop hunter finds a participating channel, watches it as a guest, and its points are booked")
entries = web.get("/api/events").get_json()
trouble = [e for e in entries if e["level"] in ("WARNING", "ERROR")]
assert not [m for m in trouble if "latest version" not in m["msg"]], trouble
assert not [e for e in entries if "Drop received" in e["msg"]] and any("Drop hunter: watching stranger_de" in e["msg"] for e in entries)
Path("/app/end").touch()
assert p.wait(40) == 0
ok(f"clean end, no errors from the extensions ({len(trouble)} other warnings)")

# Watching stops: the miner ends by itself, and Docker starts it again
p = start(heartbeat() - time.time() + 60)
wait(lambda: Path("/app/ready").exists() and len(state().get("slots", [])) == 2, 60, "not ready for the third time")
Path("/app/broken").touch()
assert p.wait(60) == 0
messages = lambda: [e["msg"] for e in web.get("/api/events").get_json() if str(e["event"]).startswith("HEALTH")]  # noqa: E731
assert len(messages()) == 1 and "restarting itself now" in messages()[0], messages()
p = start(heartbeat() - time.time() + 60)
wait(lambda: len(messages()) == 2, 90, "the end of the problem is not reported")
assert any("Watching works again" in m for m in messages()), messages()
Path("/app/end").touch()
assert p.wait(40) == 0
ok("watching stops: the miner restarts itself and reports that it works again")
print("ALL OK")
