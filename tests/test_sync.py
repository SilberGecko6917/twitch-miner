"""Offline-Test: Kanal-Sync. Echter Miner-Code, nur die Twitch-Aufrufe und der WebSocket sind ersetzt."""
import sys, time, threading, copy
import drops_filter, kanal_sync, run
import miner_config as mc
from TwitchChannelPointsMiner.classes.Twitch import Twitch
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer
from TwitchChannelPointsMiner.classes.Settings import Settings
from TwitchChannelPointsMiner.classes.Exceptions import StreamerDoesNotExistException
from TwitchChannelPointsMiner.logger import LoggerSettings
Settings.logger = LoggerSettings(); Settings.enable_analytics = False

IDS = {n: str(i) for i, n in enumerate("fav1 fav2 a b c d neu altername".split(), 1)}
IDS["neuername"] = IDS["altername"]
FOLLOWS = ["a", "b", "fav1", "altername"]; LIVE = {"a", "fav1", "neu"}; geprueft = []
class Login:
    get_auth_token = lambda s: "x"
    get_user_id = lambda s: "99"
def gcid(self, n):
    if n not in IDS: raise StreamerDoesNotExistException
    return IDS[n]
Twitch.__init__ = lambda self: None
Twitch.get_channel_id = gcid
Twitch.get_followers = lambda self, order=None: list(FOLLOWS)
Twitch.load_channel_points_context = lambda self, s: setattr(s, "channel_points", 100)
def online(self, s):
    geprueft.append(s.username)
    if s.username in LIVE: s.set_online()
Twitch.check_streamer_online = online
class WS:
    def __init__(s): s.topics = []
class Pool:
    def __init__(s): s.ws = [WS()]
    def submit(s, t): s.ws[0].topics.append(t)
class Miner: pass

cfg = mc.validate({"username": "ich", "followers": True,
    "defaults": {**mc.DEFAULTS["defaults"], "make_predictions": False, "chat": "NEVER"},
    "streamers": [{"username": "fav1", "enabled": True, "overrides": {"make_predictions": True}}]})
assert not cfg[1], cfg[1]; cfg = cfg[0]
def speichern(c):
    c2, e = mc.validate(c); assert not e, e
    mc.write_json(str(run.SETTINGS), c2); time.sleep(0.01)
speichern(cfg)

kanal_sync.PRUEFEN_ALLE = 4; kanal_sync.NACH_FEHLER = 4
_sleep = time.sleep
kanal_sync.time.sleep = lambda s: _sleep(min(s, 0.2))
kanal_sync.starten(run)
m = Miner(); m.running = True; m.username = "ich"; m.twitch = Twitch(); m.twitch.twitch_login = Login(); m.ws_pool = Pool()
m.priority = []; m.sync_campaigns_thread = 1
m.streamers = []; m.original_streamers = []
for n in ["fav1", "a", "b", "altername"]:
    s = Streamer(n, settings=run.streamer_settings(run.effective(cfg, n))); s.channel_id = IDS[n]; s.channel_points = 100
    m.streamers.append(s); m.original_streamers.append(100)
    m.ws_pool.submit(run.PubsubTopic("video-playback-by-id", streamer=s))
liste = m.streamers
run.state.miner = m; run.state.applier = run.Applier(cfg)
namen = lambda: [r["name"] for r in run.state._streamers()]
fehler = []
def leser():  # greift wie der Haupt-Thread über Positionen zu
    while m.running:
        for i in range(len(m.streamers)):
            try: m.streamers[i].is_online
            except IndexError as e: fehler.append(e)
for _ in range(3): threading.Thread(target=leser, daemon=True).start()
def warte(text, f, t=12):
    ende = time.time() + t
    while time.time() < ende:
        if f(): print("OK  ", text); return
        _sleep(0.05)
    print("FAIL", text, namen(), [s.username for s in m.streamers], kanal_sync._still); fehler.append(text)

warte("Start: nichts verändert", lambda: namen() == ["fav1", "a", "b", "altername"])
FOLLOWS.append("neu")
warte("neuer Follow kommt dazu und ist online", lambda: namen()[-1:] == ["neu"] and m.streamers[-1].is_online)
s = m.streamers[-1]
warte("  mit Standard-Einstellungen, abonniert", lambda: s.settings.make_predictions is False and s.settings.bet.strategy and f"raid.{s.channel_id}" in run.topics(m) and f"predictions-channel-v1.{s.channel_id}" not in run.topics(m))
m.streamers[1].set_online(); FOLLOWS.remove("a")
warte("entfolgt: weg aus Panel, offline, Liste nicht kürzer", lambda: "a" not in namen() and not m.streamers[1].is_online and len(m.streamers) == 5)
geprueft.clear(); m.twitch.check_streamer_online(m.streamers[1])
warte("  stillgelegt: keine Online-Prüfung mehr", lambda: "a" not in geprueft and not m.streamers[1].is_online)
vorher = namen(); FOLLOWS_ALT = list(FOLLOWS); FOLLOWS.clear(); _sleep(6)
warte("Twitch liefert leere Liste: nichts entfernt", lambda: namen() == vorher)
FOLLOWS.extend(FOLLOWS_ALT + ["a"])
warte("wieder gefolgt: reaktiviert, online", lambda: "a" in namen() and m.streamers[1].is_online or "a" in namen() and [x for x in m.streamers if x.username=="a"][0].is_online)
FOLLOWS[FOLLOWS.index("altername")] = "neuername"
warte("umbenannt: kein Doppel", lambda: "neuername" in namen() and "altername" not in namen() and len(m.streamers) == 5)
c = copy.deepcopy(cfg); c["streamers"].insert(0, {"username": "fav2", "enabled": True, "overrides": {"make_predictions": True, "bet": {"max_points": 1234}}}); c["blacklist"] = ["b"]
speichern(c); t0 = time.time()
warte("Panel: neuer Favorit an Platz 1 + b ignoriert", lambda: namen()[:2] == ["fav2", "fav1"] and "b" not in namen())
print("     nach %.1fs" % (time.time() - t0))
s = m.streamers[0]
warte("  eigene Wett-Regeln gelten", lambda: s.settings.bet.max_points == 1234 and s.settings.make_predictions)
run.state.applier.check()
warte("  kein Neustart-Hinweis im Panel", lambda: run.state.data["pending"] == [] and not run.state.data["waiting"])
c["username"] = "anders"; speichern(c); run.state.applier.check()
warte("  andere Neustart-Hinweise bleiben", lambda: run.state.data["pending"] == ["Twitch-Konto"])
FOLLOWS.append("gibtsnicht"); _sleep(6)
warte("unbekannter Kanal stört nicht", lambda: "gibtsnicht" not in namen())
warte("Drop-Reihenfolge passt", lambda: drops_filter._reihenfolge["fav2"] == 0)
warte("gleiches Listenobjekt, gleich lang wie Startwerte", lambda: m.streamers is liste and len(liste) == len(m.original_streamers))
m.running = False
print("FEHLER:" if fehler else "ALLES OK", fehler[:5]); sys.exit(bool(fehler))
