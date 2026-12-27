"""Offline-Test: was den Miner im Dauerbetrieb aus dem Tritt brachte. Jeder Fall läuft in einem eigenen Prozess.

    python tests/test_dauerbetrieb.py            alle
    python tests/test_dauerbetrieb.py schleife   nur einer
"""
import io
import json
import logging
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

FAELLE = {}
echt_schlafen, echte_zeit = time.sleep, time.time
MINUTE = 60


def fall(text):
    def merken(f):
        FAELLE[f.__name__] = (text, f)
        return f
    return merken


def warte(f, sekunden=10):
    ende = echte_zeit() + sekunden
    while echte_zeit() < ende:
        if f():
            return True
        echt_schlafen(0.02)
    return False


# --- Nachgebaute Umgebung -------------------------------------------------
meldungen = []  # (Pegel, Ereignis, Text)


class Fang(logging.Handler):
    def emit(self, record):
        meldungen.append((record.levelname, str(getattr(record, "event", None)), record.getMessage()))


def bibliothek():
    """Lädt die Bibliothek mit den Erweiterungen und fängt alle Meldungen."""
    import run
    from TwitchChannelPointsMiner.classes.Settings import Settings
    from TwitchChannelPointsMiner.logger import LoggerSettings
    Settings.logger, Settings.enable_analytics = LoggerSettings(), False
    logging.getLogger().addHandler(Fang())
    logging.getLogger().setLevel(logging.INFO)
    logging.lastResort = None
    return run


class Login:
    username = "ich"

    def get_auth_token(self):
        return "x"

    def get_user_id(self):
        return "99"


def neuer_twitch(antworten):
    """Echte Twitch-Klasse; antworten(operation, variablen) ersetzt die Server."""
    from TwitchChannelPointsMiner.classes.Twitch import Twitch
    Twitch.post_gql_request = lambda self, d: antworten(d["operationName"], d.get("variables") or {})
    Twitch.login = lambda self: None
    Twitch.get_spade_url = lambda self, s: setattr(s.stream, "spade_url", "https://spade")
    t = Twitch("ich", "UA")
    t.twitch_login = Login()
    return t


def kanal(name, online=True, stream="s1", punkte=100, chat="NEVER"):
    from TwitchChannelPointsMiner.classes.Chat import ChatPresence
    from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer, StreamerSettings
    werte = StreamerSettings()
    werte.default()
    werte.chat = ChatPresence[chat]
    s = Streamer(name, settings=werte)
    s.channel_id, s.is_online, s.online_at, s.channel_points = name, online, 1 if online else 0, punkte
    s.stream.broadcast_id, s.stream.title = stream, "Titel"
    s.stream.game = {"id": "7", "name": "Nebelwald", "displayName": "Nebelwald"}
    s.stream.spade_url, s.stream.payload, s.stream.watch_streak_missing = "https://spade", [], False
    s.stream._Stream__last_update = time.time()
    return s


def neuer_miner(run, twitch):
    """TwitchChannelPointsMiner ohne Netz: nur run() ist echt, die Threads und der WebSocket nicht."""
    from TwitchChannelPointsMiner import TwitchChannelPointsMiner
    from TwitchChannelPointsMiner import TwitchChannelPointsMiner as Klasse
    from TwitchChannelPointsMiner.classes.Settings import Settings
    from TwitchChannelPointsMiner.classes.Twitch import Twitch
    from TwitchChannelPointsMiner.classes.TwitchWebSocket import TwitchWebSocket
    for name in ("TwitchChannelPointsMiner.TwitchChannelPointsMiner", "TwitchChannelPointsMiner.classes.WebSocketsPool"):
        sys.modules[name].internet_connection_available = lambda: True
    TwitchWebSocket.run_forever = lambda self, **_: None
    Twitch.send_minute_watched_events = lambda *_: None
    Twitch.sync_campaigns = lambda self, streamers: drops_gestartet.append(streamers)
    Settings.streamer_settings = run.streamer_settings(run.mc.DEFAULTS["defaults"])
    Settings.streamer_settings.chat = run.ChatPresence.NEVER
    m = Klasse.__new__(TwitchChannelPointsMiner)
    m.username, m.twitch, m.claim_drops_startup, m.priority = "ich", twitch, False, []
    m.streamers, m.original_streamers, m.events_predictions = [], [], {}
    m.minute_watcher_thread = m.sync_campaigns_thread = m.ws_pool = m.start_datetime = m.logs_file = m.queue_listener = None
    m.session_id, m.running = "test", False
    return m


drops_gestartet = []


def starte(m, fehler, **ziele):
    def lauf():
        try:
            m.run(**ziele)
        except Exception as e:
            fehler.append(e)
    faden = threading.Thread(target=lauf, daemon=True)
    faden.start()
    return faden


def punkte(wert):
    return {"data": {"community": {"channel": {"self": {"communityPoints": {"balance": wert, "activeMultipliers": [], "availableClaim": None}}}}}}


def follows(*namen):
    return {"data": {"user": {"follows": {"edges": [{"node": {"login": n}, "cursor": n} for n in namen], "pageInfo": {"hasNextPage": False}}}}}


OFFLINE = {"data": {"user": {"stream": None}}}


def live(name):
    return {"data": {"user": {"stream": {"id": f"s-{name}", "tags": [], "viewersCount": 3},
                              "broadcastSettings": {"title": "T", "game": {"id": "7", "name": "Nebelwald", "displayName": "Nebelwald"}}}}}


