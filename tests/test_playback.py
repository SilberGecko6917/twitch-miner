"""Offline test: playback of the video segments and the streak store, without a network."""
import threading
import time

import requests

SPEED = 20  # time lapse
start, real_sleep = time.time(), time.sleep
sessions, expired, segments, reports = [0], [None], [], []


class Answer:
    def __init__(self, text="", code=200, data=None, url=""):
        self.text, self.status_code, self.data, self.url = text, code, data, url

    def json(self):
        return self.data


def get(url, **kw):
    assert kw.get("timeout"), f"without a timeout: {url}"
    if "usher" in url:
        sessions[0] += 1
        n = sessions[0]
        return Answer("#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=5000\nhttps://v.example.net/%d/high.m3u8\n"
                       "#EXT-X-STREAM-INF:BANDWIDTH=200\nhttps://v.example.net/%d/low.m3u8\n" % (n, n), url=url)
    if "low.m3u8" in url:
        n = url.split("/")[3]
        if expired[0] == n:
            return Answer(code=403)
        last = 20 + int((time.time() - start) * SPEED / 2)
        return Answer("#EXTM3U\n" + "".join(
            f"#EXTINF:2.0,\nhttps://v.example.net/{n}/seg{i}.ts\n" for i in range(last - 15, last)), url=url)
    assert "high" not in url, "wrong quality"
    return Answer("")


def post(url, **kw):
    assert kw.get("timeout"), f"without a timeout: {url}"
    if "gql" in url:
        return Answer(data={"data": {"streamPlaybackAccessToken": {"signature": "s", "value": "v"}}})
    reports.append(url)
    return Answer(code=204)


class Session:
    def get(self, url, **kw):
        return get(url, **kw)

    def head(self, url, **kw):
        assert kw.get("timeout")
        segments.append(url)
        return Answer()


requests.get, requests.post, requests.Session = get, post, Session
time.sleep = lambda s: real_sleep(s / SPEED)

import drops_filter  # noqa: E402,F401
import streak_store as store  # noqa: E402
from TwitchChannelPointsMiner.classes.Settings import Priority, Settings  # noqa: E402
from TwitchChannelPointsMiner.classes.Twitch import Twitch  # noqa: E402
from TwitchChannelPointsMiner.classes.Chat import ChatPresence  # noqa: E402
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer, StreamerSettings  # noqa: E402
from TwitchChannelPointsMiner.logger import LoggerSettings  # noqa: E402

Settings.logger, Settings.enable_analytics = LoggerSettings(), False


class Login:
    def get_auth_token(self):
        return "x"

    def get_user_id(self):
        return "1"


def channel(name, stream_id):
    values = StreamerSettings()
    values.default()
    values.chat = ChatPresence.NEVER
    s = Streamer(name, settings=values)
    s.channel_id, s.stream.broadcast_id = "5", stream_id
    return s


def watch(seconds):
    segments.clear(), reports.clear()
    twitch = Twitch("ich", "UA")
    twitch.twitch_login = Login()
    s = channel("abc", "b1")
    s.is_online, s.online_at = True, 1
    s.stream.spade_url, s.stream.payload = "https://spade", []
    s.stream._Stream__last_update = time.time()
    thread = threading.Thread(target=twitch.send_minute_watched_events,
                             args=([s], [Priority.STREAK, Priority.DROPS, Priority.ORDER]))
    thread.start()
    real_sleep(seconds / SPEED)
    twitch.running = False
    thread.join(5)
    real_sleep(0.5)


watch(120)
numbers = sorted(int(u.split("seg")[1][:-3]) for u in segments)
assert numbers == list(range(numbers[0], numbers[-1] + 1)) and len(numbers) > 50, len(numbers)
print(f"OK every segment exactly once and without gaps ({len(numbers)} in 2 minutes)")
assert sessions[0] == 1
print("OK only one playback session in the lowest quality")
assert 4 <= len(reports) <= 8, len(reports)
print(f"OK report for channel points about every 20 seconds ({len(reports)})")


def expire():
    real_sleep(60 / SPEED)
    expired[0] = str(sessions[0])


threading.Thread(target=expire).start()
watch(150)
assert sessions[0] == 3, sessions
print("OK an expired session is renewed")

s = channel("streak", "b1")
s.set_online()
assert s.stream.watch_streak_missing
s.update_history("WATCH_STREAK", 300)
store._done.clear()
store._done.update(store.mc.read_json(str(store.FILE)))
old, new = channel("streak", "b1"), channel("streak", "b2")
old.set_online(), new.set_online()
assert not old.stream.watch_streak_missing and new.stream.watch_streak_missing
print("OK a streak is not chased again after a restart, but with the next stream")
print("ALL OK")
