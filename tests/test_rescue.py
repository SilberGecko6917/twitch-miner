"""Offline test: streak rescue. Making up for missed streams with clips and videos, and when to leave it."""
import json
import logging
from base64 import b64decode
from types import SimpleNamespace

import run
import slots
import streak_counts as counts
import streak_rescue as rescue
import miner_config as mc
from TwitchChannelPointsMiner.classes.Settings import Settings
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer
from TwitchChannelPointsMiner.logger import LoggerSettings

Settings.logger, Settings.enable_analytics = LoggerSettings(), False
START = 1798400000
CLOCK, HOUR = [START], 3600
clock = SimpleNamespace(time=lambda: CLOCK[0], sleep=lambda s: CLOCK.__setitem__(0, CLOCK[0] + s))
counts.time = rescue.time = clock
lines = []
handler = logging.Handler()
handler.emit = lambda record: lines.append(record.getMessage())
rescue.logger.addHandler(handler)
rescue.logger.setLevel(logging.INFO)


def ok(text):
    print("OK", text)


class Twitch:
    """Counts a clip or five minutes of a video of the missed stream, like Twitch does."""
    login_problem, user_agent = None, "agent"
    twitch_login = SimpleNamespace(get_user_id=lambda: 99)

    def __init__(self):
        self.missed, self.count, self.clips, self.videos = {}, 14, {}, {}
        self.counts_clips = self.counts_videos = self.answers = True
        self.sent, self.minutes, self.asked = [], 0, []

    def post_gql_request(self, data):
        kind, v = data["operationName"], data["variables"]
        self.asked.append(kind)
        assert len(data["extensions"]["persistedQuery"]["sha256Hash"]) == 64
        if kind == "RewardList":
            missed = self.missed.get(v["channelID"])
            return {"data": {"channel": {"self": {"watchStreakMilestone": {
                "watchStreakMilestone": {"value": str(self.count)}, "state": "ACTIVE", "watchStreakCopoBonus": 450,
                "missedStreams": [{"broadcastIdentifiers": [{"id": i}]} for i in missed] if missed else None,
                "expiresAt": "2026-12-28T19:33:20Z" if missed else None}}}}}  # START + 24 hours
        if not self.answers:
            return {}
        if kind == "ClipsCards__User":
            nodes = self.clips.get(v["criteria"]["filter"], [])
            page = int(v["cursor"] or 0)
            return self.page("clips", nodes[page:page + 1], page + 1 < len(nodes), str(page + 1))
        assert kind == "FilterableVideoTower_Videos" and v["broadcastType"] == "ARCHIVE"
        return self.page("videos", self.videos.get(v["channelOwnerLogin"], []), False, "")

    @staticmethod
    def page(part, nodes, more, cursor):
        return {"data": {"user": {part: {"edges": [{"cursor": cursor, "node": n} for n in nodes], "pageInfo": {"hasNextPage": more}}}}}

    def post(self, url, data=None, headers=None, **_):
        assert url == rescue.SPADE and headers == {"User-Agent": "agent"}
        [event] = json.loads(b64decode(data["data"]))
        p = event["properties"]
        assert p["user_id"] == 99 and p["live"] is False
        self.sent.append(event["event"])
        if event["event"] == "n_second_play" and self.counts_clips:
            self.credit(p["channel_id"], p["vod_id"])
        if event["event"] == "minute-watched":
            self.minutes += 1
            if self.minutes >= 5 and self.counts_videos:
                self.credit(p["channel_id"], p["vod_id"])
        return SimpleNamespace(status_code=204)

    def credit(self, channel, vod):
        stream = vod.split("-")[1]
        self.missed[channel] = [i for i in self.missed.get(channel, []) if i != stream]


def node(kind, stream):
    return {"id": f"{kind}-{stream}", "slug": "s", "url": "https://clips.twitch.tv/s", "broadcastIdentifier": {"id": stream}}


def channel(name, online=False, guest=False, **settings):
    s = Streamer(name, settings=run.streamer_settings({**mc.DEFAULTS["defaults"], "chat": "NEVER", **settings}))
    s.channel_id, s.is_online, s.guest = name, online, guest
    return s


