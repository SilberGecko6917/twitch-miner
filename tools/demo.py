#!/usr/bin/env python3
"""Startet das Panel mit erfundenen Daten: ohne Miner, ohne Twitch, ohne Netz.

    python tools/demo.py --port 9443                 # https://127.0.0.1:9443
    python tools/demo.py --port 8080 --http          # ohne Zertifikatswarnung
    python tools/demo.py --status loading            # auch login, abgelehnt, paused, error, offline, leer
    python tools/demo.py --hell --passwort           # helle Ansicht, mit Anmeldeseite

Alles liegt in einem temporären Ordner und ist danach weg. Fehlt Flask, startet sich die Demo
in einem Wegwerf-Container mit dem Image des Miners (oder dem aus der Umgebungsvariable MINER_IMAGE).
Start, Stopp, Neustart und das Speichern von Einstellungen funktionieren wie beim echten Miner.
"""
import argparse
import hashlib
import importlib.util
import json
import logging
import math
import os
import random
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time
import zlib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

REPO = Path(__file__).resolve().parent.parent
IMAGES = ["twitch-miner:lokal", "rdavidoff/twitch-channel-points-miner-v2:2.0.7"]  # selbst gebaut, sonst das Original
STATUS = ["running", "loading", "login", "abgelehnt", "paused", "error", "offline", "leer"]
ZONE = ZoneInfo("Europe/Berlin")
USER, PASSWORD = "demo_konto", "demo-passwort"
DAYS, MINUTE, HOUR, DAY = 30, 60, 3600, 86400

NAMES = """
nebelfux moorkauz tintenwal kupferkrabbe sternenimker wolkenschmied mondgurke zuckerdrache
pixelpilzin funkelmolch bergkobold_tv regenrabe lavalamm kristallkiwi donnerdachs staubsocke
frostfalter glitzergnom rostritter seifenblitz tundratoni quarkquelle zebrazauber federfels
murmelmarder lichterlok wattwurmine dosendino kompottkapitaen trommeltaube waldwichtelin
schleifenschlange knusperkauz aschenaal bernsteinbiber faltenfisch himbeerhexe kaktuskurt
laternenluchs nudelnarwal oktavius_rex plumpsack_pia rumpelrobbe salbeisalamander ein_sehr_langer_name_25__
""".split()
GAMES = ["Nebelwald Online", "Kettenreaktor II", "Just Chatting", "Sternenhafen", "Turmbau zu Bagel",
         "Schleichfischer", "Asphaltkönige", "Rätselwerft"]
TITLES = ["Endgegner Nummer drei, heute klappt es bestimmt", "Gemütlicher Abend mit Tee und Fragen",
          "24 Stunden wach bleiben | Tag 1 | !regeln !uhr", "Erster Blick auf das neue Update",
          "Wir bauen eine Stadt aus Brot", "Ranglisten-Aufstieg oder Untergang", "Koop mit Freunden",
          "Speedrun-Übung, bitte nicht klopfen", "Drops sind AN! Neue Saison, neue Klasse"]
QUESTIONS = [("Schaffen wir den Endgegner?", ["Ja, locker", "Niemals"]),
             ("Wer gewinnt die Runde?", ["Team Blau", "Team Pink"]),
             ("Mehr als 20 Punkte?", ["Mehr", "Weniger"]),
             ("Wie oft fällt er runter?", ["0 bis 3", "4 bis 9", "10 oder öfter"])]
CAMPAIGNS = [  # Aktion, Spiel, Drops mit Minuten
    ("Nebelwald Saison 4", GAMES[0], [("Laternenhut", 30), ("Moosmantel", 120), ("Nebelross", 240)]),
    ("Hafenfest", GAMES[3], [("Leuchtboje", 60)]),
]
EARNED = [("Laternenhut", GAMES[0]), ("Rostiger Anker", GAMES[3]), ("Funkenspur", GAMES[1]),
          ("Goldener Bagel", GAMES[4]), ("Angelhut", GAMES[5]), ("Neonfelgen", GAMES[6]),
          ("Kettenkrone", GAMES[1]), ("Mondsegel", GAMES[3])]
