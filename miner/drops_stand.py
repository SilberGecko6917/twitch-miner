# -*- coding: utf-8 -*-
"""
Drops-Stand: schreibt config/runtime/drops.json für die Seite „Drops“ im Panel.

- active: Drops, die auf den Live-Kanälen gerade durch Zuschauen zu holen sind. Das weiß der Drops-Filter schon.
- available: Belohnungen (Reward Campaigns), für die Zuschauen reicht und die noch nicht geschafft sind.
- earned: erhaltene Drops und geschaffte Belohnungen aus dem Inventar. Geschafft heißt nur, dass die Zuschauzeit
  reicht. Den Code holt man auf Twitch selbst ab, und ob das schon passiert ist, verrät Twitch nicht.
Belohnungen und Inventar werden höchstens alle ABFRAGEN Sekunden neu geladen.
Neue Funde werden einmal gemeldet. Fällt Twitch aus, bleibt der letzte Stand stehen.

Wird in run.py gestartet.
"""
import copy
import logging
import re
import textwrap
import threading
import time

import bilder
import drops_filter
import miner_config as mc
from TwitchChannelPointsMiner.classes.Settings import Events
from TwitchChannelPointsMiner.classes.Twitch import Twitch
from TwitchChannelPointsMiner.constants import GQLOperations

ABFRAGEN = 5 * 60
SCHREIBEN = 30
HOECHSTENS = 60
VIELE = 5  # so viele neue auf einmal sind kein Fund, sondern ein nachgeladener Bestand
ABHOLEN = "https://www.twitch.tv/drops/inventory"
# „Watch 15 minutes of /kanalname to earn …“, aber weder und/oder noch Adressen und Pfade
KANAL = re.compile(r"(?<![\w/.:\-])/([a-z0-9_]{3,25})(?![\w/]|\.\w)", re.I)
EINGELOEST = 3600  # so lange nach dem Einlösen durch den Miner gilt ein neuer Drop als schon gemeldet
KEIN_KANAL = {"drops", "directory", "downloads", "inventory", "settings", "turbo"}

logger = logging.getLogger("TwitchChannelPointsMiner.drops_stand")

_eingeloest = {}  # Name -> wann der Miner ihn selbst eingelöst und das schon gemeldet hat
_claim_drop = Twitch.claim_drop


def claim_drop(self, drop):
    erfolg = _claim_drop(self, drop)
    if erfolg and (drop.drop_instance_id, logging.INFO) in self.drops_reported:
        for name in (drop.name, *drop.benefit.split(", ")):
            _eingeloest[name.casefold()] = time.time()
    return erfolg


Twitch.claim_drop = claim_drop


def _unix(text):
    try:
        return round(drops_filter.zeit(text).timestamp())
    except (TypeError, ValueError, AttributeError):
        return None


def _spiel(eintrag):
    return (eintrag.get("game") or {}).get("displayName") or None


def _bild(url):
    return url if isinstance(url, str) else None


def _bild_der_belohnung(aktion, belohnung):
    return _bild((belohnung.get("thumbnailImage") or {}).get("image1xURL") or (aktion.get("image") or {}).get("image1xURL"))


def _adresse(url):
    """Abholadresse für die Oberfläche. Nur https, sonst die Seite, auf der alles liegt."""
    return url if isinstance(url, str) and re.match(r"https://[^\s/]", url) else ABHOLEN


def kanaele(text):
    namen = [n.lower() for n in KANAL.findall(text or "")]
    return [n for n in dict.fromkeys(namen) if n not in KEIN_KANAL]


def angebote(aktionen):
    """Laufende Belohnungen, für die reines Zuschauen genügt."""
    zeilen, jetzt = [], time.time()
    for a in aktionen:
        ziel = (a or {}).get("unlockRequirements") or {}
        if not (ziel.get("minuteWatchedGoal") or 0) > 0 or ziel.get("subsGoal"):
            continue
        beginn, ende = _unix(a.get("startsAt")), _unix(a.get("endsAt"))
        if beginn and beginn > jetzt or ende and ende <= jetzt:
            continue
        for b in a.get("rewards") or [{}]:
            zeilen.append({
                "id": a.get("id"), "bild": _bild_der_belohnung(a, b), "campaign": a.get("name") or "Aktion",
                "reward": b.get("name") or a.get("name") or "Belohnung", "game": _spiel(a),
                "required": ziel["minuteWatchedGoal"], "ends_at": ende, "channels": kanaele(a.get("summary")),
                "text": textwrap.shorten(a.get("summary") or "", 300, placeholder=" …"),
            })
    return zeilen


