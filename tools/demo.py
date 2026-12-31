#!/usr/bin/env python3
"""Starts the panel with invented data: no miner, no Twitch, no network.

    python tools/demo.py --port 9443                 # https://127.0.0.1:9443
    python tools/demo.py --port 8080 --http          # without a certificate warning
    python tools/demo.py --status loading            # also login, rejected, paused, error, offline, empty
    python tools/demo.py --light --password --lang en

Everything lives in a temporary folder and is gone afterwards. Without Flask on this machine, the demo starts
itself in a throwaway container with the image of the miner (or the one in the variable MINER_IMAGE).
Start, stop, restart, saving settings and the switches of the drop hunter work like with the real miner.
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
IMAGES = ["twitch-miner:local", "rdavidoff/twitch-channel-points-miner-v2:2.0.7"]  # home-built, otherwise the original
STATUS = ["running", "loading", "login", "rejected", "paused", "error", "offline", "empty"]
UPDATE = ["none", "panel", "miner", "button", "running", "failed", "stuck"]
ZONE = ZoneInfo("Europe/Berlin")
USER, PASSWORD = "demo_account", "demo-password"
DAYS, MINUTE, HOUR, DAY = 30, 60, 3600, 86400

NAMES = """
misty_fox mossy_owl inkwhale coppercrab starkeeper cloudsmith moon_pickle sugardragon
pixel_mushroom sparknewt hillgoblin_tv rain_raven lavalamb crystalkiwi thunderbadger dustysock
frostmoth glittergnome rustknight soapflash tundra_toni curdwell magic_zebra featherrock
mumblemarten tangled_light wattworm tincan_dino captain_compote drumdove little_woodling
ribbonsnake crunchy_barn_owl ash_eel amberbeaver foldfish raspberry_hex cactus_curt
lantern_lynx noodle_narwhal oktavius_rex plump_pia rumble_seal sage_salamander one_very_long_name_25____
""".split()
GUESTS = ["thermos_turtle", "gravelgoose"]  # not on the list, only there for a reward
GAMES = ["Mistwood Online", "Chain Reactor II", "Just Chatting", "Starhaven", "Tower of Bagel",
         "Sneaky Angler", "Asphalt Kings", "Puzzle Yard"]
TITLES = ["Boss number three, today is the day for sure", "Cozy evening with tea and questions",
          "24 hours awake | Day 1 | !rules !clock", "First look at the new update",
          "Building a city out of bread", "Ranked: rise or ruin", "Co-op with friends",
          "Speedrun practice, please do not knock", "Drops are ON! New season, new class"]
QUESTIONS = [("Do we beat the boss?", ["Yes, easily", "Never"]),
             ("Who wins this round?", ["Team Blue", "Team Pink"]),
             ("More than 20 points?", ["More", "Less"]),
             ("How often does he fall?", ["0 to 3", "4 to 9", "10 or more"])]
CAMPAIGNS = [  # campaign, game, drops with minutes
    ("Mistwood Season 4", GAMES[0], [("Lantern Hat", 30), ("Moss Cloak", 120), ("Mist Steed", 240)]),
    ("Harbor Festival", GAMES[3], [("Glowing Buoy", 60)]),
]
EARNED = [("Lantern Hat", GAMES[0]), ("Rusty Anchor", GAMES[3]), ("Spark Trail", GAMES[1]),
          ("Golden Bagel", GAMES[4]), ("Fishing Hat", GAMES[5]), ("Neon Rims", GAMES[6]),
          ("Chain Crown", GAMES[1]), ("Moon Sail", GAMES[3])]
REWARDS = [("Three months of free music", "Cloudtune Summer Event"), ("10 % off headphones", "Earworm Fall Event")]
# id, kind, campaign, reward, game, minutes, days left, channels, categories, text, what the hunter does
CHECKS = {  # id -> what keeps it from moving, everything else is fine
    "r-pretzel": {"state": "you", "minutes": 0, "day": 0, "days": 3, "counts": "Pretzel Crumb", "fits": "tight", "reasons": [{"key": "choose", "name": "Pretzel Crumb", "channels": 3}]},
    "c-gravel": {"state": "you", "minutes": 23, "reasons": [{"key": "account", "url": "https://example.com/link"}]},
    "r-blanket": {"state": "unsure", "reasons": [{"key": "nothing", "channels": 3}]},
    "r-sub": {"state": "you", "reasons": [{"key": "subscription"}]},
}
AVAILABLE = [
    ("r-ball", "reward", "Pocket Party", "Glow Ball", None, 20, 6, [], [GAMES[1], GAMES[4]],
     "Watch 20 minutes on a participating channel in the following Categories: Chain Reactor II, Tower of Bagel", "watching"),
    ("r-pretzel", "reward", "Pretzel Brew Ice Age", "Frost Pretzel Emote", GAMES[4], 15, 3, [NAMES[1]], [GAMES[4]],
     "While supplies last! Watch 15 minutes of /mossy_owl streaming Tower of Bagel to earn the Frost Pretzel reward!", "waiting"),
    ("c-gravel", "campaign", "Gravel Kings Launch", "Pebble Helmet", "Gravel Kings", 60, 9, [], ["Gravel Kings"], "", "searching"),
    ("r-blanket", "reward", "Pillow Fort Weeks", "20 % off fluffy blankets", GAMES[7], 60, 12, [], [GAMES[7]],
     "Watch 60 minutes of any participating Puzzle Yard channel for a voucher for the coziest blanket of the year.", "paused"),
    ("r-straw", "reward", "Rocket Juice Finals", "Golden Straw", GAMES[1], 30, 1, ["juice_shop_live", "channel_without_roof"], [GAMES[1]],
     "Watch 30 minutes of /juice_shop_live or /channel_without_roof during the finals to unlock the Golden Straw badge.", "skipped"),
    ("r-mystery", "reward", "Mystery Week", "Secret Sticker", None, 45, 5, [], [],
     "Watch 45 minutes somewhere on Twitch and see what happens.", "impossible"),
    ("r-sub", "reward", "Pocket Party", "Great Glow Ball", None, 20, 6, [], [GAMES[1]], "Buy a sub to earn a Great Glow Ball", "paid"),
]
WEIGHTS = {"watch": "WATCH", "claim": "CLAIM", "streak": "WATCH_STREAK", "raid": "RAID", "bets": "PREDICTION"}


# --- Images ---------------------------------------------------------------
def png(seed, size=150, mark="grid"):
    """A small pattern as PNG, standard library only."""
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
            else:  # diamond with a hole, for drops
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
    """Numbers like in the miner's log: 12.34k"""
    for limit, unit in ((1e9, "B"), (1e6, "M"), (1e3, "k")):
        if abs(n) >= limit:
            return f"{n / limit:.2f}".rstrip("0").rstrip(".") + unit
    return str(n)