REWARDS = [("Drei Monate Musik gratis", "Klangwolke Sommeraktion"), ("10 % auf Kopfhörer", "Ohrwurm Herbstaktion")]
AVAILABLE = [  # Aktion, Belohnung, Spiel, Minuten, Tage, Kanäle, Text
    ("Brezelbräu Eiszeit", "Frostbrezel-Emote", GAMES[4], 15, 3, ["moorkauz"],
     "While supplies last! Watch 15 minutes of /moorkauz streaming Turmbau zu Bagel to earn the Frostbrezel reward!"),
    ("Kissenburg-Wochen", "20 % auf Kuscheldecken", None, 60, 12, [],
     "Schau 60 Minuten einen beliebigen Kanal und sichere dir einen Gutschein für die gemütlichste Decke des Jahres."),
    ("Raketensaft Finale", "Goldener Strohhalm", GAMES[1], 30, 1, ["saftladen_live", "kanal_ohne_dach"],
     "Watch 30 minutes of /saftladen_live or /kanal_ohne_dach during the finals to unlock the Goldener Strohhalm badge."),
]
WEIGHTS = {"watch": "WATCH", "claim": "CLAIM", "streak": "WATCH_STREAK", "raid": "RAID", "bets": "PREDICTION"}


# --- Bilder ---------------------------------------------------------------
def png(seed, size=150, mark="grid"):
    """Ein kleines Muster als PNG, nur mit der Standardbibliothek."""
    rng = random.Random(seed)
    hue = rng.random()
    top, bottom = color(hue, .55, .62), color(hue + .12, .6, .32)
    ink = color(hue + .5, .35, .92)
    cells = [[rng.random() < .5 for _ in range(3)] for _ in range(5)]
    rows = bytearray()
    for y in range(size):
        rows.append(0)
        t = y / size
        ground = [round(a + (b - a) * t) for a, b in zip(top, bottom)]
        for x in range(size):
            if mark == "grid":
                cx, cy = int((x / size - .15) / .14), int((y / size - .15) / .14)
                on = (x / size >= .15 and y / size >= .15 and cx < 5 and cy < 5
                      and cells[cy][cx if cx < 3 else 4 - cx])
            else:  # Raute mit Loch, für Drops
                d = abs(x / size - .5) + abs(y / size - .5)
                on = .16 < d < .36
            rows += bytes(ink if on else ground)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(rows), 6)) + chunk(b"IEND", b""))


def color(h, s, v):
    i, f = int(h * 6) % 6, h * 6 - int(h * 6)
    p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    return [round(c * 255) for c in [(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)][i]]


def millify(n):
    """Zahlen wie im Protokoll des Miners: 12.34k"""
    for limit, unit in ((1e9, "B"), (1e6, "M"), (1e3, "k")):
        if abs(n) >= limit:
            return f"{n / limit:.2f}".rstrip("0").rstrip(".") + unit
    return str(n)


# --- Die erfundene Welt ---------------------------------------------------
class Channel:
    def __init__(self, name, number, rng):
        self.name, self.id = name, str(4100000 + number * 7919)
        self.points = rng.choice([0, 340, 2100, 5200, 18400, 41000]) + rng.randrange(900)
        self.online, self.stream, self.since = False, None, None
        self.title = self.game = self.viewers = None
        self.series, self.annotations = [], []
        self.history, self.start = {}, self.points

    def __str__(self):
        return f"Streamer(username={self.name}, channel_id={self.id}, channel_points={millify(self.points)})"

    def go_live(self, rng, game=None, now=None):
        self.online, self.stream = True, str(rng.randrange(10**11))
        self.game, self.title = game or rng.choice(GAMES), rng.choice(TITLES)
        self.viewers, self.since = int(math.exp(rng.uniform(2.5, 9.6))), now

    def gain(self, amount, kind, t):
        self.points += amount
        entry = self.history.setdefault(WEIGHTS[kind], {"counter": 0, "amount": 0})
        entry["counter"] += 1
        entry["amount"] += amount
        self.mark(t, {"PREDICTION": "Prediction"}.get(WEIGHTS[kind], WEIGHTS[kind].replace("_", " ").title()))

    def mark(self, t, reason):
        self.series.append({"x": int(t) * 1000, "y": self.points, "z": reason})

    def note(self, t, text, tone):
        self.annotations.append({"borderColor": tone, "x": int(t) * 1000,
                                 "label": {"style": {"color": "#000", "background": tone}, "text": text}})


