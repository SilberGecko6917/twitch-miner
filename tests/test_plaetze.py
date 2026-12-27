"""Offline-Test: Plätze. Vergleicht die Auswahl und ihren Grund mit der echten Schleife des Miners."""
import random
import threading
import time

import drops_filter
import hls_playback
import plaetze
import miner_config as mc
from hls_playback import HLSPlayback
from TwitchChannelPointsMiner.classes.Chat import ChatPresence
from TwitchChannelPointsMiner.classes.Settings import Priority, Settings
from TwitchChannelPointsMiner.classes.Twitch import Twitch
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer, StreamerSettings
from TwitchChannelPointsMiner.logger import LoggerSettings

Settings.logger, Settings.enable_analytics = LoggerSettings(), False
echt_schlafen, echte_zeit = time.sleep, time.time
rng = random.Random(7)


def ok(text):
    print("OK", text)


class Miner:
    streamers, priority = [], []


def kanal(name, online=True, stream="s1", punkte=0):
    werte = StreamerSettings()
    werte.default()
    werte.chat = ChatPresence.NEVER
    s = Streamer(name, settings=werte)
    s.is_online, s.online_at, s.channel_points = online, 1, punkte
    s.stream.broadcast_id, s.stream.title = stream, f"Titel {name}"
    s.stream.game, s.stream.viewers_count = {"id": "7", "name": "Spiel", "displayName": "Spiel"}, 42
    s.stream.spade_url, s.stream.payload = "https://spade", []
    s.stream._Stream__last_update = time.time()
    s.stream.watch_streak_missing = False
    return s


# --- Dieselbe Auswahl wie die Schleife in Twitch.py? ----------------------
geschaut = []


def nur_merken(self, streamer):
    geschaut.append(streamer.username)
    return False


original, HLSPlayback.watch = HLSPlayback.watch, nur_merken
regeln = [Priority.STREAK, Priority.DROPS, Priority.ORDER, Priority.SUBSCRIBED, Priority.POINTS_ASCENDING, Priority.POINTS_DESCENDING]
gruende = set()
for runde in range(400):
    drops_filter._mit_drops.clear()
    drops_filter._reihenfolge.clear()
    drops_filter._aktionen.clear()
    hls_playback._trouble.clear()
    streamers = [kanal(f"k{i}", online=rng.random() < .6, punkte=rng.randrange(1000)) for i in range(rng.randrange(0, 9))]
    for s in streamers:
        s.stream.watch_streak_missing = rng.random() < .4
        s.stream.minute_watched = rng.choice([0, 3, 8])
        s.offline_at = rng.choice([0, time.time() - 600, time.time() - 7200])
        s.online_at = rng.choice([0, 1, time.time() - 5])
        s.stream.campaigns_ids = ["c"] if rng.random() < .3 else []
        s.activeMultipliers = [{"factor": rng.random()}] if rng.random() < .3 else None
        if rng.random() < .15:  # Wiedergabe verweigert, der Kanal setzt aus
            hls_playback._trouble[s.username] = {"stream": "s1", "since": 0, "last": 0, "until": time.time() + 900}
    reihe = rng.sample(regeln, rng.randrange(1, 5))
    erwartet = plaetze.auswahl(streamers, reihe)
    twitch = Twitch("ich", "UA")
    geschaut.clear()

    def pause(sekunden):
        if len(geschaut) >= len(erwartet) or not erwartet:
            twitch.running = False

    time.sleep = pause
    faden = threading.Thread(target=twitch.send_minute_watched_events, args=(streamers, reihe))
    faden.start()
    faden.join(5)
    time.sleep = echt_schlafen
    assert not faden.is_alive()
    assert sorted(geschaut) == sorted(streamers[i].username for i in erwartet), (reihe, geschaut, erwartet)
    gruende |= set(erwartet.values())
assert gruende == {"streak", "drops", "order", "subscribed", "points"}
ok("400 Zufallslagen: gleiche Auswahl wie die echte Schleife, alle Gründe kommen vor")
HLSPlayback.watch = original
hls_playback._trouble.clear()

# --- Einträge fürs Panel --------------------------------------------------
UHR = [echte_zeit()]
for modul in (plaetze, drops_filter):
    modul.time = type("Uhr", (), {"time": staticmethod(lambda: UHR[0])})
klappt = [True]
plaetze._watch = lambda self, s: klappt[0]
hls = HLSPlayback(None)
drops_filter._mit_drops.clear(), drops_filter._reihenfolge.clear(), drops_filter._aktionen.clear()
a, b, c = kanal("a"), kanal("b"), kanal("c")
a.stream.watch_streak_missing = True
m = Miner()
m.streamers, m.priority = [a, b, c], [Priority.STREAK, Priority.DROPS, Priority.ORDER]
plaetze.verbinden(m)
assert plaetze.slots() == []