# --- 1. Absturz -----------------------------------------------------------
@fall("ein Absturz in miner.run() beendet den ganzen Prozess, der letzte Stand ist gesichert")
def absturz():
    import miner_config as mc
    skript = """
import signal, threading, time
schlafen = time.sleep
time.sleep = lambda s: schlafen(min(s, 0.3))
import run
class Kanal:
    username, is_online, channel_points, history, channel_id, stream = "a", False, 100, {}, "1", None
class Miner:
    def __init__(self):
        self.streamers, self.original_streamers, self.ws_pool, self.priority = [Kanal()], [100], None, []
        self.running, self.twitch, self.sync_campaigns_thread = True, None, None
    def run(self, **_):
        threading.Thread(target=lambda: [schlafen(1) for _ in range(60)]).start()  # läuft weiter
        schlafen(1)
        self.streamers[0].channel_points, self.streamers[0].history = 160, {"CLAIM": {"counter": 1, "amount": 60}}
        raise KeyError("data")
run.build = lambda settings: (Miner(), {})
run.main()
"""
    einst, fehler = mc.validate({"username": "ich", "analytics": {"enabled": False}})
    assert not fehler
    Path("config/runtime").mkdir(parents=True, exist_ok=True)
    mc.write_json("config/settings.json", einst)
    p = subprocess.Popen([sys.executable, "-c", skript], stderr=subprocess.DEVNULL)
    try:
        code = p.wait(15)
    except subprocess.TimeoutExpired:
        p.kill()
        raise AssertionError("der Prozess lebt nach dem Absturz weiter") from None
    assert code == 1, code
    assert mc.read_json("config/runtime/state.json")["streamers"][0]["points"] == 160
    texte = [json.loads(z)["msg"] for z in open("config/runtime/events.jsonl", encoding="utf-8")]
    assert any("abgestürzt" in t and "KeyError" in t for t in texte), texte


@fall("eine kaputte Antwort kostet beim Start und beim Auffrischen nur den einen Kanal")
def ein_kanal():
    run = bibliothek()
    geladen = []

    def antworten(art, v):
        name = v.get("login") or v.get("channelLogin") or v.get("channel")
        if art == "GetIDFromLogin":
            return {"error": "service unavailable"} if name == "b" else {"data": {"user": {"id": name}}}
        if art == "ChannelPointsContext":
            geladen.append(name)
            return {"data": {"community": {"channel": None}}} if name == "c" else punkte(100)
        return live(name) if art == "VideoPlayerStreamInfoOverlayChannel" else {}

    m = neuer_miner(run, neuer_twitch(antworten))
    uhr = [echte_zeit()]

    def schlafen(s):
        uhr[0] += s
        echt_schlafen(0.001)

    time.sleep, time.time = schlafen, lambda: uhr[0]
    fehler = []
    faden = starte(m, fehler, streamers=["a", "b", "c", "d"])
    assert warte(lambda: fehler or m.ws_pool is not None and geladen.count("d") >= 3 and geladen.count("a") >= 3), geladen
    assert not fehler and faden.is_alive(), fehler
    assert [s.username for s in m.streamers] == ["a", "c", "d"] and geladen.count("c") >= 3, "c wird weiter versucht"
    m.running = False


# --- 2. Schau-Schleife ----------------------------------------------------
def schauen(twitch, streamers, regeln, sekunden):
    """Lässt die echte Schleife laufen, die Uhr springt mit jeder Pause weiter. Gibt [(Zeit, Kanal)] zurück."""
    from hls_playback import HLSPlayback
    uhr, start, geschaut = [echte_zeit()], echte_zeit(), []
    echt = HLSPlayback.watch
    HLSPlayback.watch = lambda self, s: geschaut.append((uhr[0] - start, s.username)) or echt(self, s)

    def schlafen(s):
        if threading.current_thread() is not faden:
            return echt_schlafen(0.01)
        uhr[0] += s
        if uhr[0] - start > sekunden:
            twitch.running = False

    time.sleep, time.time = schlafen, lambda: uhr[0]
    faden = threading.Thread(target=twitch.send_minute_watched_events, args=(streamers, regeln), daemon=True)
    faden.start()
    faden.join(8)
    time.sleep, time.time = echt_schlafen, echte_zeit
    haengt = faden.is_alive()
    twitch.running, HLSPlayback.watch = False, echt
    assert not haengt, "die Schleife läuft ohne Pause"
    return geschaut


@fall("ein Kanal, dessen Prüfung scheitert, hält die Schau-Schleife nicht auf")
def schleife():
    bibliothek()
    import requests
    from hls_playback import HLSPlayback
    from TwitchChannelPointsMiner.classes.Settings import Priority
    requests.post = lambda *_, **__: SimpleNamespace(status_code=204)
    HLSPlayback._HLSPlayback__poll = lambda self, state: None
    for antwort in ({"error": "Unauthorized", "status": 401}, {"data": {"user": None}}, {"data": None, "errors": [{"message": "x"}]},
                    {"data": {"user": {"stream": {"id": "1"}}}}):
        t = neuer_twitch(lambda art, v: antwort)
        alt, frisch = kanal("alt"), kanal("frisch")
        alt.stream._Stream__last_update = time.time() - 1000
        geschaut = schauen(t, [alt, frisch], [Priority.ORDER], 100)
        assert sum(n == "frisch" for _, n in geschaut) >= 3, (antwort, geschaut)
        assert alt.is_online == (antwort != {"data": {"user": None}}), "nur ein gesperrter Kanal ist sicher offline"


@fall("nach einem unerwarteten Fehler macht die Schau-Schleife eine Pause")
def pause():
    bibliothek()
    t = neuer_twitch(lambda art, v: {})
    schauen(t, [kanal("a")], None, 100)  # keine Regeln: TypeError in jeder Runde
    assert 1 <= sum("send minute watched" in m[2] for m in meldungen) <= 10, len(meldungen)


@fall("eine abgelehnte Anmeldung steht als login_problem im Zustand, bis wieder etwas klappt")
def anmeldung():
    run = bibliothek()
    import requests
    from TwitchChannelPointsMiner.classes.Twitch import Twitch
    antwort = [401, {"error": "Unauthorized", "status": 401, "message": "The \"Authorization\" token is invalid."}]
    requests.post = lambda *_, **__: SimpleNamespace(status_code=antwort[0], text="", json=lambda: antwort[1])
    Twitch.update_client_version = lambda self: "1"
    t = Twitch("ich", "UA")
    t.twitch_login = Login()
    run.state.miner = SimpleNamespace(twitch=t, streamers=[], original_streamers=[], ws_pool=None)
    datei = lambda: json.loads(run.STATE.read_text())["login_problem"]  # noqa: E731
    run.state.write()
    assert datei() is False
    for _ in range(3):
        t.post_gql_request({"operationName": "x"})
    run.state.write()
    assert datei() is True and sum("Anmeldung ab" in m[2] for m in meldungen) == 1
    run.state = run.State()  # Neustart: noch keine Anfrage, also weiter unbekannt
    run.state.write()
    assert datei() is True
    antwort[:] = [200, {"data": {"user": None}}]
    t.post_gql_request({"operationName": "x"})
    run.state.miner = SimpleNamespace(twitch=t, streamers=[], original_streamers=[], ws_pool=None)
    run.state.write()
    assert datei() is False