def world(*streamers, **missed):
    """A fresh Twitch, and the counts already know what was missed."""
    CLOCK[0] = START
    twitch = Twitch()
    twitch.missed = {k: list(v) for k, v in missed.items()}
    run.state.miner = miner = SimpleNamespace(streamers=list(streamers), twitch=twitch, running=True)
    rescue.requests = SimpleNamespace(post=twitch.post, RequestException=OSError)
    counts._counts.clear()
    keeper = counts.StreakCounts(run)
    for s in streamers:
        keeper.refresh(twitch, s)
    twitch.asked.clear()
    lines.clear()
    return miner, twitch, rescue.StreakRescue(run, keeper)


def work(rescuer, miner, rounds=1):
    for _ in range(rounds):
        s = rescuer.next(miner)
        if s:
            rescuer.rescue(miner.twitch, s)
        CLOCK[0] += rescue.PAUSE


run.retired = lambda name: name == "gone"
taken = []
slots.slots = lambda: taken

miner, twitch, r = world(channel("a"), channel("b"), a=["s1"])
twitch.clips = {"LAST_DAY": [node("clip", "other"), node("clip", "s1")]}
work(r, miner, 3)
assert twitch.sent == ["video-play", "n_second_play"] and twitch.missed["a"] == [] and counts.get("a")["missed"] is None
assert lines == ["Streak of a saved, the missed stream was made up for with a clip"], lines
ok("a clip of exactly the missed stream is played for five seconds, also from the second page")

miner, twitch, r = world(channel("a"), a=["s1", "s2"])
twitch.clips = {"LAST_WEEK": [node("clip", "s2")]}
twitch.videos = {"a": [node("video", "s9"), node("video", "s1")]}
work(r, miner)
assert twitch.sent.count("minute-watched") == 5 and twitch.missed["a"] == [] and len(lines) == 2 and "video" in lines[0] and "clip" in lines[1], (twitch.sent, lines)
ok("several missed streams: the video where there is no clip, clips of the week")

miner, twitch, r = world(channel("off", watch_streak=False), channel("guest", guest=True), channel("gone"), channel("live", online=True), channel("fine"),
                         off=["1"], guest=["2"], gone=["3"], live=["4"])
assert r.next(miner) is None
CLOCK[0] += 22 * HOUR + 60
assert r.next(miner).username == "live"
CLOCK[0] += 2 * HOUR
assert r.next(miner) is None
ok("switched off, guests, removed channels, live channels until shortly before the end, and nothing after it")

miner, twitch, r = world(channel("a"), a=["s1"])
work(r, miner, 59)
assert len(lines) == 1 and "no clip or video" in lines[0] and twitch.sent == [] and twitch.asked.count("RewardList") == 1, (lines, twitch.asked)
work(r, miner, 5)
assert twitch.asked.count("RewardList") == 2 and len(lines) == 1
twitch.clips = {"LAST_DAY": [node("clip", "s1")]}
work(r, miner, 62)
assert len(lines) == 2 and "saved" in lines[1], lines
ok("no clip yet: looks again every hour, says so once, and takes the one that turns up")

miner, twitch, r = world(channel("a"), a=["s1"])
twitch.videos, twitch.counts_videos = {"a": [node("video", "s1")]}, False
taken.append({"name": "x", "reason": "drops", "drop": None})
work(r, miner, 70)
assert twitch.sent == [], "the drop goes first"
taken.clear()
work(r, miner, 600)
assert twitch.sent == ["minute-watched"] * rescue.VIDEO_MINUTES * rescue.ATTEMPTS and len(lines) == 1 and "does not count" in lines[0], (len(twitch.sent), lines)
ok("a video waits for a drop, and after three attempts that Twitch does not count it is over")

miner, twitch, r = world(channel("a"), a=["s1"])
twitch.answers = False
work(r, miner, 130)
assert len(lines) == 1 and "does not answer" in lines[0] and twitch.sent == []
ok("no answer from Twitch: reported once, nothing is played")

miner, twitch, r = world(channel("a"), a=["s1"])
twitch.clips, twitch.count = {"LAST_DAY": [node("clip", "s1")]}, 14
play = twitch.credit
twitch.credit = lambda *args: (play(*args), setattr(twitch, "count", 0))
work(r, miner)
assert not any("saved" in line for line in lines), lines
ok("a streak that ended in the meantime does not count as saved")
print("ALL OK")
