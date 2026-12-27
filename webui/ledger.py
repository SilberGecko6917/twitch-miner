"""Punkte-Tagebuch: woher die Punkte je Kanal und Tag kamen.

Der Miner zählt je Kanal und Grund mit, beginnt aber bei jedem Start bei null.
Hier werden die Zuwächse laufend auf Tage verteilt und bleiben erhalten.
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


def totals(streamer):
    """Zählerstand eines Kanals seit dem Start: Art -> [Punkte, Anzahl]."""
    out = {}
    for reason, h in streamer.get("history", {}).items():
        entry = out.setdefault(KINDS.get(reason, "other"), [0, 0])
        entry[0] += h["amount"]
        entry[1] += h["counter"]
    # Rest: offene Einsätze, eingelöste Belohnungen, selbst verdiente Punkte
    rest = streamer.get("gained", 0) - sum(h["amount"] for h in streamer.get("history", {}).values())
    if rest:
        out.setdefault("other", [0, 0])[0] += rest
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
            self.now = {"session": None, "seen": {}, "day": None, "data": {}}
        self.past = {}  # abgeschlossene Tage ändern sich nicht mehr
        self.watched = {}  # Kanal -> Zeitpunkt der letzten Punkte fürs Zuschauen
        self.now.setdefault("done", [])

    @staticmethod
    def _usable(now):
        return (isinstance(now, dict) and {"session", "seen", "day", "data"} <= now.keys()
                and isinstance(now["seen"], dict) and isinstance(now["data"], dict))

    def finish(self, sessions, zone, running=None):
        """Verbucht die letzten Stände beendeter Läufe, bevor der neue Lauf dran ist.

        Zwischen Ende und Neustart vergehen oft weniger als die paar Sekunden, in denen
        hier nachgesehen wird. Ohne die Endstände fehlten dann die letzten Punkte.
        Die Läufe stehen in der Reihenfolge, in der sie endeten. Auf ihre Uhrzeit ist kein Verlass:
        Wurde die Uhr zurückgestellt, ist der neuere Lauf der mit der kleineren Zahl.
        """
        known, done = self.now["session"], self.now["done"]
        if not known or running == known:  # seit dem letzten Mal ist nichts zu Ende gegangen
            return
        sessions = [s for s in sessions if s.get("started")]
        order = [s["started"] for s in sessions]
        rest = sessions[order.index(known):] if known in order else [s for s in sessions if s["started"] > known]
        for state in rest:
            if state["started"] not in done:
                self.update(state, zone)

    def _turn(self, today):
        """Beginnt einen neuen Tag. Gibt True zurück, wenn sich etwas geändert hat."""
        now, day = self.now, today.isoformat()
        if now["day"] == day:
            return False
        if now["day"]:
            # Nur vorwärts: Eine zurückgestellte Uhr oder andere Zeitzone öffnet den Vortag nicht
            # noch mal. Mehr als ein Tag zurück heißt, dass die Uhr vorher falsch ging
            if (date.fromisoformat(now["day"]) - today).days == 1:
                return False
            if now["data"]:
                mc.write_json(str(self.folder / f"{now['day']}.json"), now["data"])
            self.past.pop(now["day"], None)
        now.update(day=day, data=mc.read_json(self.folder / f"{day}.json") or {})
        return True

    def update(self, state, zone):
        """Verbucht alles, was seit dem letzten Aufruf dazugekommen ist.

        Der Tag wechselt auch, wenn der Miner gestoppt ist. Sonst stünde Montag am Donnerstag noch als „Heute“ da.
        """
        session = state.get("started")
        with self.lock:
            now = self.now
            if not session and not now["day"]:
                return  # noch nie gelaufen
            changed = self._turn(datetime.now(ZoneInfo(zone)).date())
            if session and now["session"] != session:
                if now["session"]:
                    now["done"] = [*now["done"], now["session"]][-20:]
                now.update(session=session, seen={})
                changed = True
            for s in state.get("streamers", []) if session else []:
                current, seen = totals(s), now["seen"].get(s["name"], {})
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

    def watching(self, minutes=11):
        """Kanäle, die zuletzt Punkte fürs Zuschauen gaben (alle 5 Minuten fällig)."""
        with self.lock:
            recent = [(t, n) for n, t in self.watched.items() if time.time() - t < minutes * 60]
        return [n for _, n in sorted(recent, reverse=True)[:2]]

    def _days(self, days):
        """Die letzten Tage (None = alle) als Tag -> Kanäle, der älteste zuerst."""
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
        """Summen je Kanal über die letzten Tage und der erste Tag mit Daten."""
        with self.lock:
            result, found = {}, self._days(days)
            for data in found.values():
                for name, values in data.items():
                    add(result, name, values)
            return result, min(found, default=None)

    def daily(self, days):
        """Summen je Tag über alle Kanäle."""
        with self.lock:
            result = {}
            for day, data in self._days(days).items():
                result[day] = {}
                for values in data.values():
                    add(result, day, values)
            return {"today": self.now["day"], "days": result}