# --- 3. Online nur nach echter Antwort ------------------------------------
@fall("ohne Antwort von Twitch gilt ein Kanal nicht als online")
def nicht_online():
    bibliothek()
    antwort = [{}]
    t = neuer_twitch(lambda art, v: antwort[0] if art == "VideoPlayerStreamInfoOverlayChannel" else {})
    for keine in ({}, {"error": "Unauthorized"}, {"data": {"user": {"stream": None}}, "errors": [{"message": "service timeout"}]}):
        s = kanal("a", online=False)
        s.stream._Stream__last_update, antwort[0] = 0, keine
        t.check_streamer_online(s)
        assert s.is_online is False, keine
    s, antwort[0] = kanal("a", online=False), live("a")
    s.stream._Stream__last_update = time.time() - 30  # eben noch aktuell, trotzdem nachfragen
    t.check_streamer_online(s)
    assert s.is_online is True and s.stream.broadcast_id == "s-a"
    s, antwort[0] = kanal("b", online=False), OFFLINE
    s.stream._Stream__last_update = time.time() - 30
    t.check_streamer_online(s)
    assert s.is_online is False


# --- 4. Start ohne Kanäle -------------------------------------------------
@fall("lädt die Follow-Liste nicht, gibt es mehrere Versuche und dann einen Neustart")
def start_ohne_antwort():
    run = bibliothek()
    versuche = []
    time.sleep = lambda s: echt_schlafen(0.001)

    def antworten(art, v):
        if art == "ChannelFollows":
            versuche.append(art)
            return fehlerantwort if len(versuche) < 100 else {}
        return {}

    for fehlerantwort in ({}, {"error": "Unauthorized"}, {"data": {"user": None}}):
        versuche.clear()
        m, fehler = neuer_miner(run, neuer_twitch(antworten)), []
        faden = starte(m, fehler, followers=True)
        assert warte(lambda: not faden.is_alive(), 3), "läuft für immer ohne Kanäle"
        assert len(fehler) == 1 and len(versuche) >= 4, (fehler, versuche)
    # Eigene Liste vorhanden, aber zu keinem Kanal eine brauchbare Antwort
    m, fehler = neuer_miner(run, neuer_twitch(lambda art, v: {})), []
    faden = starte(m, fehler, streamers=["a", "b"])
    assert warte(lambda: not faden.is_alive(), 3) and fehler
    # Antwortet Twitch wieder, geht es normal los
    m, fehler, versuche[:] = None, [], []

    def erholt(art, v):
        name = v.get("login") or v.get("channelLogin")
        if art == "ChannelFollows":
            versuche.append(art)
            return follows("a", "b") if len(versuche) > 2 else {}
        return {"GetIDFromLogin": {"data": {"user": {"id": name}}}, "ChannelPointsContext": punkte(5)}.get(art, OFFLINE)

    m = neuer_miner(run, neuer_twitch(erholt))
    starte(m, fehler, followers=True)
    assert warte(lambda: m.ws_pool is not None) and [s.username for s in m.streamers] == ["a", "b"] and not fehler
    m.running = False


@fall("wer noch niemandem folgt, bekommt keine Neustartschleife, der erste Kanal legt sofort los")
def niemand_gefolgt():
    run = bibliothek()
    import kanal_sync
    import miner_config as mc
    liste = []

    def antworten(art, v):
        name = v.get("login") or v.get("channelLogin") or v.get("channel")
        return {"ChannelFollows": follows(*liste), "GetIDFromLogin": {"data": {"user": {"id": name}}}, "ChannelPointsContext": punkte(50),
                "VideoPlayerStreamInfoOverlayChannel": live(name)}.get(art, {})

    einst, fehler = mc.validate({"username": "ich", "defaults": {**mc.DEFAULTS["defaults"], "chat": "NEVER"}})
    assert not fehler
    mc.write_json(str(run.SETTINGS), einst)
    kanal_sync.NACH_FEHLER = 0.3
    time.sleep = lambda s: echt_schlafen(min(s, 0.02))
    m, fehler = neuer_miner(run, neuer_twitch(antworten)), []
    run.state.miner, run.state.applier = m, run.Applier(einst)
    kanal_sync.starten(run)
    starte(m, fehler, followers=True)
    assert warte(lambda: m.ws_pool is not None) and not m.streamers
    echt_schlafen(1)
    assert m.running and not fehler and not drops_gestartet
    run.state.write()
    assert run.state.data["status"] in ("running", "starting") and any("Noch keine Kanäle" in x[2] for x in meldungen)
    liste.append("neu")
    assert warte(lambda: [s.username for s in m.streamers] == ["neu"], 5), "der neue Kanal kommt nie an"
    assert warte(lambda: m.streamers[0].is_online, 3) and m.original_streamers == [50]
    assert warte(lambda: drops_gestartet, 3) and drops_gestartet[0] is m.streamers and len(drops_gestartet) == 1
    m.running = False


