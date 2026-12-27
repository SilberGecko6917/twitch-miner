# -*- coding: utf-8 -*-
"""
Kanal-Sync: hält die Kanalliste im laufenden Betrieb aktuell, ohne Neustart.

- Alle PRUEFEN_ALLE Sekunden wird die Follow-Liste von Twitch geladen.
- Änderungen an der Kanalliste in der Weboberfläche gelten nach wenigen Sekunden.

Der Miner greift aus mehreren Threads ohne Sperre über Positionen auf die Kanalliste zu.
Deshalb wird sie hier nie kürzer: Neue Kanäle kommen dazu, entfernte werden nur stillgelegt
(sie zählen als offline und lösen nichts mehr aus) und verschwinden beim nächsten Neustart ganz.

Wird in run.py gestartet.
"""
import logging
import random
import threading
import time

import drops_filter
import miner_config as mc
from TwitchChannelPointsMiner.classes.Chat import ChatPresence, ThreadChat
from TwitchChannelPointsMiner.classes.entities.PubsubTopic import PubsubTopic
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer
from TwitchChannelPointsMiner.classes.Exceptions import StreamerDoesNotExistException
from TwitchChannelPointsMiner.classes.Settings import FollowersOrder
from TwitchChannelPointsMiner.classes.Twitch import Twitch

PRUEFEN_ALLE = 60 * 60
NACH_FEHLER = 5 * 60

logger = logging.getLogger("TwitchChannelPointsMiner.kanal_sync")

_still = set()  # Namen der stillgelegten Kanäle


def _sperren(klasse, methode):
    """Lässt eine Methode für stillgelegte Kanäle nichts mehr tun."""
    original = getattr(klasse, methode)

    def geprueft(self, *args, **kwargs):
        ziel = self if isinstance(self, Streamer) else args[0]
        if getattr(ziel, "streamer", ziel).username in _still:
            return None
        return original(self, *args, **kwargs)

    setattr(klasse, methode, geprueft)


