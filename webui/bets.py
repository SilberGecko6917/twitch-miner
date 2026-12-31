"""Bet book: results of the bets, read from the miner's log.

The log is shortened all the time. The results stay here. What the miner writes down about every prediction
(miner/bet_records.py) is added to them for the analysis (bet_analysis.py).
"""
import re
import threading
from collections import defaultdict

import bet_analysis
import miner_config as mc

KEEP = 500
RESULT = re.compile(r"(.*) - Decision: \w+: (.*) \(\w+\) - Result: (WIN|LOSE|REFUND), \w+: (\S+)", re.S)
# Long and short form ("less" in the logger settings) of the miner
HEADS = [re.compile(r"EventPrediction\(event_id=[^,]*, streamer=Streamer\(username=(\w+),.*?\), title=(.*)\)", re.S),
         re.compile(r"EventPrediction: (\w+) \([^)]*\) - (.*)", re.S)]


def parse(message):
    """Channel, question, chosen answer, result and gain of a finished bet."""
    result = RESULT.fullmatch(message)
    head = result and next((m for p in HEADS if (m := p.fullmatch(result[1]))), None)
    if not head:
        return None
    return {"streamer": head[1], "title": head[2], "pick": result[2], "result": result[3], "gain": result[4]}


def head(text):
    """(channel, question) of a line about a prediction."""
    return next((m.groups() for p in HEADS if (m := p.fullmatch(text))), None)


class BetBook:
    def __init__(self, file, records=None):
        self.file, self.records = file, records  # records: predictions.jsonl of the miner
        self.cache = None, None
        self.lock = threading.Lock()
        self.now = mc.read_json(file)
        if not self._usable(self.now):
            if self.now is not None:
                mc.set_aside(file)
            self.now = {"last": 0, "since": None, "counts": {}, "rows": []}

    @staticmethod
    def _usable(now):
        return (isinstance(now, dict) and {"last", "since", "counts", "rows"} <= now.keys()
                and isinstance(now["counts"], dict) and isinstance(now["rows"], list))

    def update(self, log):
        """Takes over new entries from the log (EventLog)."""
        with self.lock:
            now, newest = self.now, log.last_id()
            if "details" not in now:
                self._look_up(log)
            if newest and newest < now["last"]:
                now["last"] = 0  # the log started over
            fresh = log.after(now["last"])
            if not fresh:
                return
            changed = now["since"] is None
            now["since"] = now["since"] or fresh[0]["t"]
            now["last"] = fresh[-1]["id"]
            for e in fresh:
                kind, text = e.get("event"), e["msg"]
                row = parse(text) if kind in ("BET_WIN", "BET_LOSE", "BET_REFUND") else None
                if row:
                    now["rows"].append({"t": e["t"], **row})
                    key = row["result"]
                elif kind == "BET_FAILED":
                    key = "FAILED"
                elif kind == "BET_FILTERS" and (text.startswith("Skip betting") or " have only " in text):
                    key = "SKIPPED"
                else:
                    continue
                now["counts"][key] = now["counts"].get(key, 0) + 1
                changed = True
            del now["rows"][:-KEEP]
            if changed:
                mc.write_json(str(self.file), now)

    def _look_up(self, log):
        """Once: stakes and odds of the bets from before the records, as far as the log still has them."""
        found = bet_analysis.details(log.after(0), head)
        for row in self.now["rows"]:
            fits = [d for t, d in found.get((row["streamer"], row["title"]), []) if 0 <= row["t"] - t < 86400]
            if fits:
                row.update(fits[-1])
        self.now["details"] = True
        mc.write_json(str(self.file), self.now)

    def _finished(self, records):
        """The finished bets with everything known about them."""
        known = defaultdict(list)
        for r in records:
            if r.get("result"):
                known[r["streamer"], r["title"], r["result"]].append(r)
        out = []
        for row in self.now["rows"]:
            row = {**row, "points": bet_analysis.amount(row["gain"])}
            # The record starts with the prediction, "open" and the time until the result lie in between
            match = [r for r in known[row["streamer"], row["title"], row["result"]] if 0 <= row["t"] - r["t"] < 2 * 86400]
            if match:
                record = max(match, key=lambda r: r["t"])
                known[row["streamer"], row["title"], row["result"]].remove(record)
                row.update(bet_analysis.explain(record), points=record["gained"])
            elif reason := bet_analysis.reason(row):
                row["reason"] = reason
            out.append(row)
        return out

    def summary(self, settings):
        with self.lock:
            try:
                info = self.records.stat()
                stamp = info.st_mtime_ns, info.st_size
            except (OSError, AttributeError):
                stamp = None
            key = stamp, self.now["last"], repr((settings["defaults"], settings["streamers"]))
            if self.cache[0] != key:
                records = bet_analysis.load(self.records) if stamp else []
                rows = self._finished(records)
                missed = [{"t": r["t"], "streamer": r["streamer"], "title": r["title"], **bet_analysis.explain(r)}
                          for r in records if r["status"] != "placed"]
                self.cache = key, {"rows": rows[::-1][:100], "missed": missed[::-1][:100],
                                   "analysis": bet_analysis.analyse(rows, records, settings)}
            return {"since": self.now["since"], "counts": dict(self.now["counts"]), **self.cache[1]}