# --- The invented world ---------------------------------------------------
class Channel:
    def __init__(self, name, number, rng):
        self.name, self.id = name, str(4100000 + number * 7919)
        self.points = rng.choice([0, 340, 2100, 5200, 18400, 41000]) + rng.randrange(900)
        self.online, self.stream, self.since = False, None, None
        self.title = self.game = self.viewers = None
        self.series, self.annotations = [], []
        self.history, self.start = {}, self.points
        self.streak = self.make_streak(rng)

    @staticmethod
    def make_streak(rng):
        """Like Twitch: some channels have no streak, for a few the miner has not asked yet."""
        kind = rng.random()
        if kind < .1:
            return None
        count = 0 if kind < .3 else rng.choice([1, 2, 3, 5, 8, 14, 27, 58, 131])
        return {"count": count, "state": "ACTIVE" if count else "NONE", "bonus": 300 + 50 * min(3, count // 2) if count else None,
                "missed": None, "expires_at": None}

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
    """Makes up 30 days of history and then plays the running miner."""

    def __init__(self, config, analytics, status):
        self.config, self.analytics, self.status = config, analytics, status
        self.rng = random.Random(20261)
        self.now = time.time()
        self.started, self.uptime = self.now - 6.4 * HOUR, self.now - 12.3 * DAY
        self.channels = [Channel(n, i, self.rng) for i, n in enumerate(NAMES)]
        self.days, self.events, self.bets, self.records = {}, [], [], []
        self.counts = {"WIN": 0, "LOSE": 0, "REFUND": 0, "FAILED": 0, "SKIPPED": 0}
        self.slots, self.since_status = [], self.now
        self.guests = [Channel(n, 900 + i, self.rng) for i, n in enumerate(GUESTS)]
        for i, (count, hours) in enumerate(((58, 5), (14, 31))):  # two streaks are about to be lost
            self.channels[2 + 3 * i].streak = {"count": count, "state": "ACTIVE", "bonus": 450, "missed": 1,
                                               "expires_at": self.now + hours * HOUR}
        self.control = {}

    # --- The past ---------------------------------------------------------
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
        begin = t
        if channel.points < 2000:
            self.record(begin, channel, title, options, status="poor", minimum=20000)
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
            self.record(begin, channel, title, options, status="filter")
            return
        stake, pick = max(10, min(4000, channel.points // 20)), rng.randrange(len(options))
        shade = "BLUE" if pick == 0 else "PINK"
        self.log(t, f"Place {millify(stake)} channel points on: {options[pick]} ({shade}), Points: 84.2k, "
                    f"Users: 312 (64.1%), Odds: 1.72 (58.14%)", "BET_GENERAL")
        if rng.random() < .05:
            self.log(t, "Failed to place bet, error: NOT_ENOUGH_POINTS", "BET_FAILED", "ERROR")
            self.counts["FAILED"] += 1
            self.record(begin, channel, title, options, pick, stake, status="refused", error="NOT_ENOUGH_POINTS")
            return
        channel.note(t, f"Decision: {pick} - {title}", "#ffe045")
        t += rng.randrange(300, 1500)
        result = rng.choices(["WIN", "LOSE", "REFUND"], [52, 42, 6])[0]
        if channel.name in NAMES[:2] and result != "REFUND":  # so that there is something to suggest
            result = "WIN" if (pick == 0) == (rng.random() < .9) else "LOSE"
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
        if begin > self.now - 20 * DAY:  # the miner did not write these down from the start
            self.record(begin, channel, title, options, pick, stake, result, net)

    def record(self, t, channel, title, options, pick=0, stake=800, result=None, net=0, status="placed", **more):
        """What miner/bet_records.py writes. On two channels the first answer is nearly always right."""
        rng, n = self.rng, len(options)
        weights = [rng.uniform(.5, 2) for _ in options]
        winner = pick if result == "WIN" else rng.choice([i for i in range(n) if i != pick]) if result == "LOSE" else 0 if channel.name in NAMES[:2] and rng.random() < .95 else rng.randrange(n)
        points, users = rng.randrange(20_000, 400_000), rng.randrange(40, 900)
        before = [{"title": o, "users": round(users * w / sum(weights) * rng.uniform(.8, 1.2)), "points": round(points * w / sum(weights)),
                   "top": rng.randrange(2000, 9000)} for o, w in zip(options, weights)]
        after = [{**o, "points": round(o["points"] * rng.uniform(1, 1.8))} for o in before]
        row = {"id": f"{rng.getrandbits(64):016x}", "t": t, "streamer": channel.name, "title": title, "window": 120, "open": 105 if status == "late" else 120,
               "status": status, "balance": channel.points, "after": after, "winner": winner, **more}
        if status != "poor":
            row.update(choice=pick, stake=stake, strategy="SMART", gap=20, before=before)
        if status == "filter":
            row["filter"] = {"by": "total_users", "where": "LTE", "limit": 800, "value": sum(o["users"] for o in before) + 800}
        if result:
            row.update(result=result, gained=net)
        if result == "REFUND":
            row.update(canceled=True, winner=None)
        self.records.append(row)

    def session(self, t, channel, minutes):
        """Watching once: streak, points every 5 minutes, bonus every 15."""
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
                if 4 <= hour < 10 and rng.random() < .8:  # hardly anyone is live in the morning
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
        """Everything else that shows up in the log."""
        a, b, c = self.channels[:3]
        s, n = self.started, self.now
        for t, text in ((n - 40 * MINUTE, f"Drop hunter: watching {GUESTS[0]} for Glow Ball (Pocket Party)"),
                        (n - 9 * HOUR, "Drop hunter: 20 % off fluffy blankets (Pillow Fort Weeks) did not work out, pausing for 12 hours"),
                        (n - 45 * MINUTE, f"Drop hunter: {GUESTS[1]} is offline, looking for another channel"),
                        (n - 11 * HOUR, f"Drop hunter: 20 % off fluffy blankets (Pillow Fort Weeks) not completed after 70 minutes on {GUESTS[1]}, trying another channel"),
                        (n - 7 * HOUR, "Connection to Twitch dropped, reconnected after 62 s"), (s - 90, "CTRL+C Detected! Please wait just a moment!"), (s, "Twitch Channel Points Miner v2-2.0.7 (fork by rdavydov)"),
                        (s + 1, "Start session: '0d0e0f00-demo-demo-demo-000000000000'"), (s + 3, "Load 37 followers from your profile!"),
                        (s + 4, f"Loading data for {len(NAMES)} streamers. Please wait..."),
                        (s + 95, f"Channel sync active: {len(NAMES)} channels, follow list is checked every 60 minutes"),
                        (n - 5 * HOUR, "Watch-time drop found, gets priority: Mistwood Season 4"),
                        (n - 3 * HOUR, "New channel: raspberry_hex (0 points)"), (n - 2 * HOUR, "New settings applied"),
                        (n - 1.5 * HOUR, "Join IRC Chat: #mossy_owl")):
            self.log(t, text)
        self.log(n - 26 * HOUR, "Health check: Connection has a problem. The live connection to Twitch has been down for 6 minutes, the miner keeps trying.", "HEALTH_PROBLEM", "WARNING")
        self.log(n - 25.8 * HOUR, "Health check: Connection works again (problem lasted 12 min)", "HEALTH_OK")
        self.log(n - 9 * HOUR, "Error with GQLOperations (ChannelPointsContext): Read timed out. (read timeout=20)", level="ERROR")
        self.log(n - 8.5 * HOUR, "Follow list could not be loaded, the channels stay as they are", level="WARNING")
        self.log(n - 4.2 * HOUR, f"Claiming the moment for {b}!", "MOMENT_CLAIM")
        self.log(n - 2.2 * HOUR, f"cloudfan at #{a.name} wrote: @{USER} good to see you here!", "CHAT_MENTION")
        self.log(n - 3.4 * HOUR, f"{c} is streaming Stream(title=Drops are ON!, game={GAMES[0]}, tags=English)", "DROP_STATUS")
        self.log(n - 3.4 * HOUR, "Drop: Drop(id=demo, name=Lantern Hat, benefit=Lantern Hat, minutes_required=30)", "DROP_STATUS")
        self.log(n - 3.1 * HOUR, "Claim Drop(id=demo, name=Lantern Hat, benefit=Lantern Hat, minutes_required=30)", "DROP_CLAIM")
        self.log(n - 3.0 * HOUR, "Drop received: Lantern Hat (Mistwood Online)", "DROP_CLAIM")
        self.log(n - 5.5 * HOUR, "Reward completed, pick it up on Twitch: Three months of free music (Cloudtune Summer Event)", "DROP_CLAIM")
        self.log(n - 7 * HOUR, "Failed to place bet, error: NOT_ENOUGH_POINTS", "BET_FAILED", "ERROR")
        for i in range(45):  # enough on one channel for suggestions
            self.record(n - (19 - i / 3) * DAY, a, *QUESTIONS[i % 3], pick=i % 2, status="late")
        title, options = QUESTIONS[2]
        self.log(n - 6 * HOUR, f"EventPrediction(event_id=demo, streamer={b}, title={title}) - Decision: 0: {options[0]} (BLUE) - "
                               "Result: REFUND, Refunded: +0", "BET_REFUND")
        self.counts["REFUND"] += 1
        self.bets.append({"t": n - 6 * HOUR, "streamer": b.name, "title": title, "pick": options[0], "result": "REFUND", "gain": "+0"})

    # --- Files ------------------------------------------------------------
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
        with open(runtime / "predictions.jsonl", "w", encoding="utf-8") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in sorted(self.records, key=lambda r: r["t"]))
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
        faces, drops = self.config / "images/avatars", self.config / "images/drops"
        faces.mkdir(parents=True)
        drops.mkdir()
        for i, name in enumerate(NAMES + GUESTS[:1]):
            if i % 11 != 7:  # a few without a picture: the panel needs a fallback for them
                (faces / name).write_bytes(png(name, 96))
        for name in {n for _, _, d in CAMPAIGNS for n, _ in d} | {n for n, _ in EARNED[:-1]} | {REWARDS[0][0], *(a[3] for a in AVAILABLE[:4])}:
            (drops / image_hash(name)).write_bytes(png(name, 96, "diamond"))

    def save_drops(self, mc):
        def picture(name):
            return f"/dropimg/{image_hash(name)}" if (self.config / "images/drops" / image_hash(name)).exists() else None

        def check(key, required, ends_at):
            return {"state": "ok", "reasons": [], "counts": None, "minutes": None, "required": required, "day": None, "days": None, "again": None,
                    "fits": "yes", "start_by": round(ends_at - required * MINUTE), **CHECKS.get(key, {})}

        now, active = time.time(), []
        order = [s["channel"] for s in self.slots] + self.channels  # watched ones first
        for campaign, game, drops in CAMPAIGNS:
            channel = next((c for c in order if c.online and c.game == game), None)
            for name, required in drops if channel else []:
                if name != "Lantern Hat":
                    active.append({"campaign": campaign, "game": game, "name": name, "required": required,
                                   "minutes": 22 if name == "Glowing Buoy" else None, "channel": channel.name,
                                   "ends_at": self.now + (9 if game == GAMES[0] else 2) * DAY, "image": picture(name), "check": {**check("", required, self.now + (9 if game == GAMES[0] else 2) * DAY), "minutes": 22 if name == "Glowing Buoy" else None}})
        earned = [{"key": f"drop:{i}", "watched": [], "name": n, "campaign": None, "game": g, "at": self.now - (3 * HOUR if not i else i * 3.7 * DAY),
                   "kind": "drop", "claimed": True, "ends_at": None, "url": None, "image": picture(n)} for i, (n, g) in enumerate(EARNED)]
        earned[2:2] = [{"key": f"reward:{i}", "watched": [] if i else [{"channel": self.guests[1].name, "minutes": 41}, {"channel": self.guests[0].name, "minutes": 7}], "name": n, "campaign": c, "game": None, "at": self.now - 6 * DAY if not i else None, "kind": "reward",
                        "claimed": None, "ends_at": self.now + (20 if not i else -3) * DAY, "url": "https://example.com/redeem", "image": picture(n)} for i, (n, c) in enumerate(REWARDS)]
        guest = next((s for s in self.slots if s.get("guest")), None)

        def hunt(state):
            out = {"state": state, "channel": None, "minutes": None, "until": None}
            if state == "watching" and guest:
                return {**out, "channel": guest["channel"].name, "minutes": int(guest["minutes"])}
            if state == "paused":
                return {**out, "until": self.now + 9 * HOUR}
            return {**out, "state": "searching" if state in ("watching", "skipped") else state}

        available = [{"id": key, "kind": kind, "campaign": c, "reward": r, "game": g, "required": m, "ends_at": self.now + d * DAY,
                      "channels": names, "categories": categories, "text": text, "image": picture(r),
                      "followed": any(n in NAMES for n in names), "hunt": hunt(state), "check": check(key, m, self.now + d * DAY)}
                     for key, kind, c, r, g, m, d, names, categories, text, state in AVAILABLE]
        games = [{"name": "Gravel Kings", "state": "open"}, {"name": "Rowing Simulator", "state": "nothing"},
                 {"name": "Miswritten Gaem", "state": "not_found"}]
        mc.write_json(str(self.config / "runtime/drops.json"),
                      {"updated": now, "twitch": {"at": round(now), "refused": False}, "active": active, "available": available, "earned": earned, "games": games,
                       "suggestions": {"state": "ok", "at": round(now - 12 * MINUTE), "games": ["Gravel Kings", GAMES[4], GAMES[1], "Lighthouse Tycoon", GAMES[6]]}})

    # --- The present ------------------------------------------------------
    def go_live(self):
        """About a third is live, two of them are watched."""
        live = self.rng.sample(self.channels[2:], 13)
        for c, game in zip(live, [GAMES[0], GAMES[3], None]):
            c.go_live(self.rng, game, self.now - self.rng.randrange(20, 300) * MINUTE)
        for c in live[3:]:
            c.go_live(self.rng, None, self.now - self.rng.randrange(20, 300) * MINUTE)
        for c in self.guests:
            c.go_live(self.rng, GAMES[1], self.now - 90 * MINUTE)
        self.queue, self.with_drop = sorted(live[1:], key=self.channels.index), live[0]
        self.slots = [self.guest_slot(), self.slot(self.queue.pop(0), "streak", 3.2, None)]
        self.swap_at, self.guest_until = self.now + 180, self.now + 13 * MINUTE

    def guest_slot(self, minutes=7.4):
        return {**self.slot(self.guests[0], "drops", minutes, 460), "guest": True}

    def hunt(self, enabled):
        """The first slot belongs to the hunter's guest until its reward is done or the hunter is switched off."""
        first = self.slots[0]
        if first.get("guest") and (not enabled or first["minutes"] >= AVAILABLE[0][5]):
            self.slots[0] = self.slot(self.with_drop, "drops", 96.4, 74)
            self.guest_until, self.drops_at = time.time(), 0
        elif not first.get("guest") and enabled and time.time() > self.guest_until + 5 * MINUTE:
            self.slots[0], self.drops_at = self.guest_slot(.2), 0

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

    def tick(self, seconds, settings):
        """Lets the world go on for a few seconds. Points come in more often than in reality."""
        now, rng = time.time(), self.rng
        for c in self.channels:
            if c.online:
                c.viewers = max(3, round(c.viewers * rng.uniform(.985, 1.017)))
        self.hunt(settings["hunt"]["enabled"] and AVAILABLE[0][0] not in settings["hunt"]["skip"])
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
            old = second["channel"].streak or {"count": 0}
            second["channel"].streak = {"count": old["count"] + 1, "state": "ACTIVE", "bonus": 350, "missed": None, "expires_at": None}
        if now >= self.swap_at:  # the second slot moves on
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
                        "history": c.history if loaded is None else {}, "watching": loaded is None and c.name in watched,
                        "streak": c.streak})
        return out

    def slot_rows(self):
        out = []
        for s in self.slots:
            c, drop = s["channel"], None
            if s.get("guest"):
                drop = {"campaign": AVAILABLE[0][2], "name": AVAILABLE[0][3], "required": AVAILABLE[0][5], "minutes": int(s["minutes"]), "guess": True}
            elif s["reason"] == "drops":
                drop = {"campaign": CAMPAIGNS[0][0], "name": "Moss Cloak", "required": 120, "minutes": None}
            out.append({"name": c.name, "title": c.title, "game": c.game, "viewers": c.viewers, "since": s["since"],
                        "minutes": round(s["minutes"], 1), "reason": s["reason"], "guest": bool(s.get("guest")),
                        "next_bonus_at": s["bonus"] if s["bonus"] and s["bonus"] > time.time() else None, "drop": drop})
        return out

    def health(self, mc):
        """The result of the health check, see miner/health.py."""
        texts = {"miner": "running", "login": "login", "connection": "connection", "twitch": "twitch", "watching": "watching", "points": "points",
                 "drops": "drops", "alerts": "alerts", "storage": "storage", "tasks": "tasks"}
        rows = {key: ["ok", text, None] for key, text in texts.items()}
        if self.status == "rejected":
            rows["login"] = ["error", "login_rejected", self.now - 12 * MINUTE]
            rows.update({key: ["idle", "blocked", None] for key in ("watching", "points", "drops")})
        checked = time.time() - (time.time() - self.since_status) % 60
        return {"checked": checked, "checks": [{"key": key, "state": state, "since": since, "text": mc.Message(f"health_{text}").pack()}
                                               for key, (state, text, since) in rows.items()]}

    def state(self, mc, settings):
        hidden = set(settings["blacklist"]) | {s["username"] for s in settings["streamers"] if not s["enabled"]}
        now, elapsed = time.time(), time.time() - self.since_status
        out = {"status": self.status, "error": None, "login_problem": False, "login_code": None, "login_expires": None, "started": self.started,
               "uptime_since": self.uptime, "last_active": now, "applied_rev": self.applied, "username": USER, "pending": self.pending,
               "waiting": False, "total": len(NAMES), "progress": 99, "streamers": [], "slots": [], "heartbeat": now,
               "health": self.health(mc) if self.status in ("running", "rejected", "offline") else None}
        if self.status == "running":
            out.update(streamers=self.rows(hidden), slots=self.slot_rows(),
                       guests=[{"name": c.name, "points": c.points, "gained": c.points - c.start, "history": c.history} for c in self.guests])
        elif self.status == "loading":
            progress = min(96, 58 + elapsed * self.speed)
            out.update(progress=round(progress), started=self.since_status, streamers=self.rows(hidden, loaded=int(len(NAMES) * (progress - 50) / 50)))
        elif self.status == "login":
            out.update(login_code="ABCD-EFGH", login_expires=self.since_status + 1800, streamers=[], progress=0, total=0)
        elif self.status == "rejected":  # still running, but Twitch no longer accepts the login
            out.update(status="running", login_problem=True, streamers=[{**r, "watching": False} for r in self.rows(hidden)])
        elif self.status == "paused":
            out.update(started=None, total=0, progress=0,
                       streamers=[{**r, "online": False, "gained": 0, "history": {}, "watching": False,
                                   "title": None, "game": None, "viewers": None} for r in self.rows(hidden)])
        elif self.status in ("error", "empty"):
            path, text = (("username", mc.Message("name")) if self.status == "empty"
                          else ("defaults.bet.percentage", mc.Message("range", low=1, high=100)))
            out.update(status="error", error=f"{path}: {text}", problem=[[path, text.pack()]], started=None, uptime_since=None, last_active=None, total=0, progress=0,
                       username=None if self.status == "empty" else USER, applied_rev=None)
        elif self.status == "offline":
            out.update(status="running", heartbeat=self.now - 25 * MINUTE, last_active=self.now - 25 * MINUTE,
                       streamers=self.rows(hidden), slots=self.slot_rows())
        return out

    # --- Commands from the panel ------------------------------------------
    def become(self, status):
        self.status, self.since_status = status, time.time()

    def obey(self, mc, settings):
        """Reacts to control.json and saved settings like the real miner."""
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
            elif time.time() - self.changed_at > 3:  # the real miner takes a moment as well
                self.applied = mc.revision(settings)
                old, new = self.started_with, settings
                self.pending = [mc.Message(label).pack() for label, key in (
                    ("account", "username"), ("analytics", "analytics"), ("certificates", "disable_ssl_cert_verification"))
                    if old[key] != new[key]]
                if any(old["logger"][k] != new["logger"][k] for k in old["logger"] if k != "colors"):
                    self.pending.append(mc.Message("log").pack())
                self.live_event("New settings applied")

    def run(self, mc, read_settings):
        settings = read_settings()
        self.applied, self.seen_rev, self.changed_at = mc.revision(settings), None, 0
        self.started_with, self.pending, self.after = settings, [], None
        self.speed = .3  # with --status loading the progress stands almost still
        last, path = time.time(), self.config / "runtime/state.json"
        while True:
            try:
                settings = read_settings()
                self.obey(mc, settings)
                now = time.time()
                if self.status == "running":
                    self.tick(now - last, settings)
                last = now
                mc.write_json(str(path), self.state(mc, settings), sync=False)
                if self.status == "running" and now - self.drops_at > 60:
                    self.drops_at = now
                    self.save_drops(mc)
            except OSError:
                return  # the folder is gone: the demo is ending
            time.sleep(2)

    drops_at = 0