def aus_inventar(inventar):
    """Macht aus dem Inventar je Art eine Liste. None heißt: Twitch hat dazu nichts geliefert."""
    drops, aktionen = inventar.get("gameEventDrops"), inventar.get("completedRewardCampaigns")
    if drops is not None:
        drops = [{"key": f"drop:{d.get('id')}", "name": d.get("name") or "Drop", "campaign": None, "game": _spiel(d),
                  "at": _unix(d.get("lastAwardedAt")), "kind": "drop", "claimed": True, "url": None, "bild": _bild(d.get("imageURL"))}
                 for d in drops if d]
        for d in drops:
            d["sort"] = d["at"] or 0
    if aktionen is not None:
        aktionen = [{"key": f"belohnung:{a.get('id')}:{b.get('id') or b.get('name')}", "name": b.get("name") or a.get("name") or "Belohnung",
                     "campaign": a.get("name"), "game": _spiel(a), "at": None, "kind": "belohnung", "claimed": None,
                     "url": _adresse(b.get("redemptionURL")), "bild": _bild_der_belohnung(a, b), "aktion": a.get("id"),
                     # Wann sie fertig war, sagt Twitch nicht. Zum Sortieren reicht der Beginn der Aktion
                     "sort": _unix(a.get("startsAt")) or 0}
                    for a in aktionen if a for b in a.get("rewards") or [{}]]
    return {"drop": drops, "belohnung": aktionen}


def fortschritt(inventar):
    """Drop-ID -> geschaute Minuten, falls das Inventar laufende Aktionen nennt (meist tut es das nicht)."""
    return {d["id"]: (d.get("self") or {}).get("currentMinutesWatched") or 0
            for a in inventar.get("dropCampaignsInProgress") or [] for d in a.get("timeBasedDrops") or [] if d.get("id")}


