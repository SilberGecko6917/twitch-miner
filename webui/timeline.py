"""Points history of a channel: thinned out readings and marks for the chart."""
import re
from datetime import datetime
from zoneinfo import ZoneInfo

LIMIT = 600
QUIET_LIMIT = 40  # marks per frequent kind (bonus, watch, spent): several in a row become one
# The miner tells its annotations apart by color only
ANNOTATIONS = {"#45c1ff": "streak", "#ffe045": "bet", "#36b535": "win", "#ff4545": "lose"}
# Reason of a reading -> source of the points, named as in the ledger
SOURCES = {"Watch": "watch", "Claim": "claim", "Watch Streak": "streak", "Raid": "raid",
           "Prediction": "bets", "Refund": "bets"}
# Source -> kind of mark. Streaks and bets have their own annotations
MARKS = {"watch": "watch", "claim": "bonus", "raid": "raid"}
BET_WINDOW = 90_000  # a spending this close (ms) to a placed bet is the stake


def _list(data, key):
    rows = data.get(key) if isinstance(data, dict) else None
    return [r for r in rows if isinstance(r, dict) and isinstance(r.get("x"), (int, float))] \
        if isinstance(rows, list) else []


def thin(points, limit=LIMIT):
    """Keeps the first, the last, and the lowest and highest value of every section."""
    if len(points) <= limit:
        return points
    inner, parts, out = points[1:-1], (limit - 2) // 2, [points[0]]
    for i in range(parts):
        span = range(len(inner) * i // parts, len(inner) * (i + 1) // parts)
        low, high = min(span, key=lambda n: inner[n]["y"]), max(span, key=lambda n: inner[n]["y"])
        out += [inner[n] for n in sorted({low, high})]
    return out + [points[-1]]


def signed(amount):
    return f"+{amount}" if amount > 0 else str(amount)


def _mark(row):
    label = row.get("label") if isinstance(row.get("label"), dict) else {}
    text, kind = str(label.get("text") or ""), ANNOTATIONS.get(row.get("borderColor"))
    if kind is None:
        return None
    amount = None
    if kind == "streak":  # "+300 - WATCH_STREAK"
        text = text.split(" - ")[0]
        amount = int(text) if re.fullmatch(r"\+?\d+", text) else None
    elif kind == "bet":  # "Decision: 0 - question"
        text = re.sub(r"^Decision: \S+ - ", "", text)
    return {"x": row["x"], "text": text[:200], "kind": kind, "amount": amount, "count": 1}


def bundle(marks, start, end):
    """Combines frequent marks: at most QUIET_LIMIT, spread evenly over the time span."""
    if len(marks) <= QUIET_LIMIT:
        return marks
    groups, width = {}, max(1, (end - start) / QUIET_LIMIT)
    for m in marks:
        groups.setdefault(min(QUIET_LIMIT - 1, int((m["x"] - start) / width)), []).append(m)
    out = []
    for group in groups.values():
        amount = sum(m["amount"] for m in group)
        out.append({**group[-1], "text": signed(amount), "amount": amount, "count": len(group)})
    return out


def refunds(data, zone):
    """Refunded stakes: [(day, points)]. Only those whose stake is in the history too, the rest would be a guess."""
    series = sorted((p for p in _list(data, "series") if isinstance(p.get("y"), (int, float))), key=lambda p: p["x"])
    out, stakes = [], []
    for before, p in zip(series, series[1:]):
        change = p["y"] - before["y"]
        if p.get("z") == "Spent":
            stakes.append(-change)
        elif p.get("z") == "Refund" and change > 0 and change in stakes:
            stakes.remove(change)
            out.append((datetime.fromtimestamp(p["x"] / 1000, ZoneInfo(zone)).date().isoformat(), change))
    return out


def build(data, since):
    """History from since (milliseconds) on: {points: [{x, y, z, from}], marks: [{x, text, kind, amount, count}]}.

    z is the miner's reason for a reading. from says where the points since the previous point in the list
    came from (source -> amount), including the readings that were thinned out in between.
    """
    series = sorted((p for p in _list(data, "series") if isinstance(p.get("y"), (int, float))),
                    key=lambda p: p["x"])
    notes = [r for r in _list(data, "annotations")]
    bets = [r["x"] for r in notes if ANNOTATIONS.get(r.get("borderColor")) == "bet"]
    points, marks, before = [], {"raid": [], "bonus": [], "watch": [], "spent": []}, None
    for p in series:
        change = p["y"] - before if before is not None else 0
        before = p["y"]
        if p["x"] < since:
            continue
        source = SOURCES.get(p.get("z"), "other")
        if p.get("z") == "Spent":
            if any(abs(x - p["x"]) < BET_WINDOW for x in bets):
                source = "bets"
            elif change < 0:
                marks["spent"].append({"x": p["x"], "text": signed(change), "kind": "spent", "amount": change, "count": 1})
        kind = MARKS.get(source)
        if kind and change > 0:
            marks[kind].append({"x": p["x"], "text": signed(change), "kind": kind, "amount": change, "count": 1})
        points.append({"x": p["x"], "y": p["y"], "z": p.get("z"), "step": (source, change)})
    kept = thin(points)
    if kept:
        for kind in ("bonus", "watch", "spent"):
            marks[kind] = bundle(marks[kind], kept[0]["x"], kept[-1]["x"])
    out, origin, wanted = [], {}, {id(p) for p in kept}
    for p in points:
        source, change = p.pop("step")
        if out and change:
            origin[source] = origin.get(source, 0) + change
        if id(p) in wanted:
            out.append({**p, "from": origin})
            origin = {}
    events = [m for r in notes if r["x"] >= since and (m := _mark(r))]
    events += [m for kind in marks.values() for m in kind]
    return {"points": out, "marks": sorted(events, key=lambda m: m["x"])[-LIMIT:]}