def image_hash(name):
    return hashlib.sha256(name.encode()).hexdigest()[:32]


def demo_settings(mc, language):
    settings = mc.validate({"username": USER, "blacklist": ["snoring_sack", "second_channel_demo"]})[0]
    settings["defaults"]["make_predictions"] = True  # otherwise the bet book of the demo would not fit
    settings["streamers"] = [{"username": n, "enabled": True, "overrides": {}} for n in NAMES[:8]]
    settings["streamers"][1]["overrides"] = {"make_predictions": False, "chat": "NEVER"}
    settings["streamers"][4]["overrides"] = {"bet": {"max_points": 5000, "strategy": "HIGH_ODDS"}}
    settings["notifications"]["discord"].update(enabled=True, webhook_api="https://example.com/demo")
    settings["hunt"].update(games=["Gravel Kings", "Rowing Simulator", "Miswritten Gaem"], skip=["r-straw"], suggest=True)
    settings["appearance"]["language"] = language
    settings, errors = mc.validate(settings)
    assert not errors, errors
    return settings


def demo_update(updates, kind):
    """Never asks GitHub. The button is only answered with "in progress"."""
    found = {"count": 0 if kind == "none" else 3, "newest": "b" * 40, "restart": kind == "miner",
             "changes": ["Overview: sort channels by streak length", "Drops: show guests that were visited", "Alerts: shorter texts"]}
    updates.check, updates.search = lambda now: None, lambda now: "ok"
    updates.commit, updates.checked, updates.found = "a" * 40, time.time(), found
    if kind not in ("none", "panel", "miner"):
        state = {"running": "running", "failed": "failed"}.get(kind, "ready")
        updates.report.write_text(json.dumps({"button": True, "state": state, "at": time.time(), "message": "Aborted: git pull did not work, see the message above."}))
    if kind == "stuck":
        updates.request.touch()
        os.utime(updates.request, (0, 0))