class KanalSync:
    def __init__(self, run):
        self.run = run
        self.unbekannt = set()  # Namen, die es auf Twitch nicht gibt (nur einmal melden)
        self.follows = []

    # --- Was soll laufen? -------------------------------------------------
    def einstellungen(self):
        neu, fehler = mc.validate(mc.read_json(str(self.run.SETTINGS), {}) or {})
        return None if fehler else neu

    def follows_laden(self, miner, einst):
        """Lädt die Follow-Liste. False bei einem Fehler, dann bleibt die alte gültig."""
        if not einst["followers"]:
            return True
        namen = miner.twitch.get_followers(order=FollowersOrder[einst["followers_order"]])
        # None ist ein Fehler. Eine plötzlich leere Liste ist verdächtig und ändert auch nichts,
        # solange Kanäle da sind. Wer noch niemandem folgt, wartet hier einfach weiter
        if namen is None or not namen and (self.follows or any(s.username not in _still for s in miner.streamers)):
            return False
        self.follows = namen
        return True

    def soll(self, einst):
        """Gewünschte Kanäle in der richtigen Reihenfolge, wie beim Start des Miners."""
        aus = set(einst["blacklist"]) | {s["username"] for s in einst["streamers"] if not s["enabled"]}
        namen = [s["username"] for s in einst["streamers"]]
        if einst["followers"]:
            namen += self.follows
        return [n for n in dict.fromkeys(namen) if n not in aus]

    # --- Änderungen übernehmen --------------------------------------------
    def stilllegen(self, streamer):
        _still.add(streamer.username)
        if streamer.is_online:
            streamer.is_online, streamer.offline_at = False, time.time()
        streamer.leave_chat()
        logger.info(f"Kanal entfernt: {streamer.username}", extra={"emoji": ":heavy_minus_sign:"})

    def chat_anlegen(self, miner, streamer):
        if streamer.settings.chat != ChatPresence.NEVER and streamer.irc_chat is None:
            streamer.irc_chat = ThreadChat(
                miner.username, miner.twitch.twitch_login.get_auth_token(), streamer.username)

    def hinzufuegen(self, miner, name, einst):
        run = self.run
        werte = run.effective(einst, name)
        kanal_id = miner.twitch.get_channel_id(name)

        umbenannt = next((s for s in miner.streamers if s.channel_id == kanal_id), None)
        if umbenannt is not None:  # gleicher Kanal, neuer Name
            alt = umbenannt.username
            umbenannt.username = name
            umbenannt.streamer_url = umbenannt.streamer_url.rsplit("/", 1)[0] + "/" + name
            umbenannt.irc_chat = None
            with run.state.lock:  # neu zählen, sonst landen die alten Punkte doppelt im Tagebuch
                umbenannt.history = {}
                punkte = umbenannt.channel_points
                miner.original_streamers[miner.streamers.index(umbenannt)] = punkte if punkte >= 0 else None
            _still.discard(alt)
            self.chat_anlegen(miner, umbenannt)
            logger.info(f"Kanal umbenannt: {alt} heißt jetzt {name}")
            return umbenannt

        streamer = Streamer(name, settings=run.streamer_settings(werte))
        streamer.channel_id = kanal_id
        self.chat_anlegen(miner, streamer)
        streamer.channel_points = -1
        miner.twitch.load_channel_points_context(streamer)
        if streamer.channel_points < 0:  # sonst gälte der ganze Punktestand später als "verdient"
            raise RuntimeError("Punktestand nicht geladen")

        # Erst abonnieren, dann eintragen: Applier hält den Miner sonst kurz für "lädt noch"
        miner.ws_pool.submit(PubsubTopic("video-playback-by-id", streamer=streamer))
        for schalter, thema in run.TOPICS.items():
            if werte[schalter]:
                miner.ws_pool.submit(PubsubTopic(thema, streamer=streamer))
        if werte["make_predictions"]:
            nutzer = PubsubTopic("predictions-user-v1", user_id=miner.twitch.twitch_login.get_user_id())
            if str(nutzer) not in run.topics(miner):
                miner.ws_pool.submit(nutzer)

        with run.state.lock:  # beide Listen gehören zusammen, die Oberfläche liest sie gemeinsam
            miner.original_streamers.append(streamer.channel_points)
            miner.streamers.append(streamer)
        logger.info(f"Neuer Kanal: {name} ({streamer.channel_points} Punkte)",
                    extra={"emoji": ":heavy_plus_sign:"})
        return streamer

    def sortieren(self, miner, soll):
        """Bringt die Kanäle in die gewünschte Reihenfolge, stillgelegte ans Ende."""
        rang = {n: i for i, n in enumerate(soll)}
        aktiv = [rang[s.username] for s in miner.streamers if s.username in rang]
        if aktiv != sorted(aktiv):
            with self.run.state.lock:
                paare = sorted(zip(miner.streamers, miner.original_streamers),
                               key=lambda p: rang.get(p[0].username, len(rang)))
                # Gleiche Länge, gleiches Listenobjekt: kein Thread greift ins Leere
                miner.original_streamers[:] = [start for _, start in paare]
                miner.streamers[:] = [s for s, _ in paare]
        with drops_filter._lock:
            drops_filter._reihenfolge.clear()
            drops_filter._reihenfolge.update(rang)

    def abgleichen(self, miner, einst):
        """Gibt True zurück, wenn alles übernommen wurde."""
        soll, komplett = self.soll(einst), True
        gewollt = set(soll)
        for streamer in list(miner.streamers):
            if streamer.username not in gewollt and streamer.username not in _still:
                self.stilllegen(streamer)

        vorhanden = {s.username: s for s in miner.streamers}
        for name in soll:
            if not miner.running:
                return False
            streamer = vorhanden.get(name)
            if streamer is not None and name not in _still:
                continue
            try:
                if streamer is not None:
                    _still.discard(name)
                    self.chat_anlegen(miner, streamer)
                    logger.info(f"Kanal wieder aktiv: {name}", extra={"emoji": ":heavy_plus_sign:"})
                else:
                    time.sleep(random.uniform(0.3, 0.7))
                    streamer = self.hinzufuegen(miner, name, einst)
                    self.unbekannt.discard(name)
                miner.twitch.check_streamer_online(streamer)
            except StreamerDoesNotExistException:
                if name not in self.unbekannt:
                    self.unbekannt.add(name)
                    logger.info(f"Kanal {name} gibt es nicht oder er ist gesperrt")
            except Exception as fehler:  # ein Kanal darf die anderen nicht aufhalten
                komplett = False
                logger.error(f"Kanal {name} konnte nicht übernommen werden: {fehler!r}")
        self.sortieren(miner, soll)
        self.run.start_drops(miner)
        return komplett

    # --- Ablauf -----------------------------------------------------------
    def schleife(self):
        run, versucht, naechste, erste = self.run, None, 0, True
        while True:
            time.sleep(3)
            miner = run.state.miner
            try:
                if miner is None or not miner.running or (erste and not run.ready(miner)):
                    continue
                einst = self.einstellungen()
                if einst is None:
                    continue
                liste = run.kanalliste(einst)
                if liste == versucht and time.time() < naechste:
                    continue
                versucht, naechste = liste, time.time() + NACH_FEHLER
                geladen = self.follows_laden(miner, einst)
                if not geladen:
                    logger.warning("Follow-Liste konnte nicht geladen werden, die Kanäle bleiben wie sie sind")
                    if erste:
                        continue
                if self.abgleichen(miner, einst) and geladen:
                    leer = not self.soll(einst)
                    if erste:
                        logger.info(
                            "Noch keine Kanäle: Der Miner wartet, bis du auf Twitch jemandem folgst oder im Panel "
                            "einen Kanal einträgst" if leer else
                            f"Kanal-Sync aktiv: {len(self.soll(einst))} Kanäle, Follow-Liste wird alle "
                            f"{PRUEFEN_ALLE // 60} Minuten geprüft", extra={"emoji": ":arrows_counterclockwise:"})
                    erste, naechste = False, time.time() + (NACH_FEHLER if leer else PRUEFEN_ALLE)
            except Exception:
                naechste = time.time() + NACH_FEHLER
                logger.exception("Kanal-Sync fehlgeschlagen, nächster Versuch folgt")


def starten(run):
    """run ist das geladene Modul run.py."""
    for name in ("check_streamer_online", "make_predictions", "update_raid", "claim_moment",
                 "contribute_to_community_goals"):
        _sperren(Twitch, name)
    _sperren(Streamer, "toggle_chat")

    # Die Oberfläche soll stillgelegte Kanäle nicht mehr zeigen ...
    zeilen = run.State._streamers
    run.State._streamers = lambda self: [z for z in zeilen(self) if z["name"] not in _still]

    # ... und für Änderungen an der Kanalliste keinen Neustart mehr verlangen
    bereiche = run.restart_part
    run.kanalliste = lambda einst: bereiche(einst)["Kanalliste"]
    run.restart_part = lambda einst: {k: v for k, v in bereiche(einst).items() if k != "Kanalliste"}

    threading.Thread(target=KanalSync(run).schleife, name="Kanal-Sync", daemon=True).start()
