"""Offline test: streak counts. Reading Twitch's answer, asking gently, surviving restarts."""
import json
import time
from types import SimpleNamespace

import run
import streak_counts as counts
import miner_config as mc
from TwitchChannelPointsMiner.classes.Settings import Settings
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer
from TwitchChannelPointsMiner.logger import LoggerSettings

Settings.logger, Settings.enable_analytics = LoggerSettings(), False
CLOCK = [time.time()]
counts.time = SimpleNamespace(time=lambda: CLOCK[0], sleep=time.sleep)


def ok(text):
    print("OK", text)


def answer(value="58", state="ACTIVE", bonus=450, missed=None, expires=None):
    return {"data": {"channel": {"self": {"watchStreakMilestone": {
        "watchStreakMilestone": {"value": value, "category": "WATCH_STREAK", "achievementTimestamp": "2026-12-26T14:08:16Z", "shareStatus": "x"},
        "watchStreakThreshold": 60, "watchStreakCopoBonus": bonus, "state": state, "missedStreams": missed, "expiresAt": expires}}}}}


assert counts.parse(answer()) == {"count": 58, "state": "ACTIVE", "bonus": 450, "missed": None, "missed_streams": [], "expires_at": None}
assert counts.parse(answer("0", "NONE", None)) == {"count": 0, "state": "NONE", "bonus": None, "missed": None, "missed_streams": [], "expires_at": None}
assert counts.parse(answer("14", missed=1, expires="2026-12-27T20:00:00.123456789Z")) == {"count": 14, "state": "ACTIVE", "bonus": 450, "missed": 1, "missed_streams": [], "expires_at": 1798401600}
parsed = counts.parse(answer("14", missed=[{"broadcastIdentifiers": [{"id": "a"}, {"id": "b"}]}, {"broadcastIdentifiers": None}]))
assert parsed["missed"] == 2 and parsed["missed_streams"] == [["a", "b"]]
assert counts.parse({"data": {"channel": {"self": {"watchStreakMilestone": None}}}})["count"] == 0
for nothing in ({}, None, {"errors": [{"message": "PersistedQueryNotFound"}]}, {"data": None}, {"data": {"channel": None}}, {"data": {"channel": {"self": None}}}, {"error": "Unauthorized"}):
    assert counts.parse(nothing) is None, nothing
ok("Twitch's answer: streak, none, in danger, and nothing usable")

asked, down = [], [False]


class Twitch:
    login_problem = None

    def post_gql_request(self, data):
        assert data["operationName"] == "RewardList" and data["variables"]["shouldIncludeAllSuspendedStreaks"] is False and len(data["extensions"]["persistedQuery"]["sha256Hash"]) == 64
        asked.append(data["variables"]["channelID"])
        return {} if down[0] else answer(str(len(asked)))


def channel(name, online=False, guest=False):
    s = Streamer(name, settings=run.streamer_settings({**mc.DEFAULTS["defaults"], "chat": "NEVER"}))
    s.channel_id, s.is_online, s.guest = name, online, guest
    return s


names = [f"c{i}" for i in range(20)]
streamers = [channel(n, online=n in ("c5", "c12")) for n in names] + [channel("visitor", True, guest=True), channel("gone")]
run.retired = lambda name: name == "gone"
settings = mc.validate({"username": "me", "streamers": [{"username": "c12"}, {"username": "c17"}]})[0]
run.state.applier = SimpleNamespace(active=settings)
run.state.miner = miner = SimpleNamespace(streamers=streamers, twitch=Twitch(), running=True)
keeper = counts.StreakCounts(run)


def rounds(number, seconds=counts.SPACING):
    for _ in range(number):
        CLOCK[0] += seconds
        s = keeper.next(miner)
        if s is not None:
            keeper.refresh(miner.twitch, s)


assert counts.get("c1") is None
rounds(25)
assert asked[:3] == ["c12", "c5", "c17"] and sorted(asked) == sorted(names), asked
assert counts.get("c12") == {"count": 1, "state": "ACTIVE", "bonus": 450, "missed": None, "expires_at": None}
ok("live channels and favorites first, one at a time, no guests and no retired channels")

asked.clear()
rounds(30, 600)  # five hours
assert asked == []
rounds(28, 600)
assert sorted(asked) == sorted(names)
ok("every channel at most every six hours")

asked.clear()
streamers[3].update_history("WATCH_STREAK", 450)
rounds(3)
assert asked == [], "Twitch needs a moment"
rounds(10)
assert asked == ["c3"]
streamers[5].set_offline()
streamers[6].set_offline()  # was offline already
rounds(12)
assert asked == ["c3", "c5"], asked
ok("again shortly after a streak was earned and after a stream ended")

asked.clear()
down[0] = True
CLOCK[0] += 7 * 3600
before = counts.get("c1")
rounds(25)
assert len(asked) == 20 and counts.get("c1") == before, "the old numbers stay, nobody is asked twice in a row"
rounds(200, 10)
assert len(asked) <= 40
down[0] = False
ok("no answer from Twitch: the last values stay, the next attempt comes half an hour later")

rows = {r["name"]: r["streak"] for r in run.State._streamers(SimpleNamespace(miner=SimpleNamespace(streamers=streamers[:2], original_streamers=[0, 0]), _gained=lambda *_: 0))}
assert rows["c1"] == counts.get("c1") and rows["c1"]["count"] > 0
stored = json.loads(counts.FILE.read_text())
assert counts._load() == stored and stored["c1"]["count"] == counts.get("c1")["count"]
counts.FILE.write_text('["nonsense"]')
assert counts._load() == {}
ok("in the state of every channel, kept across a restart")
print("ALL OK")
