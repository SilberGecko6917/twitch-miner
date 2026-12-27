"""Offline test: channel sync. Real miner code, only the Twitch calls and the WebSocket are replaced."""
import sys, time, threading, copy
import drops_filter, channel_sync, run
import miner_config as mc
from TwitchChannelPointsMiner.classes.Twitch import Twitch
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer
from TwitchChannelPointsMiner.classes.Settings import Settings
from TwitchChannelPointsMiner.classes.Exceptions import StreamerDoesNotExistException
from TwitchChannelPointsMiner.logger import LoggerSettings
Settings.logger = LoggerSettings(); Settings.enable_analytics = False

IDS = {n: str(i) for i, n in enumerate("fav1 fav2 a b c d new oldname".split(), 1)}
IDS["newname"] = IDS["oldname"]
FOLLOWS = ["a", "b", "fav1", "oldname"]; LIVE = {"a", "fav1", "new"}; checked = []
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
    checked.append(s.username)
    if s.username in LIVE: s.set_online()
Twitch.check_streamer_online = online
class WS:
    def __init__(s): s.topics = []
class Pool:
    def __init__(s): s.ws = [WS()]
    def submit(s, t): s.ws[0].topics.append(t)
class Miner: pass

cfg = mc.validate({"username": "me", "followers": True,
    "defaults": {**mc.DEFAULTS["defaults"], "make_predictions": False, "chat": "NEVER"},
    "streamers": [{"username": "fav1", "enabled": True, "overrides": {"make_predictions": True}}]})
assert not cfg[1], cfg[1]; cfg = cfg[0]
def save(c):
    c2, e = mc.validate(c); assert not e, e
    mc.write_json(str(run.SETTINGS), c2); time.sleep(0.01)
save(cfg)

channel_sync.CHECK_EVERY = 4; channel_sync.AFTER_ERROR = 4
_sleep = time.sleep
channel_sync.time.sleep = lambda s: _sleep(min(s, 0.2))
channel_sync.start(run)
m = Miner(); m.running = True; m.username = "me"; m.twitch = Twitch(); m.twitch.twitch_login = Login(); m.ws_pool = Pool()
m.priority = []; m.sync_campaigns_thread = 1
m.streamers = []; m.original_streamers = []
for n in ["fav1", "a", "b", "oldname"]:
    s = Streamer(n, settings=run.streamer_settings(run.effective(cfg, n))); s.channel_id = IDS[n]; s.channel_points = 100
    m.streamers.append(s); m.original_streamers.append(100)
    m.ws_pool.submit(run.PubsubTopic("video-playback-by-id", streamer=s))
listing = m.streamers
run.state.miner = m; run.state.applier = run.Applier(cfg)
names = lambda: [r["name"] for r in run.state._streamers()]
failures = []
def reader():  # accesses by position like the main thread
    while m.running:
        for i in range(len(m.streamers)):
            try: m.streamers[i].is_online
            except IndexError as e: failures.append(e)
for _ in range(3): threading.Thread(target=reader, daemon=True).start()
def wait(text, f, t=12):
    end = time.time() + t
    while time.time() < end:
        if f(): print("OK  ", text); return
        _sleep(0.05)
    print("FAIL", text, names(), [s.username for s in m.streamers], channel_sync._retired); failures.append(text)

wait("start: nothing changed", lambda: names() == ["fav1", "a", "b", "oldname"])
FOLLOWS.append("new")
wait("a new follow is added and online", lambda: names()[-1:] == ["new"] and m.streamers[-1].is_online)
s = m.streamers[-1]
wait("  with the default settings, subscribed", lambda: s.settings.make_predictions is False and s.settings.bet.strategy and f"raid.{s.channel_id}" in run.topics(m) and f"predictions-channel-v1.{s.channel_id}" not in run.topics(m))
m.streamers[1].set_online(); FOLLOWS.remove("a")
wait("unfollowed: gone from the panel, offline, list not shorter", lambda: "a" not in names() and not m.streamers[1].is_online and len(m.streamers) == 5)
checked.clear(); m.twitch.check_streamer_online(m.streamers[1])
wait("  retired: no online check any more", lambda: "a" not in checked and not m.streamers[1].is_online)
before = names(); OLD_FOLLOWS = list(FOLLOWS); FOLLOWS.clear(); _sleep(6)
wait("Twitch sends an empty list: nothing removed", lambda: names() == before)
FOLLOWS.extend(OLD_FOLLOWS + ["a"])
wait("followed again: active again, online", lambda: "a" in names() and m.streamers[1].is_online or "a" in names() and [x for x in m.streamers if x.username=="a"][0].is_online)
FOLLOWS[FOLLOWS.index("oldname")] = "newname"
wait("renamed: no duplicate", lambda: "newname" in names() and "oldname" not in names() and len(m.streamers) == 5)
c = copy.deepcopy(cfg); c["streamers"].insert(0, {"username": "fav2", "enabled": True, "overrides": {"make_predictions": True, "bet": {"max_points": 1234}}}); c["blacklist"] = ["b"]
save(c); t0 = time.time()
wait("panel: new favorite in first place + b ignored", lambda: names()[:2] == ["fav2", "fav1"] and "b" not in names())
print("     after %.1fs" % (time.time() - t0))
s = m.streamers[0]
wait("  its own betting rules apply", lambda: s.settings.bet.max_points == 1234 and s.settings.make_predictions)
run.state.applier.check()
wait("  no hint to restart in the panel", lambda: run.state.data["pending"] == [] and not run.state.data["waiting"])
c["username"] = "other"; save(c); run.state.applier.check()
wait("  other hints to restart stay", lambda: run.state.data["pending"] == [{"key": "account", "params": {}}])
FOLLOWS.append("nobody_here"); _sleep(6)
wait("an unknown channel does no harm", lambda: "nobody_here" not in names())
wait("order for drops is right", lambda: drops_filter._order["fav2"] == 0)
wait("same list object, same length as the starting values", lambda: m.streamers is listing and len(listing) == len(m.original_streamers))
m.running = False
print("ERRORS:" if failures else "ALL OK", failures[:5]); sys.exit(bool(failures))