# --- 5. Unbekannter Punktestand -------------------------------------------
@fall("ein beim Start nicht geladener Punktestand gilt später nicht als verdient")
def punktestand():
    run = bibliothek()
    from ledger import Ledger
    wert = [{}]

    def antworten(art, v):
        name = v.get("login") or v.get("channelLogin")
        return {"GetIDFromLogin": {"data": {"user": {"id": name}}}, "ChannelPointsContext": wert[0] if name == "a" else punkte(100)}.get(art, OFFLINE)

    time.sleep = lambda s: echt_schlafen(0.005)
    m, fehler = neuer_miner(run, neuer_twitch(antworten)), []
    starte(m, fehler, streamers=["a", "b"])
    assert warte(lambda: m.ws_pool is not None) and not fehler
    m.running = False
    a = m.streamers[0]
    run.state.set(status="running", started=1000.0)
    run.state.miner = m
    buch, uhr = Ledger(run.CONFIG / "points"), [echte_zeit()]
    run.time = SimpleNamespace(time=lambda: uhr[0], sleep=time.sleep)

    def stand(sekunden=5):
        uhr[0] += sekunden
        run.state.write()
        z = json.loads(run.STATE.read_text())
        buch.update(z, "Europe/Berlin")
        return next(s for s in z["streamers"] if s["name"] == "a")

    assert (stand()["points"], stand()["gained"]) == (0, 0)
    # Eine Punktemeldung: erst kommt der Kontostand, einen Moment später der Verlauf
    a.channel_points = 5010
    assert stand()["gained"] == 0 and stand(0.1)["points"] == 5010
    a.update_history("WATCH", 10)
    for _ in range(4):
        stand()
    assert stand()["gained"] == 10, stand()
    a.channel_points += 50
    a.update_history("CLAIM", 50)
    assert stand()["gained"] == 60
    a.channel_points -= 1000  # auf Twitch ausgegeben
    assert stand()["gained"] == -940
    assert buch.rows(None)[0]["a"] == {"watch": [10, 1], "claim": [50, 1], "other": [-1000, 0]}, buch.rows(None)[0]
    assert next(s for s in run.state.data["streamers"] if s["name"] == "b")["gained"] == 0


# --- 6. Benachrichtigungen ------------------------------------------------
@fall("ein toter Benachrichtigungsdienst hält nichts auf und verrät kein Token")
def benachrichtigung():
    run = bibliothek()
    import requests
    zeitlimits = []

    def tot(*a, **kw):
        zeitlimits.append(kw.get("timeout"))
        if "login" in str(a) + str(kw.get("url")):
            return SimpleNamespace(json=lambda: {"access_token": "GEHEIM"})
        raise requests.ConnectionError("https://dienst.example/GEHEIM nicht erreichbar")

    requests.post = requests.get = tot
    ereignis = run.Events.BET_WIN
    werte = {"telegram": dict(chat_id="1", token="GEHEIM", disable_notification=True), "discord": dict(webhook_api="https://d/GEHEIM"),
             "webhook": dict(endpoint="https://w/GEHEIM", method="POST"), "matrix": dict(username="u", password="GEHEIM", homeserver="m", room_id="r"),
             "pushover": dict(userkey="GEHEIM", token="GEHEIM", priority=0, sound="x"), "gotify": dict(endpoint="https://g/GEHEIM", priority=1)}
    from TwitchChannelPointsMiner.classes.Settings import Settings
    from TwitchChannelPointsMiner.logger import LoggerSettings, configure_loggers
    dienste = {n: run.notifier(n, {"enabled": True, "events": ["BET_WIN"], **w}) for n, w in werte.items()}
    assert all(dienste.values())
    for d in dienste.values():
        d.send("Text", ereignis)
        d.send("Text", run.Events.BET_LOSE)  # nicht abonniert
    assert len(zeitlimits) == 7 and set(zeitlimits) == {20}, zeitlimits
    warnungen = [m for m in meldungen if m[0] == "WARNING"]
    assert len(warnungen) == 6 and all(m[1] == "None" and "ConnectionError" in m[2] and "GEHEIM" not in m[2] for m in warnungen), warnungen

    # Der ganze Weg: Protokoll-Thread, Konsole und die Warnung, die selbst keine Nachricht auslösen darf
    aus, sys.stderr, sys.stdout = sys.stdout, io.StringIO(), io.StringIO()
    meldungen.clear(), zeitlimits.clear()
    Settings.logger = LoggerSettings(save=False, console_level=logging.INFO, **dienste)
    _, lauscher = configure_loggers("ich", Settings.logger)
    logging.getLogger("x").info("Wette gewonnen", extra={"event": ereignis})
    logging.getLogger("x").debug("riesige Antwort")
    lauscher.stop()
    text, sys.stdout = sys.stdout.getvalue() + sys.stderr.getvalue(), aus
    assert "Wette gewonnen" in text and "GEHEIM" not in text and "Traceback" not in text, text
    assert len(zeitlimits) == 6, zeitlimits


@fall("was niemand schreibt, landet nicht in der Warteschlange des Protokolls")
def warteschlange():
    bibliothek()
    from logging.handlers import QueueHandler
    from TwitchChannelPointsMiner.logger import LoggerSettings, configure_loggers
    for konsole, datei, sichern, erwartet in ((20, 20, True, 20), (30, 10, True, 10), (30, 10, False, 30)):
        configure_loggers("ich", LoggerSettings(save=sichern, console_level=konsole, file_level=datei))
        halter = [h for h in logging.getLogger().handlers if isinstance(h, QueueHandler)][-1]
        assert halter.level == erwartet, (konsole, datei, sichern, halter.level)


# --- 7. bis 9. Drops-Filter -----------------------------------------------
def drop(minuten, ende="2099-01-01T00:00:00Z", stand=0):
    return {"id": f"d{minuten}", "name": f"Drop {minuten}", "startAt": "2020-01-01T00:00:00Z", "endAt": ende, "requiredMinutesWatched": minuten,
            "requiredSubs": 0, "self": {"currentMinutesWatched": stand, "isClaimed": False, "hasPreconditionsMet": True}}


def filter_mit(aktionen):
    """Drops-Filter mit eigener Uhr: (Modul, Uhr, Antwort, fragen)"""
    bibliothek()
    import drops_filter as df
    from TwitchChannelPointsMiner.classes.Twitch import Twitch
    uhr, antwort = [echte_zeit()], [{"data": {"channel": {"viewerDropCampaigns": aktionen}}}]
    df.time = SimpleNamespace(time=lambda: uhr[0], sleep=time.sleep)
    netz = SimpleNamespace(post_gql_request=lambda daten: antwort[0])
    frage = getattr(Twitch, "_Twitch__get_campaign_ids_from_streamer")

    def fragen(s):
        s.stream.campaigns_ids = frage(netz, s)
        return s.stream.campaigns_ids

    return df, uhr, antwort, fragen


def aktion(name, *drops):
    return {"id": name, "name": name, "game": {"id": "7", "displayName": "Nebelwald"}, "timeBasedDrops": list(drops)}


