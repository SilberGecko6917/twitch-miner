"""Weekly report in Discord: what came together from Monday to Sunday.

Sent by the panel, because it keeps the points ledger. It goes out on Monday morning. If that was not possible,
it is tried again for some days, after that the week is skipped. Weeks without points and drops get no report.
"""
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import requests

import discord_card
import miner_config as mc

HOUR = 9             # on Monday, in the time zone of the settings
CATCH_UP = timedelta(days=3)
RETRY = 3600         # seconds after a failed attempt
GAINS = ("watch", "claim", "streak", "raid")  # without bets, open stakes and redeemed rewards
TOP = 3


def collect(ledger, earned, monday, zone):
    """The numbers of the week that starts on this day. None if there is nothing to tell."""
    sunday = monday + timedelta(days=6)
    channels, first = ledger.between(monday, sunday)
    sums = {}
    for row in channels.values():
        for kind, (amount, count) in row.items():
            old = sums.get(kind, (0, 0))
            sums[kind] = (old[0] + amount, old[1] + count)

    def gained(row):
        return sum(row.get(kind, (0, 0))[0] for kind in GAINS)

    start, end = (datetime.combine(day, time(), ZoneInfo(zone)).timestamp() for day in (monday, sunday + timedelta(days=1)))
    drops = sorted((e for e in earned if start <= (e.get("at") or 0) < end), key=lambda e: e["at"])
    total = gained(sums)
    if total <= 0 and not drops:
        return None
    before = None
    if first and first <= (monday - timedelta(days=7)).isoformat():  # only compare with a week that was counted in full
        previous, _ = ledger.between(monday - timedelta(days=7), monday - timedelta(days=1))
        before = sum(gained(row) for row in previous.values())
    top = sorted(((name, gained(row)) for name, row in channels.items()), key=lambda c: (-c[1], c[0]))
    return {"from": monday, "to": sunday, "total": total, "before": before, "sums": sums,
            "top": [c for c in top if c[1] > 0][:TOP],
            "drops": [(e.get("name") or "?", e.get("game") or e.get("campaign")) for e in drops],
            "since": datetime.fromisoformat(first).date() if first and first > monday.isoformat() else None}


class WeeklyReport:
    def __init__(self, file):
        self.file, self.retry = file, 0
        saved = mc.read_json(file)
        self.sent = saved.get("sent") if isinstance(saved, dict) else None  # Monday of the last week that was reported

    def check(self, ledger, earned, settings, now):
        """earned() returns the drops and rewards. It is only called when a report is due."""
        discord, zone = settings["notifications"]["discord"], settings["logger"]["time_zone"]
        if not (discord["enabled"] and discord["weekly"]) or now < self.retry:
            return
        local = datetime.fromtimestamp(now, ZoneInfo(zone)).replace(tzinfo=None)
        today = local.date() - timedelta(days=local.weekday())
        due, monday = datetime.combine(today, time(HOUR)), today - timedelta(days=7)
        if not due <= local < due + CATCH_UP or (self.sent or "") >= monday.isoformat():
            return
        report = collect(ledger, earned(), monday, zone)
        if report and not self.send(report, discord["webhook_api"], settings["appearance"]):
            self.retry = now + RETRY
            raise RuntimeError("Discord did not accept the report, next attempt in an hour")
        self.sent = monday.isoformat()
        mc.write_json(str(self.file), {"sent": self.sent})

    @staticmethod
    def send(report, url, look):
        card = discord_card.weekly(report, look["language"])
        try:
            return discord_card.deliver(url, card, discord_card.words(card), look["name"], timeout=10).ok
        except (requests.RequestException, ValueError):  # the text of the error contains the address
            return False
