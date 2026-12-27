"""Offline-Test: Drops-Filter (Spiel, Geduld) und Drops-Stand (drops.json, Meldungen)."""
import logging
import time
from types import SimpleNamespace

import run
import bilder
import drops_filter as df
import drops_stand
import miner_config as mc
from TwitchChannelPointsMiner.classes.Chat import ChatPresence
from TwitchChannelPointsMiner.classes.Settings import Settings
from TwitchChannelPointsMiner.classes.Twitch import Twitch
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer, StreamerSettings
from TwitchChannelPointsMiner.logger import LoggerSettings

Settings.logger, Settings.enable_analytics = LoggerSettings(), False
UHR = [time.time()]
df.time = drops_stand.time = SimpleNamespace(time=lambda: UHR[0], sleep=time.sleep)
meldungen = []


class Fang(logging.Handler):
    def emit(self, record):
        meldungen.append((record.levelname, str(getattr(record, "event", None)), record.getMessage()))


logging.getLogger().addHandler(Fang())
logging.getLogger().setLevel(logging.INFO)
logging.lastResort = None


def ok(text):
    print("OK", text)


def drop(minuten, stand=0, abgeholt=False, bereit=True, abos=0, ende="2099-01-01T00:00:00Z", nummer=None):
    return {"id": f"d{nummer or minuten}", "name": f"Drop {minuten}", "startAt": "2020-01-01T00:00:00.123456789Z", "endAt": ende,
            "requiredMinutesWatched": minuten, "requiredSubs": abos,
            "benefitEdges": [{"benefit": {"name": f"Hut {minuten}", "imageAssetURL": f"https://static-cdn.jtvnw.net/drops/{minuten}.png"}}],
            "self": {"currentMinutesWatched": stand, "isClaimed": abgeholt, "hasPreconditionsMet": bereit}}


def aktion(name, *drops, spiel=("7", "Nebelwald")):
    return {"id": name, "name": name, "game": spiel and {"id": spiel[0], "displayName": spiel[1]}, "timeBasedDrops": list(drops)}


def kanal(name, spiel=("7", "Nebelwald")):
    werte = StreamerSettings()
    werte.default()
    werte.chat = ChatPresence.NEVER
    s = Streamer(name, settings=werte)
    s.is_online, s.online_at = True, 1
    s.stream.game = {"id": spiel[0], "name": spiel[1], "displayName": spiel[1]} if spiel else {}
    return s


antworten, fragen = {}, []


class Netz:
    """Beantwortet die Abfragen des Filters und des Inventars."""
    ablehnen, ausfall, inventar, angebot = 0, False, None, None

    def post_gql_request(self, daten):
        fragen.append(daten)
        if self.ausfall:
            return {}
        if daten["operationName"] == "Inventory":
            return {"data": {"currentUser": {"inventory": self.inventar}}}
        if daten["operationName"] == "ViewerDropsDashboard":
            return {"data": {"currentUser": {"dropCampaigns": None}, "rewardCampaignsAvailableToUser": self.angebot}}
        if len([f for f in fragen if f["operationName"] == "DropsFilter"]) <= self.ablehnen:
            return {"errors": [{"message": 'Cannot query field "imageAssetURL" on type "DropBenefit".'}]}
        return {"data": {"channel": {"viewerDropCampaigns": antworten.get(daten["variables"]["login"])}}}


netz = Netz()
frage = getattr(Twitch, "_Twitch__get_campaign_ids_from_streamer")


def pruefen(s, minuten=0):
    """Wie im Miner: alle paar Minuten eine Abfrage, dazwischen wird geschaut."""
    UHR[0] += minuten * 60
    s.stream.minute_watched += minuten
    s.stream.campaigns_ids = frage(netz, s)
    return s.stream.campaigns_ids


# --- (a) Spiel ------------------------------------------------------------
s = kanal("a")
antworten["a"] = [aktion("passt", drop(60)), aktion("fremd", drop(60), spiel=("8", "Kettenreaktor")),
                  aktion("ueberall", drop(60), spiel=("509663", "Special Events")), aktion("ohne", drop(60), spiel=None)]
assert pruefen(s) == ["passt", "ueberall", "ohne"]
ok("nur Aktionen zum gestreamten Spiel, dazu „Special Events“ und solche ohne Spiel")
s.stream.game = {"id": "8", "name": "Kettenreaktor", "displayName": "Kettenreaktor"}
antworten["a"] = [aktion("passt", drop(60))]
s.stream.campaigns_ids = ["passt"]
df._aktionen["a"] = antworten["a"]
assert s.drops_condition() is False and df.laufende(s) == []
s.stream.game = {}
assert s.drops_condition() is False
s.stream.game = {"id": "7", "displayName": "Nebelwald"}
assert s.drops_condition() is True
ok("wechselt der Kanal das Spiel, ist der Vorrang sofort weg")
assert df.passt(aktion("x", spiel=(None, "nebelwald ")), {"displayName": "Nebelwald"})
assert not df.passt(aktion("x", spiel=(None, "Nebelwald")), {})
assert df.passt(aktion("x", spiel=(7, "Nebelwald")), {"id": "7", "displayName": "Anders"})
ok("Vergleich über die ID, sonst über den Namen")