@fall("der Geduldszähler läuft gleich schnell, egal wie viele Kanäle dieselbe Aktion haben, und übersteht Neustarts")
def geduld():
    df, uhr, _, fragen = filter_mit([aktion("lang", drop(60))])
    geschaut, andere = kanal("a"), [kanal(f"k{i}") for i in range(9)]
    fragen(geschaut)
    minuten = 0
    while "lang" in geschaut.stream.campaigns_ids and minuten < 400:
        for s in andere:  # Abfragen der anderen Kanäle verteilen sich über die zwei Minuten
            uhr[0] += 12
            fragen(s)
        uhr[0] += 12
        minuten += 2
        geschaut.stream.minute_watched += 2
        fragen(geschaut)
        if minuten == 60 and hasattr(df, "sichern"):  # Neustart mittendrin
            df.sichern(sofort=True)
            df._fortschritt.clear(), df._letzte_minuten.clear()
            geschaut.stream.minute_watched = 0
            df._laden()
    assert 88 <= minuten <= 92, minuten
    # Nach dem nächsten Neustart belegt dieselbe Aktion nicht noch mal 90 Minuten lang den Platz
    df.sichern(sofort=True)
    df._fortschritt.clear(), df._letzte_minuten.clear()
    df._laden()
    assert fragen(kanal("neu")) == []
    # Zwei gleichzeitig geschaute Kanäle zählen nicht doppelt
    df._fortschritt.clear(), df._letzte_minuten.clear()
    x, y = kanal("x"), kanal("y")
    fragen(x), fragen(y)
    for _ in range(20):
        uhr[0] += 120
        for s in (x, y):
            s.stream.minute_watched += 2
            fragen(s)
    assert 39 <= df._fortschritt["lang"][2] <= 41, df._fortschritt


@fall("lehnt Twitch die Drops-Abfrage ab, frieren alte Aktionen nicht ein, und es gibt eine Warnung")
def eingefroren():
    bald = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(echte_zeit() + 600))
    df, uhr, antwort, fragen = filter_mit([aktion("bald-vorbei", drop(60, ende=bald)), aktion("lang", drop(60))])
    df.datetime = type("Uhr", (df.datetime,), {"now": classmethod(lambda cls, tz=None: cls.fromtimestamp(uhr[0], tz))})
    s = kanal("a")
    assert fragen(s) == ["bald-vorbei", "lang"] and s.drops_condition() is True
    antwort[0] = {"errors": [{"message": "PersistedQueryNotFound"}]}
    uhr[0] += 120
    assert fragen(s) == ["bald-vorbei", "lang"], "ein kurzer Aussetzer ändert nichts"
    uhr[0] += 600
    assert fragen(s) == ["lang"] and [a["id"] for a, _ in df.laufende(s)] == ["lang"]
    uhr[0] += 1300
    assert s.drops_condition() is False, "auch wenn gar nicht mehr gefragt wird"
    assert fragen(s) == [] and df.laufende(s) == []
    warnungen = [m for m in meldungen if m[0] == "WARNING"]
    assert len(warnungen) == 1 and "PersistedQueryNotFound" in warnungen[0][2], warnungen
    antwort[0] = {"data": {"channel": {"viewerDropCampaigns": [aktion("lang", drop(60))]}}}
    assert fragen(s) == ["lang"] and s.drops_condition() is True


@fall("ein Kanal, dessen Wiedergabe Twitch verweigert, macht seinen Platz frei und bekommt später eine neue Chance")
def verweigert():
    bibliothek()
    import requests
    import plaetze
    from TwitchChannelPointsMiner.classes.Settings import Priority
    netz_weg = [False]

    class Antwort:
        def __init__(self, code=200, text="", url=""):
            self.status_code, self.text, self.url = code, text, url

    def get(url, **kw):
        if netz_weg[0]:
            raise requests.ConnectionError("weg")
        if "usher" in url:
            return Antwort(403) if "/gesperrt" in url else Antwort(200, f"#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=2\nhttps://v/{url.rsplit('/', 1)[1]}\n", url)
        n = int(time.time() / 2)
        return Antwort(200, "".join(f"#EXTINF:2,\nhttps://v/s{i}.ts\n" for i in range(n - 5, n)), url)

    requests.get, requests.post = get, lambda *_, **__: Antwort(204)
    requests.Session = lambda: SimpleNamespace(get=get, head=lambda *_, **__: Antwort(), close=lambda: None)
    token = {"data": {"streamPlaybackAccessToken": {"signature": "s", "value": "v"}}}
    antworten = lambda art, v: {} if netz_weg[0] else token if art == "PlaybackAccessToken" else live("x")  # noqa: E731
    kanaele = [kanal("gesperrt"), kanal("gut"), kanal("ersatz")]
    kanaele[0].stream.campaigns_ids = ["c"]  # hätte sogar Drop-Vorrang
    t = neuer_twitch(antworten)
    plaetze.verbinden(SimpleNamespace(streamers=kanaele, priority=[Priority.ORDER]))
    geschaut = schauen(t, kanaele, [Priority.ORDER], 50 * MINUTE)

    def zwischen(a, b):
        return {n for t, n in geschaut if a * MINUTE <= t < b * MINUTE}

    assert zwischen(0, 4) == {"gesperrt", "gut"}
    assert zwischen(7, 19) == {"gut", "ersatz"}, "der Platz bleibt blockiert"
    assert "gesperrt" in zwischen(20, 23), "keine zweite Chance"
    assert zwischen(28, 39) == {"gut", "ersatz"}
    assert sum("gesperrt: Twitch gibt" in m[2] for m in meldungen) in (2, 3)

    # Neuer Stream: sofort wieder dabei. Und dieselbe Auswahl wie die Anzeige
    import hls_playback
    s = kanaele[0]
    hls_playback._trouble["gesperrt"] = {"stream": s.stream.broadcast_id, "since": 0, "last": 0, "until": time.time() + 900}
    assert plaetze.auswahl(kanaele, [Priority.ORDER]).keys() == {1, 2} and s.drops_condition() is False
    s.stream.broadcast_id = "neu"
    assert plaetze.auswahl(kanaele, [Priority.ORDER]).keys() == {0, 1}

    # Ist nur die eigene Verbindung weg, verliert niemand seinen Platz
    netz_weg[0] = True
    hls_playback._trouble.clear()
    geschaut = schauen(neuer_twitch(antworten), kanaele, [Priority.ORDER], 20 * MINUTE)
    assert zwischen(0, 20) == {"gesperrt", "gut"}, zwischen(0, 20)


