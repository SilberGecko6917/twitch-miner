"""Offline test: slots. Compares the selection and its reason with the real loop of the miner."""
import json
import random
import threading
import time

import drops_filter
import hls_playback
import slots
import miner_config as mc
import streak_counts
from hls_playback import HLSPlayback
from TwitchChannelPointsMiner.classes.Chat import ChatPresence
from TwitchChannelPointsMiner.classes.Settings import Priority, Settings
from TwitchChannelPointsMiner.classes.Twitch import Twitch
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer, StreamerSettings
from TwitchChannelPointsMiner.logger import LoggerSettings

Settings.logger, Settings.enable_analytics = LoggerSettings(), False
real_sleep, real_time = time.sleep, time.time
rng = random.Random(7)


def ok(text):
    print("OK", text)


class Miner:
    streamers, priority = [], []


def channel(name, online=True, stream="s1", points=0):
    values = StreamerSettings()
    values.default()
    values.chat = ChatPresence.NEVER
    s = Streamer(name, settings=values)
    s.is_online, s.online_at, s.channel_points = online, 1, points
    s.stream.broadcast_id, s.stream.title = stream, f"Title {name}"
    s.stream.game, s.stream.viewers_count = {"id": "7", "name": "Game", "displayName": "Game"}, 42
    s.stream.spade_url, s.stream.payload = "https://spade", []
    s.stream._Stream__last_update = time.time()
    s.stream.watch_streak_missing = False
    return s


# --- The same choice as the loop in Twitch.py? ----------------------------
watched = []


def only_note(self, streamer):
    watched.append(streamer.username)
    return False


original, HLSPlayback.watch = HLSPlayback.watch, only_note
rules = [Priority.STREAK, Priority.DROPS, Priority.ORDER, Priority.SUBSCRIBED, Priority.POINTS_ASCENDING, Priority.POINTS_DESCENDING]
reasons, guests_on, guests_off = set(), 0, 0
for number in range(600):
    drops_filter._with_drops.clear()
    drops_filter._order.clear()
    drops_filter._campaigns.clear()
    hls_playback._trouble.clear()
    streamers = [channel(f"k{i}", online=rng.random() < .6, points=rng.randrange(1000)) for i in range(rng.randrange(0, 9))]
    for s in streamers:
        s.stream.watch_streak_missing = rng.random() < .4
        s.stream.minute_watched = rng.choice([0, 3, 8])
        s.offline_at = rng.choice([0, time.time() - 600, time.time() - 7200])
        s.online_at = rng.choice([0, 1, time.time() - 5])
        s.stream.campaigns_ids = ["c"] if rng.random() < .3 else []
        s.activeMultipliers = [{"factor": rng.random()}] if rng.random() < .3 else None
        streak_counts._counts[s.username] = rng.choice([{}, {"count": rng.randrange(3), "missed": rng.choice([None, 0, 1]),
                                                             "expires_at": rng.choice([None, time.time() + rng.randrange(-9, 90) * 60])}])
        if rng.random() < .15:  # playback refused, the channel sits out
            hls_playback._trouble[s.username] = {"stream": "s1", "since": 0, "last": 0, "until": time.time() + 900}
    if streamers and rng.random() < .5:  # the last one is a guest of the drop hunter
        guest = streamers[-1]
        guest.guest, guest.stream.watch_streak_missing = True, False
        drops_filter.hunter = lambda s, guest=guest: s is guest
    else:
        guest = drops_filter.hunter = None
    order = rng.sample(rules, rng.randrange(1, 5))
    expected = slots.selection(streamers, order)
    twitch = Twitch("me", "UA")
    watched.clear()

    def pause(seconds):
        if len(watched) >= len(expected) or not expected:
            twitch.running = False

    time.sleep = pause
    thread = threading.Thread(target=twitch.send_minute_watched_events, args=(streamers, order))
    thread.start()
    thread.join(5)
    time.sleep = real_sleep
    assert not thread.is_alive()
    assert sorted(watched) == sorted(streamers[i].username for i in expected), (order, watched, expected)
    reasons |= set(expected.values())
    if guest is not None and guest.is_online:
        chosen = {streamers[i] is guest: reason for i, reason in expected.items()}
        assert chosen.get(True, "drops") == "drops", "a guest only gets in through the rule DROPS"
        guests_on, guests_off = guests_on + (True in chosen), guests_off + (True not in chosen)
assert reasons == {"streak", "drops", "order", "subscribed", "points"} and guests_on > 10 and guests_off > 10
drops_filter.hunter = None
ok("600 random situations: same choice as the real loop, all reasons occur, guests only through the rule DROPS")
HLSPlayback.watch = original
hls_playback._trouble.clear()

streak_counts._counts.clear()

# --- Streaks at risk ------------------------------------------------------
drops_filter._with_drops.clear(), drops_filter._campaigns.clear()
later = time.time()
streaks = {"unknown": None, "safe": {"count": 90}, "missed": {"count": 3, "missed": 1}, "longer": {"count": 8, "missed": 1}, "late": {"count": 50, "missed": 1, "expires_at": later + 7200},
           "soon": {"count": 2, "expires_at": later + 600}, "tie": {"count": 9, "expires_at": later + 600}, "lost": {"count": 5, "missed": 2, "expires_at": later - 60}, "none": {"count": 0, "missed": 1}}
streak_counts._counts.update({n: s for n, s in streaks.items() if s})
row = [channel(n) for n in streaks]
for s in row:
    s.stream.watch_streak_missing = True