# --- (b) Geduld -----------------------------------------------------------
s = kanal("b")
antworten["b"] = [aktion("lang", drop(60), drop(240, bereit=False), drop(500, abos=1))]
pruefen(s)
for _ in range(26):  # 260 Minuten, Fortschritt immer 0
    assert pruefen(s, 10) == ["lang"], s.stream.minute_watched
assert pruefen(s, 10) == [] and pruefen(s, 10) == []  # 270 = längste Vorgabe 240 + 30
assert sum("keinen Fortschritt" in m[2] for m in meldungen) == 1
ok("unsichtbarer Fortschritt: erst nach längster Vorgabe plus 30 Minuten aufgegeben, einmal gemeldet")
df.erhalten(["hut 60"])
assert pruefen(s, 10) == ["lang"]
ok("kommt ein Drop der Aktion an, geht es weiter")

s = kanal("c")
antworten["c"] = [aktion("etappen", drop(60), drop(120))]
for _ in range(14):
    assert pruefen(s, 10) == ["etappen"]
antworten["c"] = [aktion("etappen", drop(60, abgeholt=True), drop(120))]  # etwas ist passiert
for _ in range(14):
    assert pruefen(s, 10) == ["etappen"]
assert pruefen(s, 20) == []
ok("ein abgeholter Drop setzt die Geduld zurück")

s = kanal("d")
for stand in (0, 5, 15, 25):
    antworten["d"] = [aktion("sichtbar", drop(240, stand=stand))]
    assert pruefen(s, 10) == ["sichtbar"]
for _ in range(5):
    assert pruefen(s, 10) == ["sichtbar"]
assert pruefen(s, 10) == []
antworten["d"] = [aktion("sichtbar", drop(240, stand=30))]
assert pruefen(s, 10) == ["sichtbar"]
ok("sichtbarer Fortschritt zählt weiterhin: nach 60 Minuten Stillstand Schluss, bei Bewegung wieder da")

antworten["d"] = [aktion("abos", drop(60, abos=2)), aktion("vorbei", drop(60, ende="2021-01-01T00:00:00Z")),
                  aktion("fertig", drop(60, stand=60)), aktion("zu", drop(60, bereit=False)), aktion("leer")]
assert pruefen(s) == []
antworten["d"] = None
assert pruefen(s) == []
ok("Abo-Drops, abgelaufene, fertige und gesperrte Aktionen zählen nicht")

# --- Aussetzer ------------------------------------------------------------
antworten["d"] = [aktion("da", drop(60))]
assert pruefen(s) == ["da"]
netz.ausfall = True
assert pruefen(s) == ["da"]
netz.ausfall = False
antworten["d"] = [{"kaputt": 1, "timeBasedDrops": [{"requiredMinutesWatched": 5}]}]
assert pruefen(s) == [] and meldungen[-1][0] == "ERROR"
ok("Twitch antwortet nicht: letzter Stand gilt. Unerwartete Antwort: kein Vorrang")
fragen.clear()
netz.ablehnen = 1
antworten["d"] = [aktion("da", drop(60))]
assert pruefen(s) == ["da"] and len(fragen) == 2 and "imageAssetURL" not in fragen[1]["query"] and "game { id displayName }" in fragen[1]["query"]
assert pruefen(s) == ["da"] and len(fragen) == 3
ok("lehnt Twitch die Abfrage mit Bildern ab, geht es ohne weiter")
netz.ablehnen, df._abfrage = 0, 0

# --- Nur ein Kanal bekommt den Vorrang ------------------------------------
x, y = kanal("x"), kanal("y")
antworten["x"] = antworten["y"] = [aktion("geteilt", drop(60))]
df._mit_drops.clear()
pruefen(x), pruefen(y)
x.drops_condition(), y.drops_condition()
assert x.drops_condition() is True and y.drops_condition() is False
ok("nur der oberste Kanal bekommt Drop-Vorrang")