# --- 10. Anmeldung im Panel -----------------------------------------------
def panel_laden():
    import tempfile
    ordner = Path(tempfile.mkdtemp())
    for n in ("config/runtime", "analytics"):
        (ordner / n).mkdir(parents=True)
    os.environ.update(CONFIG_DIR=str(ordner / "config"), ANALYTICS_DIR=str(ordner / "analytics"))
    import app as panel
    return panel, (ordner / "config/initial_password.txt").read_text().strip()


KOPF = {"headers": {"X-Miner-UI": "1"}, "base_url": "https://localhost"}


@fall("gleichzeitige Anmeldeversuche umgehen die Grenze nicht, Angemeldete sperrt niemand aus")
def passwort():
    panel, richtig = panel_laden()
    geprueft, gleichzeitig, gerade, sperre = [], [0], [0], threading.Lock()
    echt = panel.check_password_hash

    def langsam(hash_, wort):
        with sperre:
            gerade[0] += 1
            gleichzeitig[0] = max(gleichzeitig[0], gerade[0])
            geprueft.append(wort)
        echt_schlafen(0.15)
        with sperre:
            gerade[0] -= 1
        return echt(hash_, wort)

    panel.check_password_hash = langsam
    ich = panel.app.test_client()
    assert ich.post("/api/login", json={"password": richtig}, **KOPF).status_code == 200
    geprueft.clear()
    ergebnisse = []

    def raten(i):
        ergebnisse.append(panel.app.test_client().post("/api/login", json={"password": f"falsch{i}"}, **KOPF).status_code)

    for runde in range(4):
        faeden = [threading.Thread(target=raten, args=(runde * 10 + i,)) for i in range(10)]
        [f.start() for f in faeden], [f.join() for f in faeden]
    assert gleichzeitig[0] <= 2 and len(geprueft) <= 5, (gleichzeitig, len(geprueft))
    assert set(ergebnisse) == {403, 429} and ergebnisse.count(403) == len(geprueft) == 5
    # Fremde sind jetzt gesperrt, auch mit dem richtigen Passwort. Wer angemeldet ist, nicht
    assert panel.app.test_client().post("/api/login", json={"password": richtig}, **KOPF).status_code == 429
    neu = "ein neues Passwort"
    assert ich.post("/api/password", json={"current": richtig, "new": neu}, **KOPF).status_code == 200
    # Auch eine Sitzung darf nicht endlos raten, und nach der Sperre geht es wieder
    codes = [ich.post("/api/password", json={"current": "falsch", "new": neu}, **KOPF).status_code for _ in range(7)]
    assert codes == [403] * 5 + [429] * 2, codes
    uhr = echte_zeit() + 301
    panel.time = SimpleNamespace(time=lambda: uhr, sleep=time.sleep)
    assert panel.app.test_client().post("/api/login", json={"password": neu}, **KOPF).status_code == 200
    assert panel.fails.keys() <= {"angemeldet"}


# --- 11. Drops einlösen ---------------------------------------------------
@fall("ein eingelöster Drop steht erst nach dem Erfolg im Protokoll und nur einmal")
def einloesen():
    run = bibliothek()
    import drops_stand
    from TwitchChannelPointsMiner.classes.entities import Campaign, Drop
    antwort, wuensche = [{}], []

    def eintrag(nummer, start="2020-01-01T00:00:00.123456789Z", **mehr):
        return {"id": nummer, "name": f"Drop {nummer}", "benefitEdges": [{"benefit": {"name": f"Hut {nummer}"}}], "requiredMinutesWatched": 30, "startAt": start,
                "endAt": "2099-01-01T00:00:00Z", "self": {"hasPreconditionsMet": True, "currentMinutesWatched": 30, "dropInstanceID": f"i{nummer}", "isClaimed": False}, **mehr}

    drops = [eintrag(1)]
    zeiten = {"2026-12-20T18:03:12Z", "2026-12-20T18:03:12.1Z", "2026-12-20T18:03:12.123Z", "2026-12-20T18:03:12.123456789Z"}
    for modul in (Campaign, Drop):
        assert len({modul.parse_datetime(z) for z in zeiten}) == 1

    def antworten(art, v):
        if art == "Inventory":
            return {"data": {"currentUser": {"inventory": {"dropCampaignsInProgress": [{"id": "c", "timeBasedDrops": drops}], "completedRewardCampaigns": None, "gameEventDrops": schatz}}}}
        wuensche.append(v)
        return antwort[0]

    schatz = [{"id": "alt", "name": "Alter Hut", "lastAwardedAt": "2026-12-01T00:00:00Z", "game": None}]
    t = neuer_twitch(antworten)
    time.sleep = lambda s: None
    stand = drops_stand.DropsStand(run)
    stand.inventar_laden(t)  # allererster Lauf
    claims = lambda: [m for m in meldungen if m[1] == "DROP_CLAIM"]  # noqa: E731
    warnungen = lambda: [m for m in meldungen if m[0] == "WARNING"]  # noqa: E731
    for ablehnung in ({}, {"data": {"claimDropRewards": None}}, {"data": {"claimDropRewards": {"status": "DROP_INSTANCE_INELIGIBLE"}}}):
        antwort[0] = ablehnung
        for _ in range(3):
            t.claim_all_drops_from_inventory()
    assert len(wuensche) == 9 and not claims(), claims()
    assert len(warnungen()) == 1 and "Hut 1" in warnungen()[0][2], warnungen()
    # Ein unlesbarer Eintrag vorn hält die anderen nicht auf
    drops[:] = [eintrag(9, start=None), eintrag(1), eintrag(2)]
    antwort[0] = {"data": {"claimDropRewards": {"status": "ELIGIBLE_FOR_ALL"}}}
    for _ in range(2):
        t.claim_all_drops_from_inventory()
    assert len(claims()) == 2 and all(m[2].startswith("Claim ") for m in claims()), claims()
    # Kurz darauf nennt das Inventar beide als erhalten, dazu einen, den der Miner nicht eingelöst hat
    schatz += [{"id": n, "name": n, "lastAwardedAt": "2026-12-27T00:00:00Z", "game": None} for n in ("Hut 1", "Hut 2", "Von selbst")]
    stand.inventar_laden(t)
    assert [m[2] for m in claims()[2:]] == ["Drop erhalten: Von selbst"], claims()
    # Schon woanders abgeholt: kein Fehler, aber auch keine Meldung
    antwort[0], drops[:] = {"data": {"claimDropRewards": {"status": "DROP_INSTANCE_ALREADY_CLAIMED"}}}, [eintrag(5)]
    t.claim_all_drops_from_inventory()
    assert len(claims()) == 3 and len(warnungen()) == 1
    schatz.append({"id": "5", "name": "Hut 5", "lastAwardedAt": "2026-12-27T01:00:00Z", "game": None})
    stand.inventar_laden(t)
    assert claims()[-1][2] == "Drop erhalten: Hut 5"


