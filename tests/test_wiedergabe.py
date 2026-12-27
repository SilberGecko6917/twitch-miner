"""Offline-Test: Wiedergabe der Videosegmente und Streak-Speicher, ohne Netzwerk."""
import threading
import time

import requests

SCHNELL = 20  # Zeitraffer
start, echt_schlafen = time.time(), time.sleep
sitzungen, abgelaufen, segmente, meldungen = [0], [None], [], []


class Antwort:
    def __init__(self, text="", code=200, daten=None, url=""):
        self.text, self.status_code, self.daten, self.url = text, code, daten, url

    def json(self):
        return self.daten


def get(url, **kw):
    assert kw.get("timeout"), f"ohne Zeitlimit: {url}"
    if "usher" in url:
        sitzungen[0] += 1
        n = sitzungen[0]
        return Antwort("#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=5000\nhttps://v.example.net/%d/high.m3u8\n"
                       "#EXT-X-STREAM-INF:BANDWIDTH=200\nhttps://v.example.net/%d/low.m3u8\n" % (n, n), url=url)
    if "low.m3u8" in url:
        n = url.split("/")[3]
        if abgelaufen[0] == n:
            return Antwort(code=403)
        letzte = 20 + int((time.time() - start) * SCHNELL / 2)
        return Antwort("#EXTM3U\n" + "".join(
            f"#EXTINF:2.0,\nhttps://v.example.net/{n}/seg{i}.ts\n" for i in range(letzte - 15, letzte)), url=url)
    assert "high" not in url, "falsche Qualität"
    return Antwort("")


def post(url, **kw):
    assert kw.get("timeout"), f"ohne Zeitlimit: {url}"
    if "gql" in url:
        return Antwort(daten={"data": {"streamPlaybackAccessToken": {"signature": "s", "value": "v"}}})
    meldungen.append(url)
    return Antwort(code=204)


class Sitzung:
    def get(self, url, **kw):
        return get(url, **kw)

    def head(self, url, **kw):
        assert kw.get("timeout")
        segmente.append(url)
        return Antwort()


requests.get, requests.post, requests.Session = get, post, Sitzung
time.sleep = lambda s: echt_schlafen(s / SCHNELL)

import drops_filter  # noqa: E402,F401
import streak_speicher as speicher  # noqa: E402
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


def kanal(name, stream_id):
    werte = StreamerSettings()
    werte.default()
    werte.chat = ChatPresence.NEVER
    s = Streamer(name, settings=werte)
    s.channel_id, s.stream.broadcast_id = "5", stream_id
    return s


def schauen(sekunden):
    segmente.clear(), meldungen.clear()
    twitch = Twitch("ich", "UA")
    twitch.twitch_login = Login()
    s = kanal("abc", "b1")
    s.is_online, s.online_at = True, 1
    s.stream.spade_url, s.stream.payload = "https://spade", []
    s.stream._Stream__last_update = time.time()
    faden = threading.Thread(target=twitch.send_minute_watched_events,
                             args=([s], [Priority.STREAK, Priority.DROPS, Priority.ORDER]))
    faden.start()
    echt_schlafen(sekunden / SCHNELL)
    twitch.running = False
    faden.join(5)
    echt_schlafen(0.5)


schauen(120)
nummern = sorted(int(u.split("seg")[1][:-3]) for u in segmente)
assert nummern == list(range(nummern[0], nummern[-1] + 1)) and len(nummern) > 50, len(nummern)
print(f"OK jedes Segment genau einmal und lückenlos ({len(nummern)} in 2 Minuten)")
assert sitzungen[0] == 1
print("OK nur eine Wiedergabe-Sitzung in der niedrigsten Qualität")
assert 4 <= len(meldungen) <= 8, len(meldungen)
print(f"OK Meldung für Kanalpunkte etwa alle 20 Sekunden ({len(meldungen)})")


def ablaufen():
    echt_schlafen(60 / SCHNELL)
    abgelaufen[0] = str(sitzungen[0])


threading.Thread(target=ablaufen).start()
schauen(150)
assert sitzungen[0] == 3, sitzungen
print("OK abgelaufene Sitzung wird erneuert")

s = kanal("streak", "b1")
s.set_online()
assert s.stream.watch_streak_missing
s.update_history("WATCH_STREAK", 300)
speicher._erledigt.clear()
speicher._erledigt.update(speicher.mc.read_json(str(speicher.DATEI)))
alt, neu = kanal("streak", "b1"), kanal("streak", "b2")
alt.set_online(), neu.set_online()
assert not alt.stream.watch_streak_missing and neu.stream.watch_streak_missing
print("OK Streak wird nach einem Neustart nicht noch mal gejagt, beim nächsten Stream schon")
print("ALLES OK")