names = lambda positions: [row[i].username for i in positions]
assert names(slots.streak_order(row, range(len(row)))) == ["tie", "soon", "late", "longer", "missed", "unknown", "safe", "lost", "none"]
assert names(slots.selection(row, [Priority.STREAK])) == ["tie", "soon"]
streak_counts._counts.clear()
assert names(slots.streak_order(row, range(len(row)))) == list(streaks), "nothing known: the order of the list"
ok("streaks about to be lost come first, then those with a missed stream, everything else in the order of the list")

# --- Rows for the panel ---------------------------------------------------
CLOCK = [real_time()]
for module in (slots, drops_filter):
    module.time = type("Clock", (), {"time": staticmethod(lambda: CLOCK[0])})
works = [True]
slots._watch = lambda self, s: works[0]
hls = HLSPlayback(None)
drops_filter._with_drops.clear(), drops_filter._order.clear(), drops_filter._campaigns.clear()
a, b, c = channel("a"), channel("b"), channel("c")
a.stream.watch_streak_missing = True
m = Miner()
m.streamers, m.priority = [a, b, c], [Priority.STREAK, Priority.DROPS, Priority.ORDER]
slots.connect(m)
assert slots.slots() == []


def watch(*channels, minutes):
    for _ in range(int(minutes * 3)):
        CLOCK[0] += 20
        for s in channels:
            if hls.watch(s):
                s.stream.minute_watched += 1 / 3


start = CLOCK[0]
watch(a, b, minutes=5)
p = slots.slots()
assert [x["name"] for x in p] == ["a", "b"] and [x["reason"] for x in p] == ["streak", "order"], p
assert set(p[0]) == {"name", "title", "game", "viewers", "since", "minutes", "reason", "guest", "next_bonus_at", "drop"}
assert p[0]["title"] == "Title a" and p[0]["game"] == "Game" and p[0]["viewers"] == 42 and p[0]["guest"] is False
assert abs(p[0]["minutes"] - 5) < .5 and abs(p[0]["since"] - start) <= 20 and p[0]["next_bonus_at"] is None and p[0]["drop"] is None
ok("two slots with reason, minutes and start")

a.update_history("CLAIM", 50)
p = slots.slots()
assert abs(p[0]["next_bonus_at"] - (CLOCK[0] + 900)) < 1 and p[1]["next_bonus_at"] is None
ok("next bonus 15 minutes after the last one")

a.stream.watch_streak_missing = False
watch(b, c, minutes=0.7)
assert {x["name"] for x in slots.slots()} == {"b", "c"}
CLOCK[0] += 10
watch(b, minutes=1.4)
assert [x["name"] for x in slots.slots()] == ["b"]
ok("channels that are no longer watched disappear after a minute, never more than two")
b.is_online = False
assert slots.slots() == []
b.is_online = True
works[0] = False
watch(b, minutes=2)
assert slots.slots() == []
works[0] = True
ok("offline or without a connection: no slot")

campaign = {"id": "c1", "name": "Campaign", "game": {"id": "7", "displayName": "Game"}, "timeBasedDrops": [
    {"id": f"d{n}", "name": f"Drop {n}", "startAt": "2020-01-01T00:00:00Z", "endAt": "2099-01-01T00:00:00Z", "requiredMinutesWatched": n,
     "requiredSubs": 0, "self": {"currentMinutesWatched": 0, "isClaimed": n == 30, "hasPreconditionsMet": True}} for n in (240, 30, 60)]}
drops_filter._campaigns["c"], drops_filter._answered["c"], c.stream.campaigns_ids = [campaign], CLOCK[0], ["c1"]
watch(c, b, minutes=1)
p = {x["name"]: x for x in slots.slots()}
assert p["c"]["reason"] == "drops" and p["c"]["drop"] == {"campaign": "Campaign", "name": "Drop 60", "required": 60, "minutes": None}, p
assert p["b"]["drop"] is None and p["b"]["reason"] == "order"
ok("drop in the slot: the next open one, invisible progress is null")

# --- Restart --------------------------------------------------------------
a.stream.watch_streak_missing = True
watch(a, minutes=1)
before = next(x for x in slots.slots() if x["name"] == "a")
slots.save(now=True)


def reload(old=False):
    if old:  # the way the file looked until December 2026
        names = {v: k for k, v in slots.OLD_FIELDS.items()}
        slots.FILE.write_text(json.dumps({n: {names.get(k, k): v for k, v in e.items()} for n, e in slots._entries.items()}))
    slots._watched.clear()
    slots._entries.clear()
    slots._entries.update(slots._load())


for old in (False, True):
    reload(old)
    CLOCK[0] += 200
    new = channel("a")
    new.stream.watch_streak_missing = True
    m.streamers = [new]
    watch(new, minutes=2)
    p = slots.slots()[0]
    assert p["since"] == before["since"] and abs(p["minutes"] - before["minutes"] - 2) < .7, (old, p, before)
    before = p
    slots.save(now=True)
assert slots._entries["a"]["bonus"]
ok("minutes, start and bonus go on after a restart, also with a file from an older version")
new.stream.broadcast_id, new.stream.minute_watched = "s2", 0
watch(new, minutes=1)
assert slots.slots()[0]["minutes"] < 1.5 and slots.slots()[0]["since"] > p["since"]
ok("new stream: the minutes start over")
CLOCK[0] += 4 * 86400
assert slots._load() == {}
mc.write_json(str(slots.FILE), ["broken"])
assert slots._load() == {}
ok("old and unusable entries are forgotten")
print("ALL OK")
