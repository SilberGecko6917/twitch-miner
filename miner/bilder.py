# -*- coding: utf-8 -*-
"""
Bilder: lädt Profilbilder und Drop-Bilder im Hintergrund nach config/bilder/. Das Panel liefert sie nur aus.

So braucht der Browser keine fremde Adresse, und Twitch erfährt nicht, wann jemand das Panel öffnet.
Geladen wird nur von HOST über https, ohne Weiterleitungen, mit Zeit- und Größenlimit, eins nach dem anderen.
Was kein PNG, JPEG oder WebP ist, wird verworfen.

Wird in run.py gestartet.
"""
import hashlib
import logging
import os
import re
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

import requests

import miner_config as mc

ORDNER = Path(__file__).resolve().parent / "config" / "bilder"
AVATARE, DROPS, STAND = ORDNER / "avatare", ORDNER / "drops", ORDNER / "stand.json"

HOST = "static-cdn.jtvnw.net"
GRENZE = 1024 * 1024
ZEITLIMIT = (5, 10)          # Verbindung, Warten auf Daten
HOECHSTDAUER = 30            # Sekunden für ein ganzes Bild
ABSTAND = 1.0                # Sekunden zwischen zwei Bildern
FRISCH = 7 * 86400           # Profilbilder nach einer Woche neu prüfen
NACH_FEHLER = 6 * 3600
BLOCK = 50                   # Kanäle je Abfrage
UNBENUTZT = 90 * 86400       # danach fliegen Bilder raus, die niemand mehr braucht

logger = logging.getLogger("TwitchChannelPointsMiner.bilder")
_lock = threading.Lock()
_wuensche = {}  # Adresse eines Drop-Bilds -> frühester nächster Versuch


def erlaubt(url):
    try:
        teile = urlsplit(url)
        return (teile.scheme == "https" and teile.hostname == HOST and teile.port in (None, 443)
                and teile.username is None and teile.password is None)
    except (ValueError, TypeError, AttributeError):
        return False


def laden(url, ziel):
    """Lädt ein Bild. True, wenn es danach geprüft unter ziel liegt."""
    if not erlaubt(url):
        return False
    ende, daten = time.monotonic() + HOECHSTDAUER, b""
    try:
        with requests.get(url, stream=True, timeout=ZEITLIMIT, allow_redirects=False) as antwort:
            if antwort.status_code != 200:
                return False
            for stueck in antwort.iter_content(16384):
                daten += stueck
                if len(daten) > GRENZE or time.monotonic() > ende:
                    return False
    except (requests.RequestException, OSError):
        return False
    if mc.image_type(daten) is None:
        return False
    fd, tmp = tempfile.mkstemp(dir=ziel.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(daten)
        os.replace(tmp, ziel)
    except BaseException:
        os.unlink(tmp)
        raise
    return True


def drop_bild(url):
    """Pfad auf dem eigenen Server oder None. Fehlt das Bild noch, wird es im Hintergrund geholt."""
    if not erlaubt(url):
        return None
    name = hashlib.sha256(url.encode()).hexdigest()[:32]
    if (DROPS / name).is_file():
        return f"/dropimg/{name}"
    with _lock:
        _wuensche.setdefault(url, 0)
    return None


class Bilder:
    def __init__(self, run):
        self.run = run
        gelesen = mc.read_json(str(STAND), {})
        self.stand = gelesen if isinstance(gelesen, dict) else {}  # Kanal -> {url, naechste}

    def kanaele(self):
        """Namen aus dem Zustand fürs Panel: ohne stillgelegte Kanäle und nur gültige."""
        with self.run.state.lock:
            zeilen = list(self.run.state.data["streamers"])
        return [z["name"] for z in zeilen if mc.NAME.fullmatch(z["name"])]

    def adressen(self, twitch, namen):
        """Fragt die Adressen der Profilbilder ab. None, wenn Twitch nicht antwortet."""
        liste = ", ".join(f'"{n}"' for n in namen)  # nur Buchstaben, Ziffern und _, siehe kanaele()
        antwort = twitch.post_gql_request({
            "operationName": "Profilbilder", "variables": {},
            "query": "query Profilbilder { users(logins: [%s]) { login profileImageURL(width: 150) } }" % liste})
        nutzer = ((antwort or {}).get("data") or {}).get("users")
        if nutzer is None:
            return None
        return {(u.get("login") or "").lower(): u.get("profileImageURL") for u in nutzer if u}

    def avatare(self, twitch, namen):
        """Holt fällige Profilbilder, höchstens einen Block. False bei einem Fehler."""
        jetzt = time.time()
        faellig = [n for n in namen if self.stand.get(n, {}).get("naechste", 0) <= jetzt
                   or self.stand[n].get("url") and not (AVATARE / n).is_file()][:BLOCK]
        if not faellig:
            return True
        adressen = self.adressen(twitch, faellig)
        if adressen is None:
            return False
        for name in faellig:
            url, alt = adressen.get(name), self.stand.get(name, {})
            da = (AVATARE / name).is_file()
            if url and not (da and url == alt.get("url")):
                da = laden(url, AVATARE / name)
                time.sleep(ABSTAND)
            self.stand[name] = {"url": url if da else None, "naechste": jetzt + (FRISCH if da or not url else NACH_FEHLER)}
        mc.write_json(str(STAND), self.stand)
        return True

    def drops(self):
        jetzt = time.time()
        with _lock:
            offen = [u for u, ab in _wuensche.items() if ab <= jetzt]
        for url in offen:
            geladen = laden(url, DROPS / hashlib.sha256(url.encode()).hexdigest()[:32])
            with _lock:
                if geladen:
                    _wuensche.pop(url, None)
                else:
                    _wuensche[url] = jetzt + NACH_FEHLER
            time.sleep(ABSTAND)

    def aufraeumen(self, namen):
        """Entfernt alte Bilder von Kanälen und Drops, die nirgends mehr vorkommen."""
        liste = self.run.RUNTIME / "drops.json"
        text = liste.read_text(encoding="utf-8") if liste.is_file() else ""
        gebraucht = set(namen) | set(re.findall(r"/dropimg/([0-9a-f]{32})", text))
        for datei in [*AVATARE.iterdir(), *DROPS.iterdir()]:
            if datei.name not in gebraucht and time.time() - datei.stat().st_mtime > UNBENUTZT:
                datei.unlink(missing_ok=True)
                self.stand.pop(datei.name, None)

    def schleife(self):
        naechste = aufraeumen = 0
        while True:
            time.sleep(10)
            miner = self.run.state.miner
            try:
                if miner is None or not miner.running or not self.run.ready(miner):
                    continue
                namen = self.kanaele()
                self.drops()
                if time.time() >= naechste and not self.avatare(miner.twitch, namen):
                    naechste = time.time() + 3600
                if time.time() >= aufraeumen:
                    if aufraeumen:
                        self.aufraeumen(namen)
                    aufraeumen = time.time() + 86400
            except Exception as fehler:  # Bilder sind Beiwerk, der Miner läuft auch ohne
                naechste = time.time() + 3600
                logger.debug(f"Bilder: {fehler!r}")


def starten(run):
    for ordner in (ORDNER, AVATARE, DROPS):
        ordner.mkdir(parents=True, exist_ok=True)
        for rest in ordner.glob(".tmp-*"):  # von einem abgebrochenen Lauf
            rest.unlink(missing_ok=True)
    threading.Thread(target=Bilder(run).schleife, name="Bilder", daemon=True).start()
