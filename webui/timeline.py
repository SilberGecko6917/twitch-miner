"""Punkteverlauf eines Kanals: ausgedünnte Messwerte und Markierungen für das Diagramm."""
import re

LIMIT = 600
# Der Miner unterscheidet seine Markierungen nur über die Farbe
MARKS = {"#45c1ff": "streak", "#ffe045": "bet", "#36b535": "win", "#ff4545": "lose"}


def _list(data, key):
    rows = data.get(key) if isinstance(data, dict) else None
    return [r for r in rows if isinstance(r, dict) and isinstance(r.get("x"), (int, float))] \
        if isinstance(rows, list) else []


def thin(points, limit=LIMIT):
    """Behält ersten, letzten und je Abschnitt den kleinsten und größten Wert."""
    if len(points) <= limit:
        return points
    inner, parts, out = points[1:-1], (limit - 2) // 2, [points[0]]
    for i in range(parts):
        span = range(len(inner) * i // parts, len(inner) * (i + 1) // parts)
        low, high = min(span, key=lambda n: inner[n]["y"]), max(span, key=lambda n: inner[n]["y"])
        out += [inner[n] for n in sorted({low, high})]
    return out + [points[-1]]


def _mark(row):
    label = row.get("label") if isinstance(row.get("label"), dict) else {}
    text, kind = str(label.get("text") or ""), MARKS.get(row.get("borderColor"))
    if kind is None:
        return None
    if kind == "streak":  # "+300 - WATCH_STREAK"
        text = text.split(" - ")[0]
    elif kind == "bet":  # "Decision: 0 - Frage"
        text = re.sub(r"^Decision: \S+ - ", "", text)
    return {"x": row["x"], "text": text[:200], "kind": kind}


def build(data, since):
    """Verlauf ab since (Millisekunden) im Format der Oberfläche."""
    series = sorted((p for p in _list(data, "series") if isinstance(p.get("y"), (int, float))),
                    key=lambda p: p["x"])
    points, marks, before = [], [], None
    for p in series:
        if p["x"] >= since:
            points.append({"x": p["x"], "y": p["y"], "z": p.get("z")})
            if p.get("z") == "Raid":
                gain = p["y"] - before if before is not None else 0
                marks.append({"x": p["x"], "text": f"+{gain}" if gain > 0 else "", "kind": "raid"})
        before = p["y"]
    marks += [m for r in _list(data, "annotations") if r["x"] >= since and (m := _mark(r))]
    marks.sort(key=lambda m: m["x"])
    return {"points": thin(points), "marks": marks[-LIMIT:]}