# --- 12. und 13. Punkte-Tagebuch ------------------------------------------
def buch_mit_uhr(name):
    import tempfile
    import ledger
    tag = ["2026-12-21T12:00:00"]
    echt = ledger.datetime
    ledger.datetime = type("Uhr", (echt,), {"now": classmethod(lambda cls, tz=None: cls.fromisoformat(tag[0]).replace(tzinfo=tz))})
    ordner = Path(tempfile.mkdtemp()) / name
    return ledger, ledger.Ledger(ordner), tag, ordner


def lauf(start, punkte, kanal="a"):
    return {"started": start, "streamers": [{"name": kanal, "gained": punkte, "history": {"WATCH": {"amount": punkte, "counter": punkte // 10}}}]}


ZONE = "Europe/Berlin"


@fall("geht die Uhr zurück, zählt das Tagebuch nichts doppelt und überschreibt keinen Tag")
def uhr_zurueck():
    ledger, buch, tag, ordner = buch_mit_uhr("points")

    def runde(alte, jetzt):  # wie book_points in app.py
        try:
            buch.finish(alte, ZONE, jetzt["started"])
        except TypeError:  # frühere Fassung
            buch.finish(alte, ZONE)
        buch.update(jetzt, ZONE)

    a, b = lauf(1000, 50), lauf(900, 30)  # b lief später, aber mit zurückgestellter Uhr
    runde([], a)
    for _ in range(5):
        runde([a], b)
    assert buch.rows(None)[0]["a"]["watch"] == [80, 8], buch.rows(None)
    c = lauf(950, 10)
    for _ in range(3):  # zwischen zwei Blicken: b endet mit etwas mehr, c beginnt
        runde([a, lauf(900, 40)], c)
    assert buch.rows(None)[0]["a"]["watch"] == [100, 10], buch.rows(None)
    neu = ledger.Ledger(ordner)
    neu.finish([a, lauf(900, 40)], ZONE)
    assert neu.rows(None)[0]["a"]["watch"] == [100, 10]
    # Der Tag springt über Mitternacht und zurück: nichts geht verloren, nichts wird überschrieben
    tag[0] = "2026-12-22T00:05:00"
    runde([a, b], lauf(950, 20))
    tag[0] = "2026-12-21T23:55:00"
    runde([a, b], lauf(950, 30))
    assert buch.now["day"] == "2026-12-22" and buch.rows(1)[0]["a"]["watch"] == [20, 2]
    tag[0] = "2026-12-22T00:01:00"
    runde([a, b], lauf(950, 40))
    assert buch.rows(None)[0]["a"]["watch"] == [130, 13] and buch.rows(1)[0]["a"]["watch"] == [30, 3], buch.rows(None)
    # Nach dem Einschalten ging die Uhr Jahre vor, dann stellt sie sich: nicht bis dahin hängen bleiben
    tag[0] = "2031-01-01T00:00:00"
    runde([a, b], lauf(950, 50))
    tag[0] = "2026-12-22T09:00:00"
    runde([a, b], lauf(950, 60))
    assert buch.now["day"] == "2026-12-22" and buch.rows(1)[0]["a"]["watch"] == [40, 4], (buch.now, buch.rows(1))


@fall("gestoppt über Mitternacht: „Heute“ ist leer, die Zeiträume stimmen")
def mitternacht():
    _, buch, tag, _ = buch_mit_uhr("points")
    buch.update({"started": None, "streamers": []}, ZONE)
    assert buch.rows(None) == ({}, None), "noch nie gelaufen"
    buch.update(lauf(1000, 12340), ZONE)  # Montag
    assert buch.rows(1)[0]["a"]["watch"][0] == 12340
    gestoppt = {"started": None, "streamers": [{"name": "a", "gained": 0, "history": {}}]}
    buch.update(gestoppt, ZONE)
    assert buch.rows(1)[0]["a"]["watch"][0] == 12340, "am selben Tag bleibt alles stehen"
    tag[0] = "2026-12-24T08:00:00"  # Donnerstag
    buch.update(gestoppt, ZONE)
    assert buch.rows(1)[0] == {} and buch.daily(7)["today"] == "2026-12-24", buch.daily(7)
    assert buch.rows(7)[0]["a"]["watch"][0] == 12340 and buch.daily(7)["days"]["2026-12-21"]["watch"][0] == 12340
    tag[0] = "2026-12-28T08:00:00"
    buch.update(gestoppt, ZONE)
    assert buch.rows(7)[0] == {} and buch.rows(30)[0]["a"]["watch"][0] == 12340
    buch.update(lauf(2000, 10), ZONE)
    assert buch.rows(1)[0]["a"]["watch"] == [10, 1]


# --- Kleineres ------------------------------------------------------------
@fall("das gespeicherte Matrix-Passwort geht nie an einen anderen Server")
def matrix():
    panel, richtig = panel_laden()
    mc, verschickt = panel.mc, []
    panel.notify.send_test = lambda name, werte: verschickt.append((name, werte)) or None
    web = panel.app.test_client()
    web.post("/api/login", json={"password": richtig}, **KOPF)
    einst = mc.validate({"username": "ich"})[0]
    einst["notifications"]["matrix"].update(enabled=True, username="u", password="GEHEIM", homeserver="matrix.org", room_id="!r")
    einst["notifications"]["pushover"].update(enabled=True, userkey="GEHEIM", token="GEHEIM")
    mc.write_json(str(panel.SETTINGS), einst)
    formular = mc.mask(einst)["notifications"]["matrix"]
    test = lambda **mehr: web.post("/api/notify/matrix/test", json={**formular, **mehr}, **KOPF)  # noqa: E731
    assert test().status_code == 200 and verschickt.pop()[1]["password"] == "GEHEIM"
    assert test(homeserver=" Matrix.org ").status_code == 200 and verschickt.pop()
    for ziel in ("boese.example", "", None):
        antwort = test(homeserver=ziel)
        assert antwort.status_code == 422 and not verschickt, (ziel, verschickt)
    assert "anderen Server" in test(homeserver="boese.example").get_json()["fields"]["notifications.matrix.password"]
    ohne = {k: v for k, v in formular.items() if k != "homeserver"}
    einst["notifications"]["matrix"]["homeserver"] = "privat.example"
    mc.write_json(str(panel.SETTINGS), einst)
    assert web.post("/api/notify/matrix/test", json=ohne, **KOPF).status_code == 422 and not verschickt
    assert test(homeserver="boese.example", password="neues").status_code == 200 and verschickt.pop()[1]["password"] == "neues"
    # Beim Speichern genauso: sonst meldete sich der Miner dort an
    gelesen = web.get("/api/settings", base_url="https://localhost").get_json()
    gelesen["settings"]["notifications"]["matrix"]["homeserver"] = "boese.example"
    antwort = web.put("/api/settings", json=gelesen, **KOPF)
    assert antwort.status_code == 422 and "anderen Server" in antwort.get_json()["fields"]["notifications.matrix.password"]
    # Dienste mit festem Ziel sind davon nicht betroffen
    assert web.post("/api/notify/pushover/test", json=mc.mask(einst)["notifications"]["pushover"], **KOPF).status_code == 200
    assert verschickt.pop()[1]["token"] == "GEHEIM"


@fall("fehlende settings.json und volle Platte halten weder Herzschlag noch Stopp auf")
def steuerung():
    run = bibliothek()
    mc = run.mc
    einst = mc.validate({"username": "ich"})[0]
    mc.write_json(str(run.SETTINGS), einst)
    beendet, signale = [], []
    run.os = SimpleNamespace(**{n: getattr(os, n) for n in dir(os) if not n.startswith("__")})
    run.os.kill, run.os._exit = lambda *a: signale.append(a), lambda code: beendet.append(code) or sys.exit()
    time.sleep = lambda s: echt_schlafen(min(s, 0.01))
    run.state.applier = run.Applier(einst)
    run.SETTINGS.unlink()
    laeuft = threading.Event()
    laeuft.set()
    faden = threading.Thread(target=run.watch, args=({}, laeuft), daemon=True)
    faden.start()
    run.STATE.unlink(missing_ok=True)
    assert warte(run.STATE.exists, 3), "kein Herzschlag ohne settings.json"
    echt_schlafen(0.3)
    assert sum("Einstellungen" in m[2] for m in meldungen) == 1, meldungen
    # Volle Platte: nichts lässt sich mehr schreiben
    echt_schreiben, mc.write_json = mc.write_json, lambda *_, **__: (_ for _ in ()).throw(OSError(28, "No space left on device", f"/tmp/{echte_zeit()}"))
    meldungen.clear()
    echt_schlafen(0.5)
    assert faden.is_alive() and len(meldungen) <= 3, meldungen
    run.state.set(status="running")  # darf auch anderswo nicht werfen
    run.CONTROL.write_text('["unsinn"]')
    echt_schlafen(0.1)
    assert faden.is_alive()
    run.CONTROL.write_text('{"paused": true}')
    assert warte(lambda: beendet, 5) and signale, "Stopp wirkt bei voller Platte nicht"
    mc.write_json = echt_schreiben


@fall("ein abgelaufener Anmeldecode führt zu einem frischen statt für immer stehen zu bleiben")
def anmeldecode():
    bibliothek()
    from datetime import datetime, timedelta, timezone
    from TwitchChannelPointsMiner.classes import TwitchLogin as modul
    uhr = [datetime.now(timezone.utc)]
    modul.datetime = SimpleNamespace(now=lambda tz=None: uhr[0])

    def schlafen(s):
        uhr[0] += timedelta(seconds=s)
        if uhr[0] > ende:
            raise SystemExit("der tote Code bleibt stehen")

    ende, modul.sleep = uhr[0] + timedelta(hours=2), schlafen
    login = modul.TwitchLogin("c", "d", "ich", "UA")
    modul.TwitchLogin.send_oauth_request = lambda self, url, daten: SimpleNamespace(status_code=200 if url.endswith("device") else 400, json=lambda: {
        "device_code": "x", "user_code": "ABCDEFGH", "interval": 5, "expires_in": 1800})
    try:
        login.login_flow()
        raise AssertionError("kein Fehler")
    except RuntimeError as e:
        assert "abgelaufen" in str(e)


# --- Ablauf ---------------------------------------------------------------
if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--einzeln":
        FAELLE[sys.argv[2]][1]()
        os._exit(0)
    schlecht = 0
    for name in sys.argv[1:] or FAELLE:
        for ort in ("config", "logs"):  # jeder Fall beginnt leer
            subprocess.run(["sh", "-c", f"rm -rf {ort}/*"], cwd="/app", check=True)
        try:
            p = subprocess.run([sys.executable, __file__, "--einzeln", name], cwd="/app", capture_output=True, text=True, timeout=60)
            grund = "" if p.returncode == 0 else (p.stderr.strip().splitlines() or [f"Code {p.returncode}"])[-1][:300]
        except subprocess.TimeoutExpired:
            grund = "hängt"
        schlecht += bool(grund)
        print("FEHLT" if grund else "OK", FAELLE[name][0], f"[{name}] {grund}" if grund else "")
        if grund and os.environ.get("AUSFUEHRLICH"):
            print(p.stderr[-3000:])
    print("ALLES OK" if not schlecht else f"{schlecht} FEHLER")
    sys.exit(bool(schlecht))