def schauen(*kanaele, minuten):
    for _ in range(int(minuten * 3)):
        UHR[0] += 20
        for s in kanaele:
            if hls.watch(s):
                s.stream.minute_watched += 1 / 3


start = UHR[0]
schauen(a, b, minuten=5)
p = plaetze.slots()
assert [x["name"] for x in p] == ["a", "b"] and [x["reason"] for x in p] == ["streak", "order"], p
assert set(p[0]) == {"name", "title", "game", "viewers", "since", "minutes", "reason", "next_bonus_at", "drop"}
assert p[0]["title"] == "Titel a" and p[0]["game"] == "Spiel" and p[0]["viewers"] == 42
assert abs(p[0]["minutes"] - 5) < .5 and abs(p[0]["since"] - start) <= 20 and p[0]["next_bonus_at"] is None and p[0]["drop"] is None
ok("zwei Plätze mit Grund, Minuten und Beginn")

a.update_history("CLAIM", 50)
p = plaetze.slots()
assert abs(p[0]["next_bonus_at"] - (UHR[0] + 900)) < 1 and p[1]["next_bonus_at"] is None
ok("nächster Bonus 15 Minuten nach dem letzten")

a.stream.watch_streak_missing = False
schauen(b, c, minuten=0.7)
assert {x["name"] for x in plaetze.slots()} == {"b", "c"}
UHR[0] += 10
schauen(b, minuten=1.4)
assert [x["name"] for x in plaetze.slots()] == ["b"]
ok("nicht mehr geschaute Kanäle verschwinden nach einer Minute, nie mehr als zwei")
b.is_online = False
assert plaetze.slots() == []
b.is_online = True
klappt[0] = False
schauen(b, minuten=2)
assert plaetze.slots() == []
klappt[0] = True
ok("offline oder ohne Verbindung: kein Platz")

aktion = {"id": "c1", "name": "Aktion", "game": {"id": "7", "displayName": "Spiel"}, "timeBasedDrops": [
    {"id": f"d{n}", "name": f"Drop {n}", "startAt": "2020-01-01T00:00:00Z", "endAt": "2099-01-01T00:00:00Z", "requiredMinutesWatched": n,
     "requiredSubs": 0, "self": {"currentMinutesWatched": 0, "isClaimed": n == 30, "hasPreconditionsMet": True}} for n in (240, 30, 60)]}
drops_filter._aktionen["c"], drops_filter._antwort["c"], c.stream.campaigns_ids = [aktion], UHR[0], ["c1"]
schauen(c, b, minuten=1)
p = {x["name"]: x for x in plaetze.slots()}
assert p["c"]["reason"] == "drops" and p["c"]["drop"] == {"campaign": "Aktion", "name": "Drop 60", "required": 60, "minutes": None}, p
assert p["b"]["drop"] is None and p["b"]["reason"] == "order"
ok("Drop am Platz: der nächste offene, unsichtbarer Fortschritt ist null")

# --- Neustart -------------------------------------------------------------
a.stream.watch_streak_missing = True
schauen(a, minuten=1)
vorher = plaetze.slots()[0] if plaetze.slots()[0]["name"] == "a" else plaetze.slots()[1]
plaetze.sichern(sofort=True)
plaetze._laufend.clear()
plaetze._stand.clear()
plaetze._stand.update(plaetze._laden())
UHR[0] += 240
neu = kanal("a")
neu.stream.watch_streak_missing = True
m.streamers = [neu]
schauen(neu, minuten=2)
p = plaetze.slots()[0]
assert p["since"] == vorher["since"] and abs(p["minutes"] - vorher["minutes"] - 2) < .5, (p, vorher)
assert p["next_bonus_at"] is not None
ok("nach einem Neustart zählen Minuten, Beginn und Bonus weiter")
neu.stream.broadcast_id, neu.stream.minute_watched = "s2", 0
schauen(neu, minuten=1)
assert plaetze.slots()[0]["minutes"] < 1.5 and plaetze.slots()[0]["since"] > p["since"]
ok("neuer Stream: Minuten beginnen neu")
UHR[0] += 4 * 86400
plaetze.DATEI.write_text(plaetze.DATEI.read_text())
assert plaetze._laden() == {}
mc.write_json(str(plaetze.DATEI), ["kaputt"])
assert plaetze._laden() == {}
ok("alte und unbrauchbare Einträge werden vergessen")
print("ALLES OK")