class DropsStand:
    def __init__(self, run):
        self.run, self.datei = run, run.RUNTIME / "drops.json"
        gelesen = mc.read_json(str(self.datei), {})
        gelesen = gelesen if isinstance(gelesen, dict) else {}
        self.updated = gelesen.get("updated")
        self.erhalten = gelesen.get("bestand") or []  # wie earned, dazu key, sort und die echte Bildadresse
        self.angebot = gelesen.get("angebot") or []  # wie available, dazu id und die echte Bildadresse
        self.bekannt = {e["key"]: e["at"] for e in self.erhalten} if "bestand" in gelesen else None
        self.geschrieben = None

    def inventar_laden(self, twitch):
        """Fragt das Inventar ab. False, wenn Twitch nichts Brauchbares liefert."""
        antwort = twitch.post_gql_request(copy.deepcopy(GQLOperations.Inventory))
        inventar = (((antwort or {}).get("data") or {}).get("currentUser") or {}).get("inventory")
        if not inventar:
            return False
        drops_filter.inventar(fortschritt(inventar))
        neu = []
        for art, liste in aus_inventar(inventar).items():
            alt = [e for e in self.erhalten if e["kind"] == art]
            neu += alt if liste is None else liste
            if liste is not None:
                self.melden(liste, bool(alt))
        self.bekannt = {**(self.bekannt or {}), **{e["key"]: e["at"] for e in neu}}
        self.erhalten = sorted(neu, key=lambda e: e["sort"], reverse=True)
        self.updated = time.time()
        return True

    def angebot_laden(self, twitch):
        """Fragt ab, welche Belohnungen es gerade gibt. dropCampaigns ist dort für diese Anmeldung immer leer."""
        antwort = twitch.post_gql_request(copy.deepcopy(GQLOperations.ViewerDropsDashboard))
        aktionen = ((antwort or {}).get("data") or {}).get("rewardCampaignsAvailableToUser")
        if aktionen is not None:
            self.angebot = angebote(aktionen)

    def verfuegbar(self):
        """Noch nicht Geschafftes, zuerst was auf Kanälen aus der eigenen Liste geht."""
        geschafft = {e.get("aktion") for e in self.erhalten if e["kind"] == "belohnung"}
        eigene = {z["name"] for z in self.run.state.data["streamers"]}
        zeilen = [{**{k: a[k] for k in ("campaign", "reward", "game", "required", "ends_at", "channels", "text")},
                   "image": bilder.drop_bild(a["bild"]), "followed": bool(eigene & set(a["channels"]))}
                  for a in self.angebot if a["id"] not in geschafft and (a["ends_at"] or 10**12) > time.time()]
        return sorted(zeilen, key=lambda z: (not z["followed"], z["ends_at"] or 10**12))

    def melden(self, liste, bestand):
        """Merkt sich, wann Belohnungen auftauchten, und meldet neue Funde. Beim allerersten Lauf ist alles alt."""
        neu = [e for e in liste if self.bekannt is not None and (
            e["key"] not in self.bekannt or e["kind"] == "drop" and (e["at"] or 0) > (self.bekannt[e["key"]] or 0))]
        if len(neu) > VIELE and not bestand:
            neu = []
        for e in liste:
            if e["kind"] == "belohnung":
                e["at"] = round(time.time()) if e in neu else (self.bekannt or {}).get(e["key"])
                e["sort"] = e["at"] or e["sort"]
        for e in neu:
            if e["kind"] == "drop" and time.time() - _eingeloest.pop(e["name"].casefold(), 0) < EINGELOEST:
                continue  # steht schon als „Claim …“ im Protokoll
            was = "Drop erhalten" if e["kind"] == "drop" else "Belohnung geschafft, auf Twitch abholen"
            zusatz = e["game"] or e["campaign"]
            logger.info(f"{was}: {e['name']}" + (f" ({zusatz})" if zusatz else ""),
                        extra={"emoji": ":package:", "event": Events.DROP_CLAIM})
        if neu:
            drops_filter.erhalten([e["name"] for e in neu])

    def aktive(self, miner):
        """Je Aktion der Kanal, der gerade geschaut wird, sonst der oberste in der Liste."""
        geschaut = {p["name"] for p in self.run.state.data.get("slots", [])}
        zeilen, gesehen = [], set()
        for s in sorted(list(miner.streamers), key=lambda s: (s.username not in geschaut, drops_filter.position(s.username))):
            for aktion, drops in drops_filter.laufende(s):
                if aktion["id"] in gesehen:
                    continue
                gesehen.add(aktion["id"])
                for drop in drops:
                    vorteil = ((drop.get("benefitEdges") or [{}])[0] or {}).get("benefit") or {}
                    zeilen.append({
                        "campaign": aktion["name"], "game": _spiel(aktion), "name": drop["name"],
                        "required": drop["requiredMinutesWatched"],
                        "minutes": drops_filter.minuten(drop) or None,  # 0 hieße: Twitch verrät nichts
                        "channel": s.username, "ends_at": _unix(drop["endAt"]),
                        "image": bilder.drop_bild(_bild(vorteil.get("imageAssetURL"))),
                    })
        return zeilen

    def schreiben(self, miner):
        oben = [{**{k: e[k] for k in ("name", "campaign", "game", "at", "kind", "claimed", "url")}, "image": bilder.drop_bild(e["bild"])}
                for e in self.erhalten[:HOECHSTENS]]
        daten = {"updated": self.updated, "active": self.aktive(miner), "available": self.verfuegbar(), "earned": oben,
                 "angebot": self.angebot, "bestand": self.erhalten}
        if self.bekannt is None:  # noch nie geladen: Der erste Lauf steht noch aus
            del daten["bestand"]
        if daten != self.geschrieben:
            mc.write_json(str(self.datei), daten)
            self.geschrieben = copy.deepcopy(daten)

    def schleife(self):
        naechste = (self.updated or 0) + ABFRAGEN  # gilt auch über einen Neustart hinweg
        while True:
            time.sleep(SCHREIBEN)
            miner = self.run.state.miner
            try:
                if miner is None or not miner.running or not self.run.ready(miner):
                    continue
                if time.time() >= naechste:
                    naechste = time.time() + ABFRAGEN
                    self.inventar_laden(miner.twitch)
                    self.angebot_laden(miner.twitch)
                self.schreiben(miner)
            except Exception as fehler:
                logger.error(f"Drops-Stand: {fehler!r}")


def starten(run):
    threading.Thread(target=DropsStand(run).schleife, name="Drops-Stand", daemon=True).start()