# --- drops.json -----------------------------------------------------------
geladen = {}
bilder.drop_bild = lambda url: geladen.get(url)
y.is_online = True
antworten["y"] = [aktion("geteilt", drop(60)), aktion("nur-y", drop(120, stand=22), drop(30), spiel=("7", "Nebelwald"))]
pruefen(y)
run.state.data["slots"] = [{"name": "y"}]
miner = SimpleNamespace(streamers=[x, y], twitch=netz)
stand = drops_stand.DropsStand(run)
geladen["https://static-cdn.jtvnw.net/drops/30.png"] = "/dropimg/" + "a" * 32
stand.schreiben(miner)
d = mc.read_json(str(run.RUNTIME / "drops.json"))
assert d["updated"] is None and d["earned"] == []
assert [(r["campaign"], r["name"], r["required"], r["minutes"], r["channel"]) for r in d["active"]] == [
    ("geteilt", "Drop 60", 60, None, "y"), ("nur-y", "Drop 30", 30, None, "y"), ("nur-y", "Drop 120", 120, 22, "y")], d["active"]
assert set(d["active"][0]) == {"campaign", "game", "name", "required", "minutes", "channel", "ends_at", "image"}
assert d["active"][1]["image"] == "/dropimg/" + "a" * 32 and d["active"][0]["image"] is None and d["active"][0]["ends_at"] == 4070908800
ok("active: je Aktion der geschaute Kanal, nie 0 Minuten")


def fund(nummer, at, name=None):
    return {"id": f"g{nummer}", "name": name or f"Fund {nummer}", "imageURL": "https://static-cdn.jtvnw.net/x.png", "lastAwardedAt": at,
            "game": {"displayName": "Nebelwald"}, "isConnected": True}


belohnung = {"id": "r1", "name": "Sommeraktion", "startsAt": "2026-12-10T00:00:00Z", "endsAt": "2027-01-01T00:00:00Z", "status": "COMPLETED",
             "summary": "", "externalURL": "https://example.com", "game": None, "unlockRequirements": {"minuteWatchedGoal": 30, "subsGoal": 0},
             "image": {"image1xURL": "https://static-cdn.jtvnw.net/r.png"},
             "rewards": [{"id": "b1", "name": "Musik gratis", "thumbnailImage": {"image1xURL": "https://static-cdn.jtvnw.net/b.png"},
                          "redemptionURL": "https://example.com/musik", "earnableUntil": "2027-01-01T00:00:00Z"}]}
netz.inventar = {"gameEventDrops": [fund(1, "2026-12-01T10:00:00Z"), fund(2, "2026-12-20T10:00:00.5Z")], "completedRewardCampaigns": [belohnung],
                 "dropCampaignsInProgress": None}
meldungen.clear()
assert stand.inventar_laden(netz)
stand.schreiben(miner)
d = mc.read_json(str(run.RUNTIME / "drops.json"))
assert [(e["name"], e["kind"]) for e in d["earned"]] == [("Fund 2", "drop"), ("Musik gratis", "belohnung"), ("Fund 1", "drop")], d["earned"]
assert set(d["earned"][0]) == {"name", "campaign", "game", "at", "kind", "claimed", "url", "image"}
assert d["earned"][0]["claimed"] is True and d["earned"][1]["claimed"] is None
assert d["earned"][0]["at"] == 1797760800 and d["earned"][1]["at"] is None and d["earned"][1]["campaign"] == "Sommeraktion"
assert d["earned"][1]["url"] == "https://example.com/musik" and d["earned"][0]["url"] is None
assert not [m for m in meldungen if "Drop erhalten" in m[2]] and d["updated"] == UHR[0]
ok("earned: neueste zuerst, beim ersten Lauf keine Meldung")

stand = drops_stand.DropsStand(run)  # Neustart
netz.inventar = {**netz.inventar, "gameEventDrops": netz.inventar["gameEventDrops"] + [fund(3, "2026-12-26T10:00:00Z", "Hut 60")],
                 "completedRewardCampaigns": [belohnung, {**belohnung, "id": "r2", "rewards": [{"id": "b2", "name": "Rabatt", "redemptionURL": "javascript:alert(1)"}]}]}
meldungen.clear()
stand.inventar_laden(netz), stand.inventar_laden(netz)
assert sorted(m[2] for m in meldungen) == ["Belohnung geschafft, auf Twitch abholen: Rabatt (Sommeraktion)",
                                           "Drop erhalten: Hut 60 (Nebelwald)"], meldungen
assert stand.erhalten[0]["url"] == "https://www.twitch.tv/drops/inventory", "nur https-Adressen kommen ins Panel"
assert all(m[:2] == ("INFO", "DROP_CLAIM") for m in meldungen)
assert [e["name"] for e in stand.erhalten][0] == "Rabatt" and abs(stand.erhalten[0]["at"] - UHR[0]) <= 1
netz.inventar["gameEventDrops"][0] = fund(1, "2026-12-26T12:00:00Z")
meldungen.clear()
stand.inventar_laden(netz)
assert [m[2] for m in meldungen] == ["Drop erhalten: Fund 1 (Nebelwald)"]
ok("neue Funde nach einem Neustart genau einmal, auch derselbe Drop ein zweites Mal")