class World:
    """Erzeugt 30 Tage Vergangenheit und spielt danach den laufenden Miner."""

    def __init__(self, config, analytics, status):
        self.config, self.analytics, self.status = config, analytics, status
        self.rng = random.Random(20261)
        self.now = time.time()
        self.started, self.uptime = self.now - 6.4 * HOUR, self.now - 12.3 * DAY
        self.channels = [Channel(n, i, self.rng) for i, n in enumerate(NAMES)]
        self.days, self.events, self.bets = {}, [], []
        self.counts = {"WIN": 0, "LOSE": 0, "REFUND": 0, "FAILED": 0, "SKIPPED": 0}
        self.slots, self.since_status = [], self.now
        self.control = {}

    # --- Vergangenheit ----------------------------------------------------
    def log(self, t, text, event=None, level="INFO"):
        self.events.append({"id": 0, "t": t, "level": level, "event": event, "msg": text})

    def book(self, t, channel, kind, amount, count=1):
        day = datetime.fromtimestamp(t, ZONE).date().isoformat()
        row = self.days.setdefault(day, {}).setdefault(channel.name, {}).setdefault(kind, [0, 0])
        row[0] += amount
        row[1] += count

    def earn(self, t, channel, kind, amount):
        channel.gain(amount, kind, t)
        self.book(t, channel, kind, amount)
        reason = WEIGHTS[kind]
        self.log(t, f"+{amount} → {channel} - Reason: {reason}.", f"GAIN_FOR_{reason}")
        if kind == "streak":
            channel.note(t, f"+{amount} - WATCH_STREAK", "#45c1ff")

    def bet(self, t, channel):
        rng, (title, options) = self.rng, self.rng.choice(QUESTIONS)
        event = (f"EventPrediction(event_id={rng.getrandbits(64):016x}, streamer={channel}, title={title})")
        if channel.points < 2000:
            self.log(t, f"{channel} have only {channel.points} channel points and the minimum for bet is: 20000", "BET_FILTERS")
            self.counts["SKIPPED"] += 1
            return
        self.log(t, f"Place the bet after: {rng.randrange(60, 280)}.0s for: {event}", "BET_START")
        t += 110
        self.log(t, f"Going to complete bet for {event}", "BET_GENERAL")
        if rng.random() < .3:
            self.log(t, f"Skip betting for the event {event}", "BET_FILTERS")
            self.log(t, "Skip settings FilterCondition(by=TOTAL_USERS, where=LTE, value=800), "
                        f"current value is: {rng.randrange(801, 9000)}", "BET_FILTERS")
            self.counts["SKIPPED"] += 1
            return
        stake, pick = max(10, min(4000, channel.points // 20)), rng.randrange(len(options))
        shade = "BLUE" if pick == 0 else "PINK"
        self.log(t, f"Place {millify(stake)} channel points on: {options[pick]} ({shade}), Points: 84.2k, "
                    f"Users: 312 (64.1%), Odds: 1.72 (58.14%)", "BET_GENERAL")
        if rng.random() < .05:
            self.log(t, "Failed to place bet, error: NOT_ENOUGH_POINTS", "BET_FAILED", "ERROR")
            self.counts["FAILED"] += 1
            return
        channel.note(t, f"Decision: {pick} - {title}", "#ffe045")
        t += rng.randrange(300, 1500)
        result = rng.choices(["WIN", "LOSE", "REFUND"], [52, 42, 6])[0]
        net = {"WIN": round(stake * rng.uniform(.3, 2.4)), "LOSE": -stake, "REFUND": 0}[result]
        action = {"WIN": "Gained", "LOSE": "Lost", "REFUND": "Refunded"}[result]
        gain = f"{'+' if net >= 0 else ''}{millify(net)}"
        channel.gain(net, "bets", t)
        self.book(t, channel, "bets", net)
        if result != "REFUND":
            channel.note(t, title, "#36b535" if result == "WIN" else "#ff4545")
        self.log(t, f"{event} - Decision: {pick}: {options[pick]} ({shade}) - Result: {result}, {action}: {gain}", f"BET_{result}")
        self.counts[result] += 1
        self.bets.append({"t": t, "streamer": channel.name, "title": title, "pick": options[pick],
                          "result": result, "gain": gain})

    def session(self, t, channel, minutes):
        """Einmal zuschauen: Streak, Zuschauen alle 5 Minuten, Bonus alle 15."""
        rng, end = self.rng, t + minutes * MINUTE
        channel.go_live(rng, now=t)
        self.log(t, f"{channel} is Online!", "STREAMER_ONLINE")
        t += 40
        if rng.random() < .7:
            self.earn(t + 6 * MINUTE, channel, "streak", rng.choice([300, 350, 400, 450]))
        step = 0
        while (t := t + 5 * MINUTE) < min(end, self.now - 30):
            step += 1
            self.earn(t, channel, "watch", 10)
            if step % 3 == 0:
                self.log(t + 2, f"Claiming the bonus for {channel}!", "BONUS_CLAIM")
                self.earn(t + 3, channel, "claim", 50)
            if step % 9 == 4 and rng.random() < .22 and t < self.now - 1800:
                self.bet(t + 5, channel)
        if rng.random() < .25 and t < self.now - 60:
            self.log(t, f"Joining raid from {channel} to {rng.choice(NAMES)}!", "JOIN_RAID")
            self.earn(t + 8, channel, "raid", 250)
        if end < self.now:
            channel.online = False
            self.log(end, f"{channel} is Offline!", "STREAMER_OFFLINE")

    def past(self):
        rng, begin = self.rng, self.now - DAYS * DAY
        for c in self.channels:
            c.mark(begin, "Watch")
        plan = []
        for slot in range(2):
            t = begin + slot * 900
            while t < self.now - 20 * MINUTE:
                length = rng.randrange(25, 260)
                hour = datetime.fromtimestamp(t, ZONE).hour
                if 4 <= hour < 10 and rng.random() < .8:  # morgens ist kaum jemand live
                    t += 90 * MINUTE
                    continue
                plan.append((t, rng.choices(self.channels, [60 - i for i in range(len(self.channels))])[0], length))
                t += length * MINUTE + rng.randrange(30, 900)
        reset = False
        for t, channel, length in sorted(plan, key=lambda p: p[0]):
            if not reset and t >= self.started:
                reset = self.restart_counters()
            self.session(t, channel, min(length, (self.now - t) / MINUTE + 1))
        if not reset:
            self.restart_counters()
        for c in self.channels:
            c.online = False
            c.series.sort(key=lambda p: p["x"])
        self.extras()

    def restart_counters(self):
        for c in self.channels:
            c.history, c.start = {}, c.points
        return True

    def extras(self):
        """Alles, was im Protokoll sonst noch vorkommt."""
        a, b, c = self.channels[:3]
        s, n = self.started, self.now
        for t, text in ((s - 90, "CTRL+C Detected! Please wait just a moment!"), (s, "Twitch Channel Points Miner v2-2.0.7 (fork by rdavydov)"),
                        (s + 1, "Start session: '0d0e0f00-demo-demo-demo-000000000000'"), (s + 3, "Load 37 followers from your profile!"),
                        (s + 4, f"Loading data for {len(NAMES)} streamers. Please wait..."),
                        (s + 95, f"Kanal-Sync aktiv: {len(NAMES)} Kanäle, Follow-Liste wird alle 60 Minuten geprüft"),
                        (n - 5 * HOUR, "Watchtime-Drop gefunden, bekommt Vorrang: Nebelwald Saison 4"),
                        (n - 3 * HOUR, "Neuer Kanal: himbeerhexe (0 Punkte)"), (n - 2 * HOUR, "Neue Einstellungen übernommen"),
                        (n - 1.5 * HOUR, "Join IRC Chat: #moorkauz")):
            self.log(t, text)
        self.log(n - 9 * HOUR, "Error with GQLOperations (ChannelPointsContext): Read timed out. (read timeout=20)", level="ERROR")
        self.log(n - 8.5 * HOUR, "Follow-Liste konnte nicht geladen werden, die Kanäle bleiben wie sie sind", level="WARNING")
        self.log(n - 4.2 * HOUR, f"Claiming the moment for {b}!", "MOMENT_CLAIM")
        self.log(n - 2.2 * HOUR, f"wolkenfan at #{a.name} wrote: @{USER} schön, dass du da bist!", "CHAT_MENTION")
        self.log(n - 3.4 * HOUR, f"{c} is streaming Stream(title=Drops sind AN!, game={GAMES[0]}, tags=Deutsch)", "DROP_STATUS")
        self.log(n - 3.4 * HOUR, "Drop: Drop(id=demo, name=Laternenhut, benefit=Laternenhut, minutes_required=30)", "DROP_STATUS")
        self.log(n - 3.1 * HOUR, "Claim Drop(id=demo, name=Laternenhut, benefit=Laternenhut, minutes_required=30)", "DROP_CLAIM")
        self.log(n - 3.0 * HOUR, "Drop erhalten: Laternenhut (Nebelwald Online)", "DROP_CLAIM")
        self.log(n - 5.5 * HOUR, "Belohnung geschafft, auf Twitch abholen: Drei Monate Musik gratis (Klangwolke Sommeraktion)", "DROP_CLAIM")
        self.log(n - 7 * HOUR, "Failed to place bet, error: NOT_ENOUGH_POINTS", "BET_FAILED", "ERROR")
        title, options = QUESTIONS[2]
        self.log(n - 6 * HOUR, f"EventPrediction(event_id=demo, streamer={b}, title={title}) - Decision: 0: {options[0]} (BLUE) - "
                               "Result: REFUND, Refunded: +0", "BET_REFUND")
        self.counts["REFUND"] += 1
        self.bets.append({"t": n - 6 * HOUR, "streamer": b.name, "title": title, "pick": options[0], "result": "REFUND", "gain": "+0"})

    # --- Dateien ----------------------------------------------------------
    def save_past(self, mc):
        points, runtime = self.config / "points", self.config / "runtime"
        points.mkdir()
        today = datetime.fromtimestamp(self.now, ZONE).date().isoformat()
        for day, data in self.days.items():
            if day != today:
                mc.write_json(str(points / f"{day}.json"), data)
        seen = {c.name: self.totals(c) for c in self.channels if c.history}
        mc.write_json(str(points / "current.json"), {"session": self.started, "seen": seen, "day": today,
                                                     "data": self.days.get(today, {})})
        self.events.sort(key=lambda e: e["t"])
        recent = [e for e in self.events if e["t"] > self.now - 3 * DAY][-2800:]
        for number, e in enumerate(recent, 4001):
            e["id"] = number
        self.next_id = 4001 + len(recent)
        with open(runtime / "events.jsonl", "w", encoding="utf-8") as f:
            f.writelines(json.dumps(e, ensure_ascii=False) + "\n" for e in recent)
        self.bets.sort(key=lambda b: b["t"])
        mc.write_json(str(points / "bets.json"), {"last": self.next_id - 1, "since": self.now - DAYS * DAY,
                                                  "counts": {k: v for k, v in self.counts.items() if v}, "rows": self.bets[-500:]})
        folder = self.analytics / USER
        folder.mkdir()
        for c in self.channels:
            self.save_channel(c)

    def save_channel(self, c):
        path = self.analytics / USER / f"{c.name}.json"
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"series": c.series, "annotations": c.annotations}), encoding="utf-8")
        os.replace(tmp, path)

    @staticmethod
    def totals(c):
        kinds = {v: k for k, v in WEIGHTS.items()}
        return {kinds[r]: [h["amount"], h["counter"]] for r, h in c.history.items()}

    def save_images(self):
        faces, drops = self.config / "bilder/avatare", self.config / "bilder/drops"
        faces.mkdir(parents=True)
        drops.mkdir()
        for i, name in enumerate(NAMES):
            if i % 11 != 7:  # ein paar ohne Bild: dafür braucht die Oberfläche einen Ersatz
                (faces / name).write_bytes(png(name, 96))
        for name in {n for _, _, d in CAMPAIGNS for n, _ in d} | {n for n, _ in EARNED[:-1]} | {REWARDS[0][0], AVAILABLE[0][1], AVAILABLE[1][1]}:
            (drops / image_hash(name)).write_bytes(png(name, 96, "raute"))

    def save_drops(self, mc):
        def picture(name):
            return f"/dropimg/{image_hash(name)}" if (self.config / "bilder/drops" / image_hash(name)).exists() else None

        now, active = time.time(), []
        order = [s["channel"] for s in self.slots] + self.channels  # geschaute zuerst
        for campaign, game, drops in CAMPAIGNS:
            channel = next((c for c in order if c.online and c.game == game), None)
            for name, required in drops if channel else []:
                if name != "Laternenhut":
                    active.append({"campaign": campaign, "game": game, "name": name, "required": required,
                                   "minutes": 22 if name == "Leuchtboje" else None, "channel": channel.name,
                                   "ends_at": self.now + (9 if game == GAMES[0] else 2) * DAY, "image": picture(name)})
        earned = [{"name": n, "campaign": None, "game": g, "at": self.now - (3 * HOUR if not i else i * 3.7 * DAY),
                   "kind": "drop", "claimed": True, "url": None, "image": picture(n)} for i, (n, g) in enumerate(EARNED)]
        earned[2:2] = [{"name": n, "campaign": c, "game": None, "at": self.now - 6 * DAY if not i else None, "kind": "belohnung",
                        "claimed": None, "url": "https://example.com/abholen", "image": picture(n)} for i, (n, c) in enumerate(REWARDS)]
        available = [{"campaign": c, "reward": r, "game": g, "required": m, "ends_at": self.now + d * DAY, "channels": names,
                      "text": text, "image": picture(r), "followed": any(n in NAMES for n in names)}
                     for c, r, g, m, d, names, text in AVAILABLE]
        mc.write_json(str(self.config / "runtime/drops.json"),
                      {"updated": now, "active": active, "available": available, "earned": earned})

    # --- Gegenwart --------------------------------------------------------
    def go_live(self):
        """Etwa ein Drittel ist live, zwei davon werden geschaut."""
        live = self.rng.sample(self.channels[2:], 13)
        for c, game in zip(live, [GAMES[0], GAMES[3], None]):
            c.go_live(self.rng, game, self.now - self.rng.randrange(20, 300) * MINUTE)
        for c in live[3:]:
            c.go_live(self.rng, None, self.now - self.rng.randrange(20, 300) * MINUTE)
        self.queue = sorted(live[1:], key=self.channels.index)
        self.slots = [self.slot(live[0], "drops", 96.4, 74), self.slot(self.queue.pop(0), "streak", 3.2, None)]
        self.swap_at = self.now + 180

    def slot(self, channel, reason, minutes, bonus_in):
        return {"channel": channel, "reason": reason, "since": time.time() - minutes * 60, "minutes": minutes,
                "bonus": time.time() + bonus_in if bonus_in else None, "watch": time.time() + self.rng.randrange(5, 20)}

    def live_event(self, text, event=None):
        row = {"id": self.next_id, "t": time.time(), "level": "INFO", "event": event, "msg": text}
        self.next_id += 1
        with open(self.config / "runtime/events.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def live_gain(self, slot, kind, amount):
        c = slot["channel"]
        c.gain(amount, kind, time.time())
        self.live_event(f"+{amount} → {c} - Reason: {WEIGHTS[kind]}.", f"GAIN_FOR_{WEIGHTS[kind]}")
        if kind == "streak":
            c.note(time.time(), f"+{amount} - WATCH_STREAK", "#45c1ff")
        self.save_channel(c)

    def tick(self, seconds):
        """Lässt die Welt ein paar Sekunden weiterlaufen. Punkte kommen öfter als in echt."""
        now, rng = time.time(), self.rng
        for c in self.channels:
            if c.online:
                c.viewers = max(3, round(c.viewers * rng.uniform(.985, 1.017)))
        for slot in self.slots:
            slot["minutes"] += seconds / 60
            if now >= slot["watch"]:
                slot["watch"] = now + rng.randrange(18, 34)
                self.live_gain(slot, "watch", 10)
            if slot["bonus"] and now >= slot["bonus"]:
                self.live_event(f"Claiming the bonus for {slot['channel']}!", "BONUS_CLAIM")
                self.live_gain(slot, "claim", 50)
                slot["bonus"] = now + 15 * MINUTE
        second = self.slots[1]
        if second["reason"] == "streak" and second["minutes"] >= 5 and "done" not in second:
            second["done"] = True
            self.live_gain(second, "streak", 350)
        if now >= self.swap_at:  # der zweite Platz wandert weiter
            self.swap_at = now + 180
            self.queue.append(second["channel"])
            reason = "order" if second["reason"] == "streak" else "streak"
            self.slots[1] = self.slot(self.queue.pop(0), reason, 1.1 if reason == "streak" else 41.7, 540 if reason == "order" else None)

    def rows(self, hidden=(), loaded=None):
        out, watched = [], {s["channel"].name for s in self.slots}
        for i, c in enumerate(self.channels):
            if c.name in hidden:
                continue
            ready = loaded is None or i < loaded
            live = c.online and ready
            out.append({"name": c.name, "online": live, "points": c.points if ready else 0,
                        "gained": c.points - c.start if loaded is None else 0,
                        "title": c.title if live else None, "game": c.game if live else None,
                        "viewers": c.viewers if live else None,
                        "history": c.history if loaded is None else {}, "watching": loaded is None and c.name in watched})
        return out

    def slot_rows(self):
        out = []
        for s in self.slots:
            c, drop = s["channel"], None
            if s["reason"] == "drops":
                drop = {"campaign": CAMPAIGNS[0][0], "name": "Moosmantel", "required": 120, "minutes": None}
            out.append({"name": c.name, "title": c.title, "game": c.game, "viewers": c.viewers, "since": s["since"],
                        "minutes": round(s["minutes"], 1), "reason": s["reason"],
                        "next_bonus_at": s["bonus"] if s["bonus"] and s["bonus"] > time.time() else None, "drop": drop})
        return out

    def state(self, mc, settings):
        hidden = set(settings["blacklist"]) | {s["username"] for s in settings["streamers"] if not s["enabled"]}
        now, elapsed = time.time(), time.time() - self.since_status
        out = {"status": self.status, "error": None, "login_problem": False, "login_code": None, "login_expires": None, "started": self.started,
               "uptime_since": self.uptime, "last_active": now, "applied_rev": self.applied, "username": USER, "pending": self.pending,
               "waiting": False, "total": len(NAMES), "progress": 99, "streamers": [], "slots": [], "heartbeat": now}
        if self.status == "running":
            out.update(streamers=self.rows(hidden), slots=self.slot_rows())
        elif self.status == "loading":
            progress = min(96, 58 + elapsed * self.speed)
            out.update(progress=round(progress), started=self.since_status, streamers=self.rows(hidden, loaded=int(len(NAMES) * (progress - 50) / 50)))
        elif self.status == "login":
            out.update(login_code="ABCD-EFGH", login_expires=self.since_status + 1800, streamers=[], progress=0, total=0)
        elif self.status == "abgelehnt":  # läuft noch, aber Twitch nimmt die Anmeldung nicht mehr an
            out.update(status="running", login_problem=True, streamers=[{**r, "watching": False} for r in self.rows(hidden)])
        elif self.status == "paused":
            out.update(started=None, total=0, progress=0,
                       streamers=[{**r, "online": False, "gained": 0, "history": {}, "watching": False,
                                   "title": None, "game": None, "viewers": None} for r in self.rows(hidden)])
        elif self.status in ("error", "leer"):
            text = ("username: Nur Buchstaben, Ziffern und _ (höchstens 25 Zeichen)." if self.status == "leer"
                    else "defaults.bet.percentage: Muss zwischen 1 und 100 liegen.")
            out.update(status="error", error=text, started=None, uptime_since=None, last_active=None, total=0, progress=0,
                       username=None if self.status == "leer" else USER, applied_rev=None)
        elif self.status == "offline":
            out.update(status="running", heartbeat=self.now - 25 * MINUTE, last_active=self.now - 25 * MINUTE,
                       streamers=self.rows(hidden), slots=self.slot_rows())
        return out

    # --- Bedienung aus dem Panel ------------------------------------------
    def become(self, status):
        self.status, self.since_status = status, time.time()

    def obey(self, mc, settings):
        """Reagiert auf control.json und gespeicherte Einstellungen wie der echte Miner."""
        control = mc.read_json(self.config / "control.json", {}) or {}
        elapsed = time.time() - self.since_status
        if control != self.control:
            before, self.control = self.control, control
            if control.get("paused") and self.status != "paused":
                self.after = "paused"
                self.become("stopping")
            elif control.get("restart") != before.get("restart") or (before.get("paused") and not control.get("paused")):
                self.after = "login" if control.get("relogin") else "loading"
                self.become("starting" if before.get("paused") else "stopping")
        elif self.status in ("stopping", "starting") and elapsed > 3:
            if self.after == "loading":
                self.speed, self.started, self.started_with = 2.5, time.time(), settings
                self.restart_counters()
            elif self.after == "login":
                mc.write_json(str(self.config / "control.json"), {k: v for k, v in control.items() if k != "relogin"})
                self.control = mc.read_json(self.config / "control.json")
            self.become(self.after)
        elif self.status == "loading" and self.speed > 1 and elapsed > 15:
            self.become("running")
        elif self.status == "login" and self.after == "login" and elapsed > 25:
            self.after, self.speed, self.started = "loading", 2.5, time.time()
            self.restart_counters()
            self.become("loading")
        if self.status == "running" and mc.revision(settings) != self.applied:
            if self.seen_rev != mc.revision(settings):
                self.seen_rev, self.changed_at = mc.revision(settings), time.time()
            elif time.time() - self.changed_at > 3:  # der echte Miner braucht auch einen Moment
                self.applied = mc.revision(settings)
                old, new = self.started_with, settings
                self.pending = [label for label, key in (("Twitch-Konto", "username"), ("Statistik", "analytics"),
                                                         ("Zertifikatsprüfung", "disable_ssl_cert_verification")) if old[key] != new[key]]
                if any(old["logger"][k] != new["logger"][k] for k in old["logger"] if k != "colors"):
                    self.pending.append("Protokoll")
                self.live_event("Neue Einstellungen übernommen")

    def run(self, mc, read_settings):
        settings = read_settings()
        self.applied, self.seen_rev, self.changed_at = mc.revision(settings), None, 0
        self.started_with, self.pending, self.after = settings, [], None
        self.speed = .3  # beim Aufruf mit --status loading bleibt die Ladeanzeige stehen
        last, path = time.time(), self.config / "runtime/state.json"
        while True:
            try:
                settings = read_settings()
                self.obey(mc, settings)
                now = time.time()
                if self.status == "running":
                    self.tick(now - last)
                last = now
                mc.write_json(str(path), self.state(mc, settings), sync=False)
                if self.status == "running" and now - self.drops_at > 60:
                    self.drops_at = now
                    self.save_drops(mc)
            except OSError:
                return  # Ordner ist schon weg: die Demo wird beendet
            time.sleep(2)

    drops_at = 0


def image_hash(name):
    return hashlib.sha256(name.encode()).hexdigest()[:32]


def demo_settings(mc):
    settings = mc.validate({"username": USER, "blacklist": ["schnarchsack", "zweitkanal_demo"]})[0]
    settings["defaults"]["make_predictions"] = True  # sonst passte das Wettbuch der Demo nicht dazu
    settings["streamers"] = [{"username": n, "enabled": True, "overrides": {}} for n in NAMES[:8]]
    settings["streamers"][1]["overrides"] = {"make_predictions": False, "chat": "NEVER"}
    settings["streamers"][4]["overrides"] = {"bet": {"max_points": 5000, "strategy": "HIGH_ODDS"}}
    settings["notifications"]["discord"].update(enabled=True, webhook_api="https://example.com/demo")
    settings, errors = mc.validate(settings)
    assert not errors, errors
    return settings


# --- Start ----------------------------------------------------------------
def in_container(args):
    """Ohne Flask auf diesem Rechner: dieselbe Demo im Image des Miners starten."""
    if not shutil.which("docker"):
        sys.exit("Es fehlt Flask (pip install flask requests) oder Docker.")
    own = subprocess.run(["docker", "image", "inspect", IMAGES[0]], capture_output=True).returncode == 0
    image = os.environ.get("MINER_IMAGE") or IMAGES[not own]
    print(f"Flask fehlt hier, die Demo läuft in einem Container ({image}).", flush=True)
    os.execvp("docker", [
        "docker", "run", "--rm", "--init", "--name", f"miner-demo-{args.port}", *(["-t"] if sys.stdout.isatty() else []),
        "-p", f"127.0.0.1:{args.port}:{args.port}", "-v", f"{REPO}:/demo:ro", "-e", "DEMO_CONTAINER=1",
        "-e", "PYTHONDONTWRITEBYTECODE=1", "--entrypoint", "python", image, "/demo/tools/demo.py", *sys.argv[1:]])


def main():
    parser = argparse.ArgumentParser(description="Panel mit erfundenen Daten starten")
    parser.add_argument("--port", type=int, default=9443)
    parser.add_argument("--status", choices=STATUS, default="running")
    parser.add_argument("--http", action="store_true", help="ohne HTTPS")
    parser.add_argument("--hell", action="store_true", help="helle Ansicht vorgeben")
    parser.add_argument("--passwort", action="store_true", help=f"mit Anmeldeseite, das Passwort ist {PASSWORD}")
    args = parser.parse_args()
    if importlib.util.find_spec("flask") is None:
        in_container(args)

    folder = Path(tempfile.mkdtemp(prefix="miner-demo-"))
    config, analytics = folder / "config", folder / "analytics"
    (config / "runtime").mkdir(parents=True)
    analytics.mkdir()
    os.environ.update(CONFIG_DIR=str(config), ANALYTICS_DIR=str(analytics), PORT=str(args.port))
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(REPO / "webui"))
    import miner_config as mc
    from werkzeug.security import generate_password_hash

    mc.write_json(str(config / "web_auth.json"), {
        "hash": generate_password_hash(PASSWORD), "version": 1, "secret": "demo", "open": not args.passwort})
    world = World(config, analytics, args.status)
    if args.status == "paused":
        world.control = {"paused": True}
        mc.write_json(str(config / "control.json"), world.control)
    if args.status != "leer":
        mc.write_json(str(config / "settings.json"), demo_settings(mc))
        world.past()
        world.go_live()
        world.save_past(mc)
        world.save_images()
        world.save_drops(mc)

    import app as panel
    import notify
    notify.send_test = lambda name, values: None  # die Demo verschickt nichts
    if args.hell:
        prefer_light(panel)
    logging.getLogger("werkzeug").setLevel(logging.ERROR)  # nicht jeden Aufruf melden
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        threading.Thread(target=world.run, args=(mc, panel.current_settings), daemon=True).start()
        serve(panel, args)
    except KeyboardInterrupt:
        pass
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def prefer_light(panel):
    """Stellt die helle Ansicht ein, solange im Browser nichts anderes gewählt ist."""
    @panel.app.get("/demo-hell.js")
    def light_script():
        return panel.Response("localStorage.theme ??= 'light';", mimetype="text/javascript")

    def index():
        page = (REPO / "webui/static/index.html").read_text(encoding="utf-8")
        return page.replace("<head>", '<head>\n  <script src="/demo-hell.js"></script>', 1)

    panel.PUBLIC.add("light_script")
    panel.app.view_functions["index"] = index


def serve(panel, args):
    # Im Container muss der Server auf allen Adressen hören, veröffentlicht wird er nur auf 127.0.0.1
    host = "0.0.0.0" if os.environ.get("DEMO_CONTAINER") else "127.0.0.1"
    extra = f", Passwort: {PASSWORD}" if args.passwort else ""
    print(f"Demo ({args.status}): http{'' if args.http else 's'}://127.0.0.1:{args.port}{extra}", flush=True)
    if not args.http:
        return panel.serve(host, args.port)
    from werkzeug.serving import make_server
    panel.app.config["SESSION_COOKIE_SECURE"] = False
    threading.Thread(target=panel.keep_books, daemon=True).start()
    make_server(host, args.port, panel.app, threaded=True).serve_forever()


if __name__ == "__main__":
    main()
