"""Points ledger: where the points came from, per channel and day.

The miner counts per channel and reason, but starts at zero every time it starts.
Here the gains are booked to days as they come in, and stay.
"""
import re
import threading
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import miner_config as mc

KINDS = {"WATCH": "watch", "CLAIM": "claim", "WATCH_STREAK": "streak", "RAID": "raid",
         "PREDICTION": "bets", "REFUND": "bets"}
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def totals(streamer, refund="other"):
    """Counters of a channel since the start: source -> [points, times].

    A stake is never reported, it is only missing in the balance and so part of the rest. A refund gives it
    back: its points belong to the rest as well, so that both cancel out. refund="bets" counts as before.
    """
    out = {}
    for reason, h in streamer.get("history", {}).items():
        kind = KINDS.get(reason, "other")
        out.setdefault(kind, [0, 0])[1] += h["counter"]
        out.setdefault(refund if reason == "REFUND" else kind, [0, 0])[0] += h["amount"]
    # The rest: open stakes, redeemed rewards, points you earned yourself
    rest = streamer.get("gained", 0) - sum(h["amount"] for h in streamer.get("history", {}).values())
    if rest:
        out.setdefault("other", [0, 0])[0] += rest
    if out.get("other") == [0, 0]:
        del out["other"]
    return out


def add(target, name, values):
    row = target.setdefault(name, {})
    for kind, (amount, count) in values.items():
        old = row.get(kind, [0, 0])
        row[kind] = [old[0] + amount, old[1] + count]