meldungen.clear()
vorher = list(stand.erhalten)
netz.inventar = {"gameEventDrops": None, "completedRewardCampaigns": None}
assert stand.inventar_laden(netz) and [e["key"] for e in stand.erhalten] == [e["key"] for e in vorher]
netz.inventar = None
assert not stand.inventar_laden(netz) and stand.erhalten == vorher
netz.ausfall = True
assert not stand.inventar_laden(netz) and not meldungen
netz.ausfall = False
ok("liefert Twitch nichts, bleibt der Stand")

netz.inventar = {"gameEventDrops": [fund(n, "2026-12-01T10:00:00Z") for n in range(100)], "completedRewardCampaigns": [],
                 "dropCampaignsInProgress": [{"id": "geteilt", "timeBasedDrops": [{"id": "d60", "self": {"currentMinutesWatched": 41}}]}]}
stand.inventar_laden(netz)
stand.schreiben(miner)
d = mc.read_json(str(run.RUNTIME / "drops.json"))
assert len(d["earned"]) == 60 and len(d["bestand"]) == 100
assert d["active"][0]["minutes"] == 41
ok("höchstens 60 Einträge, Fortschritt aus dem Inventar wird übernommen")

# --- Belohnungen, die noch zu schaffen sind -------------------------------
for text, erwartet in {
        "While supplies last! Watch 15 minutes of /mondgurke streaming Kettenreaktor to earn the Frostbrezel reward!": ["mondgurke"],
        "Watch /Kanal_Eins or /kanal_zwei, then /kanal_eins.": ["kanal_eins", "kanal_zwei"],
        "24/7 Stream und/oder Aktion, siehe https://example.com/seite und example.com/drops/inventory": [],
        "Hol es unter /drops ab. Nichts mit /a oder / allein": [], "": [], None: []}.items():
    assert drops_stand.kanaele(text) == erwartet, (text, drops_stand.kanaele(text))
ok("Kanäle aus dem Text, ohne Adressen und Pfade")


def angebot(nummer, minuten=15, abos=0, ab="2020-01-01T00:00:00Z", bis="2099-01-01T00:00:00Z", text="", **mehr):
    return {"id": nummer, "name": f"Aktion {nummer}", "startsAt": ab, "endsAt": bis, "status": "UNKNOWN", "summary": text, "instructions": "",
            "externalURL": "https://example.com", "isSitewide": False, "game": None, "image": {"image1xURL": "https://static-cdn.jtvnw.net/a.png"},
            "unlockRequirements": {"subsGoal": abos, "minuteWatchedGoal": minuten},
            "rewards": [{"name": f"Preis {nummer}", "earnableUntil": bis, "redemptionURL": "https://example.com", "thumbnailImage": None}], **mehr}


run.state.data["streamers"] = [{"name": "mondgurke"}]
netz.inventar = {"gameEventDrops": None, "completedRewardCampaigns": [belohnung], "dropCampaignsInProgress": None}
netz.angebot = [angebot("frei", bis="2090-01-01T00:00:00Z", text="Watch any channel " + "lang " * 100), angebot("folge", text="Watch /Mondgurke now", game={"displayName": "Kettenreaktor"}),
                angebot("fremd", text="Watch /wer_ist_das"), angebot("abo", abos=1), angebot("ohne", minuten=0), angebot("spaeter", ab="2098-01-01T00:00:00Z"),
                angebot("vorbei", bis="2021-01-01T00:00:00Z"), angebot("r1")]
stand.inventar_laden(netz), stand.angebot_laden(netz), stand.schreiben(miner)
a = mc.read_json(str(run.RUNTIME / "drops.json"))["available"]
assert [z["reward"] for z in a] == ["Preis folge", "Preis frei", "Preis fremd"], a
assert set(a[0]) == {"campaign", "reward", "game", "required", "ends_at", "channels", "text", "image", "followed"}
assert a[0] == {**a[0], "campaign": "Aktion folge", "game": "Kettenreaktor", "required": 15, "channels": ["mondgurke"], "followed": True, "image": None}
assert not a[1]["followed"] and a[1]["channels"] == [] and 280 < len(a[1]["text"]) <= 300 and a[2]["channels"] == ["wer_ist_das"] and not a[2]["followed"]
ok("available: nur laufende Zuschau-Aktionen, ohne Abos und ohne schon geschaffte, eigene Kanäle zuerst")
netz.angebot, vorher = None, list(stand.angebot)
stand.angebot_laden(netz)
netz.ausfall = True
stand.angebot_laden(netz)
assert stand.angebot == vorher and drops_stand.DropsStand(run).angebot == vorher
ok("available bleibt bei einem Ausfall und nach einem Neustart stehen")
print("ALLES OK")
