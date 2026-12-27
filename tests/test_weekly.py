"""Offline test: the weekly report in Discord. When it is sent, what is in it, retries, limits of the card."""
import json
import tempfile
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import discord_card as dc
import miner_config as mc
import weekly
from ledger import Ledger

ZONE = ZoneInfo("Europe/Berlin")


def ok(text):
    print("OK", text)


def at(text):
    return datetime.fromisoformat(text).replace(tzinfo=ZONE).timestamp()


folder = Path(tempfile.mkdtemp())
days = {
    "2026-12-14": {"alpha": {"watch": [1000, 100]}},
    "2026-12-20": {"alpha": {"watch": [1000, 100]}},
    "2026-12-21": {"alpha": {"watch": [1000, 100], "streak": [450, 1], "other": [-5000, 0]}, "some_channel": {"claim": [500, 10]}},
    "2026-12-27": {"alpha": {"streak": [350, 1], "bets": [-300, 2]}, "gamma": {"raid": [250, 1]}, "delta": {"watch": [10, 1]}},
    "2026-12-28": {"alpha": {"watch": [7777, 1]}},
}
for day, data in days.items():
    if day != "2026-12-28":
        mc.write_json(str(folder / f"{day}.json"), data)
mc.write_json(str(folder / "current.json"), {"session": 1, "seen": {}, "day": "2026-12-28", "data": days["2026-12-28"]})
ledger = Ledger(folder)
earned = [{"name": "Sword *rare*", "game": "Mistwood", "at": at("2026-12-27T23:59")}, {"name": "Too late", "at": at("2026-12-28T00:01")},
          {"name": "Too early", "at": at("2026-12-20T23:59")}, {"name": "Unknown", "at": None}, {"name": "Emote", "game": None, "campaign": "Winter", "at": at("2026-12-21T00:00")}]

report = weekly.collect(ledger, earned, date(2026, 12, 21), "Europe/Berlin")
assert report["total"] == 2560 and report["before"] == 2000 and report["since"] is None, report
assert report["top"] == [("alpha", 1800), ("some_channel", 500), ("gamma", 250)], report["top"]
assert report["drops"] == [("Emote", "Winter"), ("Sword *rare*", "Mistwood")], report["drops"]
assert report["sums"]["streak"] == (800, 2) and report["sums"]["bets"] == (-300, 2)
ok("only this week counts, bets and spent points are not in the total")

german, english = (dc.words(dc.weekly(report, lang)) for lang in ("de", "auto"))
for part in ("vom 21.12. bis 27.12.", "**2.560 Punkte**", "28 % mehr", "Streaks: 800 (2×)", "Wetten: -300", "2. some\\_channel: 500", "- Sword \\*rare\\* (Mistwood)", "Belohnungen: 2"):
    assert part in german, (part, german)
for part in ("from Dec 21 to Dec 27", "**2,560 points**", "28% more"):
    assert part in english, (part, english)
first = weekly.collect(ledger, [], date(2026, 12, 14), "Europe/Berlin")
assert first["before"] is None and first["since"] is None and "davor" not in dc.words(dc.weekly(first, "de"))
assert weekly.collect(ledger, [], date(2026, 11, 2), "Europe/Berlin") is None
(folder / "2026-12-14.json").unlink()
assert weekly.collect(Ledger(folder), [], date(2026, 12, 21), "Europe/Berlin")["before"] is None, "half a week is no comparison"
assert "erst seit dem 20.12." in dc.words(dc.weekly(weekly.collect(Ledger(folder), [], date(2026, 12, 14), "Europe/Berlin"), "de"))
ok("both languages, comparison only with a full week, nothing for an empty week")

huge = {**report, "drops": [("x" * 500, "y" * 500)] * 60, "top": [("n" * 25, 10**9)] * 3}
card = dc.weekly(huge, "de")
parts = card["components"][0]["components"]
assert len(dc.words(card)) <= 4000 and len(parts) <= 39 and "und 52 weitere" in dc.words(card)
assert card["flags"] == dc.COMPONENTS_V2 and card["allowed_mentions"] == {"parse": []}
ok("the card stays within the limits of Discord")

# --- When it is sent --------------------------------------------------------
sent, status = [], [204]


def post(url, **kw):
    sent.append(kw["json"])
    if status[0] is None:
        raise dc.requests.ConnectionError("https://d/SECRET")
    return SimpleNamespace(status_code=status[0], ok=status[0] < 400)


dc.requests.post = post
settings, errors = mc.validate({"username": "me", "notifications": {"discord": {"enabled": True, "webhook_api": "https://d/SECRET"}}, "appearance": {"language": "de", "name": "Kumpel"}})
assert not errors and settings["notifications"]["discord"]["weekly"] is True, errors
file = folder / "weekly.json"


def run(book, when, changed=settings):
    before = len(sent)
    book.check(ledger, lambda: earned, changed, at(when))
    return len(sent) - before


book = weekly.WeeklyReport(file)
off = mc.validate({**settings, "notifications": {"discord": {**settings["notifications"]["discord"], "weekly": False}}})[0]
assert run(book, "2026-12-28T08:59") == 0 and run(book, "2026-12-28T09:01", off) == 0 and run(book, "2026-12-27T12:00") == 0
assert run(weekly.WeeklyReport(file), "2026-12-31T09:01") == 0, "too late, the next one comes on Monday"
assert run(book, "2026-12-28T09:00") == 1 and run(book, "2026-12-28T09:01") == 0
assert run(weekly.WeeklyReport(file), "2026-12-28T10:00") == 0, "not again after a restart"
assert sent[0]["username"] == "Kumpel" and "vom 21.12." in json.dumps(sent[0], ensure_ascii=False)
ok("once per week on Monday at 9, can be switched off")

file.unlink()
book = weekly.WeeklyReport(file)
for status[0], when in ((None, "2026-12-28T09:00"), (404, "2026-12-28T10:00")):
    try:
        run(book, when)
        raise AssertionError("a failed attempt went unnoticed")
    except RuntimeError as error:
        assert "SECRET" not in str(error)
    assert run(book, when.replace(":00", ":30")) == 0 and not file.exists()
status[0] = 204
assert run(book, "2026-12-28T11:00") == 1 and mc.read_json(file) == {"sent": "2026-12-21"}
ok("after a failure again an hour later, the address of the webhook stays out of the log")
print("ALL OK")