# --- Start ----------------------------------------------------------------
def in_container(args):
    """Without Flask on this machine: start the same demo in the image of the miner."""
    if not shutil.which("docker"):
        sys.exit("Flask (pip install flask requests) or Docker is missing.")
    own = subprocess.run(["docker", "image", "inspect", IMAGES[0]], capture_output=True).returncode == 0
    image = os.environ.get("MINER_IMAGE") or IMAGES[not own]
    print(f"No Flask here, the demo runs in a container ({image}).", flush=True)
    os.execvp("docker", [
        "docker", "run", "--rm", "--init", "--name", f"miner-demo-{args.port}", *(["-t"] if sys.stdout.isatty() else []),
        "-p", f"127.0.0.1:{args.port}:{args.port}", "-e", "DEMO_CONTAINER=1",
        # Only what the demo needs. The folder may be a real installation with credentials in config/
        *(part for name in ("webui", "tools", "upstream") for part in ("-v", f"{REPO / name}:/demo/{name}:ro")),
        "-e", "PYTHONDONTWRITEBYTECODE=1", "--entrypoint", "python", image, "/demo/tools/demo.py", *sys.argv[1:]])


def main():
    parser = argparse.ArgumentParser(description="Start the panel with invented data")
    parser.add_argument("--port", type=int, default=9443)
    parser.add_argument("--status", choices=STATUS, default="running")
    parser.add_argument("--update", choices=UPDATE, default="none", help="an update for the panel, for the miner, with the button, ...")
    parser.add_argument("--http", action="store_true", help="without HTTPS")
    parser.add_argument("--light", action="store_true", help="preset the light theme")
    parser.add_argument("--password", action="store_true", help=f"with the login page, the password is {PASSWORD}")
    parser.add_argument("--lang", choices=["auto", "de", "en"], default="auto", help="language of the panel")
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
        "hash": generate_password_hash(PASSWORD), "version": 1, "secret": "demo", "open": not args.password})
    world = World(config, analytics, args.status)
    if args.status == "paused":
        world.control = {"paused": True}
        mc.write_json(str(config / "control.json"), world.control)
    if args.status != "empty":
        mc.write_json(str(config / "settings.json"), demo_settings(mc, args.lang))
        world.past()
        world.go_live()
        world.save_past(mc)
        world.save_images()
        world.save_drops(mc)

    import app as panel
    import notify
    notify.send_test = lambda *_: None  # the demo sends nothing
    notify.send_alert = lambda text, event, settings: []
    panel.WeeklyReport.send = staticmethod(lambda *_: True)
    demo_update(panel.updates, args.update)
    if args.light:
        prefer_light(panel)
    logging.getLogger("werkzeug").setLevel(logging.ERROR)  # do not report every request
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        threading.Thread(target=world.run, args=(mc, panel.current_settings), daemon=True).start()
        serve(panel, args)
    except KeyboardInterrupt:
        pass
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def prefer_light(panel):
    """Presets the light theme unless something else was chosen in the browser."""
    @panel.app.get("/demo-light.js")
    def light_script():
        return panel.Response("localStorage.theme ??= 'light';", mimetype="text/javascript")

    def index():
        page = (REPO / "webui/static/index.html").read_text(encoding="utf-8")
        return page.replace("<head>", '<head>\n  <script src="/demo-light.js"></script>', 1)

    panel.PUBLIC.add("light_script")
    panel.app.view_functions["index"] = index


def serve(panel, args):
    # Inside a container the server has to listen on all addresses, it is only published on 127.0.0.1
    host = "0.0.0.0" if os.environ.get("DEMO_CONTAINER") else "127.0.0.1"
    extra = f", password: {PASSWORD}" if args.password else ""
    print(f"Demo ({args.status}): http{'' if args.http else 's'}://127.0.0.1:{args.port}{extra}", flush=True)
    if not args.http:
        return panel.serve(host, args.port)
    from werkzeug.serving import make_server
    panel.app.config["SESSION_COOKIE_SECURE"] = False
    threading.Thread(target=panel.keep_books, daemon=True).start()
    make_server(host, args.port, panel.app, threaded=True).serve_forever()


if __name__ == "__main__":
    main()