class Ledger:
    def __init__(self, folder):
        self.folder = folder
        self.folder.mkdir(mode=0o700, exist_ok=True)
        self.file = folder / "current.json"
        self.lock = threading.Lock()
        self.now = mc.read_json(self.file)
        if not self._usable(self.now):
            if self.now is not None:
                mc.set_aside(self.file)
            self.now = {"session": None, "seen": {}, "day": None, "data": {}, "refunds": True}
        self.past = {}  # finished days do not change any more
        self.watched = {}  # channel -> time of the last points for watching
        self.now.setdefault("done", [])
        self.now.setdefault("refunds", False)  # False: still counts refunds as won, see move_refunds()
        self.now.setdefault("guests", [])  # channels only watched for a drop, see drop_hunter.py

    @staticmethod
    def _usable(now):
        return (isinstance(now, dict) and {"session", "seen", "day", "data"} <= now.keys()
                and isinstance(now["seen"], dict) and isinstance(now["data"], dict))

    def finish(self, sessions, zone, running=None):
        """Books the last readings of finished runs before the new run takes over.

        A restart is often quicker than the few seconds between two looks at the state file. Without the
        final readings the last points would be missing. The runs are listed in the order they ended.
        Their time is not reliable: after the clock was set back, the newer run has the smaller number.
        """
        known, done = self.now["session"], self.now["done"]
        if not known or running == known:  # nothing ended since the last time
            return
        sessions = [s for s in sessions if s.get("started")]
        order = [s["started"] for s in sessions]
        rest = sessions[order.index(known):] if known in order else [s for s in sessions if s["started"] > known]
        for state in rest:
            if state["started"] not in done:
                self.update(state, zone)

    def _turn(self, today):
        """Starts a new day. Returns True if something changed."""
        now, day = self.now, today.isoformat()
        if now["day"] == day:
            return False
        if now["day"]:
            # Forward only: a clock set back or another time zone does not reopen the previous day.
            # More than one day back means that the clock was wrong before
            if (date.fromisoformat(now["day"]) - today).days == 1:
                return False
            if now["data"]:
                mc.write_json(str(self.folder / f"{now['day']}.json"), now["data"])
            self.past.pop(now["day"], None)
        now.update(day=day, data=mc.read_json(self.folder / f"{day}.json") or {})
        return True

    def update(self, state, zone):
        """Books everything that was added since the last call.

        The day also changes while the miner is stopped. Otherwise Monday would still be "today" on Thursday.
        """
        session = state.get("started")
        with self.lock:
            now = self.now
            if not session and not now["day"]:
                return  # never ran
            changed = self._turn(datetime.now(ZoneInfo(zone)).date())
            if session and now["session"] != session:
                if now["session"]:
                    now["done"] = [*now["done"], now["session"]][-20:]
                now.update(session=session, seen={})
                changed = True
            known = {s["name"] for s in state.get("streamers", [])}
            guests = [s for s in state.get("guests", []) if s["name"] not in known]
            marked = sorted({*(n for n in now["guests"] if n not in known), *(s["name"] for s in guests)})
            if session and marked != now["guests"]:
                now["guests"], changed = marked, True
            for s in [*state.get("streamers", []), *guests] if session else []:
                current, seen = totals(s, "other" if now["refunds"] else "bets"), now["seen"].get(s["name"], {})
                if current == seen:
                    continue
                delta = {}
                for kind in current.keys() | seen.keys():
                    a, b = current.get(kind, [0, 0]), seen.get(kind, [0, 0])
                    if a != b:
                        delta[kind] = [a[0] - b[0], a[1] - b[1]]
                add(now["data"], s["name"], delta)
                if delta.get("watch", [0])[0] > 0:
                    self.watched[s["name"]] = time.time()
                now["seen"][s["name"]] = current
                changed = True
            if changed:
                mc.write_json(str(self.file), now)

    def move_refunds(self, sessions, found):
        """Once, for ledgers from before: takes refunds out of the bets, where they looked like a win.

        found: [(channel, day, points)] from the points history. sessions: the current run and the ended ones.
        Call it right after update(), so that everything until now is booked the old way.
        """
        def move(row, points):
            for kind, change in (("bets", -points), ("other", points)):
                old = row.get(kind, [0, 0])
                row[kind] = [old[0] + change, old[1]]

        with self.lock:
            now, days = self.now, {}
            for name, day, points in found:
                if day != now["day"] and day not in days:
                    path = self.folder / f"{day}.json"
                    days[day] = mc.read_json(path) or {} if path.exists() else {}
                row = (now["data"] if day == now["day"] else days[day]).get(name, {})
                if "bets" in row:
                    move(row, points)
            run = next((s for s in sessions if s.get("started") and s["started"] == now["session"]), {})
            for s in [*run.get("streamers", []), *run.get("guests", [])]:
                points = s["history"].get("REFUND", {}).get("amount", 0)
                if points and s["name"] in now["seen"]:
                    move(now["seen"][s["name"]], points)
            # First the mark, then the past days: if writing fails, a day stays as it was instead of being moved twice
            now["refunds"] = True
            mc.write_json(str(self.file), now)
            for day, data in days.items():
                if data:
                    mc.write_json(str(self.folder / f"{day}.json"), data)
                self.past.pop(day, None)

    def watching(self, minutes=11):
        """Channels that gave points for watching lately (due every 5 minutes)."""
        with self.lock:
            recent = [(t, n) for n, t in self.watched.items() if time.time() - t < minutes * 60]
        return [n for _, n in sorted(recent, reverse=True)[:2]]

    def _days(self, days):
        """The last days (None = all) as day -> channels, oldest first."""
        today = self.now["day"]
        if not today:
            return {}
        start = "" if days is None else (
            datetime.fromisoformat(today) - timedelta(days=days - 1)).date().isoformat()
        found = {}
        for path in sorted(self.folder.glob("*.json")):
            if DAY.fullmatch(path.stem) and start <= path.stem < today:
                if path.stem not in self.past:
                    self.past[path.stem] = mc.read_json(path) or {}
                found[path.stem] = self.past[path.stem]
        found[today] = self.now["data"]
        return found

    def rows(self, days):
        """Sums per channel over the last days, and the first day with data."""
        with self.lock:
            result, found = {}, self._days(days)
            for data in found.values():
                for name, values in data.items():
                    add(result, name, values)
            return result, min(found, default=None)

    def between(self, first, last):
        """Sums per channel from one day to another, both included, and the first day the ledger knows at all."""
        with self.lock:
            result, found = {}, self._days(None)
            for day, data in found.items():
                if first.isoformat() <= day <= last.isoformat():
                    for name, values in data.items():
                        add(result, name, values)
            return result, min(found, default=None)

    def daily(self, days):
        """Sums per day over all channels."""
        with self.lock:
            result = {}
            for day, data in self._days(days).items():
                result[day] = {}
                for values in data.values():
                    add(result, day, values)
            return {"today": self.now["day"], "days": result}
