"""Why bets went the way they did, and which settings would have brought more.

Uses the records of the miner (miner/bet_records.py): all answers of a prediction when the miner decided and
at the end. With them every prediction can be played again with other settings. Suggestions are only made if there
are enough bets and the difference is too clear for luck. Nothing is changed here, the panel asks first.
"""
import json
import math
import re
from collections import defaultdict

ENOUGH = 25        # finished predictions before anything is suggested
DIFFERENT = 10     # ... and in this many the suggestion must have changed something
SURE = 2.5         # standard errors, below that it may well be luck
STRATEGIES = ["SMART", "MOST_VOTED", "PERCENTAGE", "HIGH_ODDS", "SMART_MONEY", "NUMBER_1", "NUMBER_2"]
FILTERS = [("odds", "LTE", 2), ("odds", "LTE", 3), ("odds", "LTE", 5), ("odds", "GTE", 1.3), ("odds", "GTE", 1.5), ("odds", "GTE", 2)]
RANGES = [(0, 1.5), (1.5, 2.5), (2.5, None)]  # odds, for "where the points come from"
MAX_DELAY = 120    # seconds before the end, betting even earlier would be guessing
UNITS = {"k": 1e3, "M": 1e6, "B": 1e9}

# "Place 1.5k channel points on: Yes (BLUE), Points: 84.2k, Users: 312 (64.1%), Odds: 1.72 (58.14%)"
PLACE = re.compile(r"Place (\S+) channel points on: .* \(\w+\), Points: \S+, Users: \S+ \(([\d.]+)%\), Odds: ([\d.]+) \(([\d.]+)%\)", re.S)


def amount(text):
    """The rounded amount of the miner ("-4.07k") as a number."""
    m = re.fullmatch(r"([+-]?[\d.]+)([kMB]?)", str(text))
    return round(float(m[1]) * UNITS.get(m[2], 1)) if m else 0


def details(entries, head):
    """Stake and odds of older bets from the log. head(text) returns (channel, question) of a line.

    Returns {(channel, question): [(time, details)]}.
    """
    found, going = defaultdict(list), None
    for e in entries:
        text = e["msg"]
        if text.startswith("Going to complete bet for "):
            # Two at the same moment: better no details than the wrong ones
            going = None if going else head(text.removeprefix("Going to complete bet for "))
        elif m := PLACE.fullmatch(text):
            if going:
                found[going].append((e["t"], {"stake": amount(m[1]), "voters": float(m[2]), "odds": float(m[3]), "chance": float(m[4])}))
            going = None
        elif str(e.get("event") or "").startswith("BET_") and e["event"] != "BET_START":
            going = None
    return found


def load(file):
    """The records, oldest first. A half-written last line is left out."""
    rows = []
    try:
        with open(file, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    row = json.loads(line)
                    if isinstance(row, dict) and {"t", "streamer", "title", "status"} <= row.keys():
                        rows.append(row)
                except ValueError:
                    pass
    except OSError:
        pass
    return rows


# --- Playing a prediction again -------------------------------------------------
def shares(outcomes):
    """Share of voters, chance and odds per answer, rounded like in the miner (Bet.py)."""
    users, points = sum(o["users"] for o in outcomes), sum(o["points"] for o in outcomes)
    out = []
    for o in outcomes:
        voters = odds = 0
        if users and points:
            voters = round(100 * o["users"] / users, 2)
            odds = round(points / o["points"], 2) if o["points"] else 0
        out.append({"percentage_users": voters, "odds": odds, "odds_percentage": round(100 / odds, 2) if odds else 0,
                    "top_points": o["top"], "total_users": o["users"], "total_points": o["points"]})
    return out


def choose(outcomes, bet):
    """The answer a strategy takes. The same rules as Bet.calculate."""
    values, strategy = shares(outcomes), bet["strategy"]
    if strategy.startswith("NUMBER_"):
        number = int(strategy[7:]) - 1
        return number if number < len(outcomes) else 0
    if strategy == "SMART":
        close = len(values) > 1 and abs(values[0]["percentage_users"] - values[1]["percentage_users"]) < bet["percentage_gap"]
        key = "odds" if close else "total_users"
    else:
        key = {"MOST_VOTED": "total_users", "HIGH_ODDS": "odds", "PERCENTAGE": "odds_percentage", "SMART_MONEY": "top_points"}[strategy]
    return max(range(len(values)), key=lambda i: values[i][key])  # the first one wins a tie


def passes(outcomes, choice, flt):
    if not flt["enabled"]:
        return True
    values, by, limit = shares(outcomes), flt["by"], flt["value"]
    if by in ("total_users", "total_points"):
        value = sum(v[by] for v in values[:2])  # the miner only looks at the first two
    else:
        value = values[choice][by.replace("decision", "total")]
    return {"GT": value > limit, "LT": value < limit, "GTE": value >= limit, "LTE": value <= limit}[flt["where"]]


def payout(row, choice, stake):
    """What a stake on this answer would have gained. Counts with the final pool, without the real bet but with this one."""
    pool = [o["points"] for o in row["after"]]
    if row.get("result") in ("WIN", "LOSE"):
        pool[row["choice"]] = max(0, pool[row["choice"]] - row["stake"])
    winner = row["winner"]
    if choice != winner:
        return -stake if pool[winner] else 0  # nobody was right: everybody gets the stake back
    return round(stake * (sum(pool) + stake) / (pool[winner] + stake)) - stake


def replayable(row):
    return (bool(row.get("before")) and row.get("winner") is not None and row.get("result") != "REFUND"
            and len(row.get("after") or []) == len(row["before"]))


def play(row, bet):
    """(stake, gain) with these settings, (0, 0) if the miner would not have bet."""
    balance = row.get("balance") or 0
    choice = choose(row["before"], bet)
    if balance <= bet["minimum_points"] or not passes(row["before"], choice, bet["filter"]):
        return 0, 0
    stake = min(int(balance * bet["percentage"] / 100), bet["max_points"])
    if bet["stealth_mode"] and stake >= row["before"][choice]["top"]:
        stake = row["before"][choice]["top"] - 3
    return (stake, payout(row, choice, stake)) if stake >= 10 else (0, 0)


# --- One bet --------------------------------------------------------------------
def explain(row):
    """Everything the panel shows about one record."""
    out = {k: row[k] for k in ("status", "stake", "strategy", "error", "filter", "minimum", "window", "open", "balance") if row.get(k) is not None}
    before, after, choice, winner = row.get("before"), row.get("after"), row.get("choice"), row.get("winner")
    if before:
        now = shares(before)
        later = shares(after) if after and len(after) == len(before) else None
        out.update(odds=now[choice]["odds"], chance=now[choice]["odds_percentage"], voters=now[choice]["percentage_users"])
        out["answers"] = [{"title": o["title"], "users": o["users"], "voters": v["percentage_users"], "odds": v["odds"], "chance": v["odds_percentage"],
                           **({"final": later[i]["odds"]} if later else {}), "won": i == winner, "picked": i == choice}
                          for i, (o, v) in enumerate(zip(before, now))]
        if winner is not None:
            gap = row.get("gap") or 0
            out["right"] = [s for s in STRATEGIES[:5] if choose(before, {"strategy": s, "percentage_gap": gap}) == winner]
            if row["status"] != "placed" and replayable(row) and row.get("stake", 0) >= 10:
                out["would"] = payout(row, choice, row["stake"])
    elif after and winner is not None:
        out["answers"] = [{"title": o["title"], "users": o["users"], "won": i == winner, "picked": False} for i, o in enumerate(after)]
    out["reason"] = reason(row)
    return out


def reason(row):
    """In a word why a bet ended like this. None: nothing special to say."""
    if row.get("result") == "REFUND" or row.get("canceled"):
        return "canceled" if row.get("canceled") else "refunded"
    if row.get("result") != "LOSE":
        return None
    if not row.get("before"):
        return ("favorite" if row["chance"] >= 50 else "underdog") if row.get("chance") else None
    points, choice = [o["points"] for o in row["before"]], row["choice"]
    if not sum(points):
        return "blind"
    if points[choice] < max(points):
        return "underdog"
    final = [o["points"] for o in row.get("after") or []]
    return "flipped" if len(final) == len(points) and final[choice] < max(final) else "favorite"


# --- Sums -----------------------------------------------------------------------
def tally(rows):
    """Sums over finished bets. Everything about stakes only counts bets whose stake is known."""
    out = {"WIN": 0, "LOSE": 0, "REFUND": 0, "net": 0}
    known, reasons, ranges = [], defaultdict(int), [[0, 0, 0] for _ in RANGES]
    for r in rows:
        out[r["result"]] += 1
        out["net"] += r["points"]
        if r["result"] == "LOSE" and r.get("reason"):
            reasons[r["reason"]] += 1
        if r["result"] != "REFUND" and r.get("stake") and r.get("odds"):
            known.append(r)
            i = next(i for i, (_, high) in enumerate(RANGES) if high is None or r["odds"] < high)
            ranges[i][0] += 1
            ranges[i][1] += r["result"] == "WIN"
            ranges[i][2] += r["points"]
    out["reasons"] = dict(reasons)
    if known:
        staked = sum(r["stake"] for r in known)
        out.update(known=len(known), staked=staked, back=round(100 * (1 + sum(r["points"] for r in known) / staked), 1),
                   hits=round(100 * sum(r["result"] == "WIN" for r in known) / len(known), 1),
                   expected=round(sum(r["chance"] for r in known) / len(known), 1),
                   ranges=[{"from": low, "to": high, "played": n, "won": won, "net": net} for (low, high), (n, won, net) in zip(RANGES, ranges) if n])
    return out


def deviation(values):
    """The average in standard errors."""
    mean = sum(values) / len(values)
    spread = math.sqrt(sum((v - mean) ** 2 for v in values) / (len(values) - 1))
    return mean / (spread / math.sqrt(len(values))) if spread else math.copysign(99, mean) if mean else 0


def certainty(values):
    """How many standard errors the average is away from zero. 0 if there is too little to go by."""
    n = len(values)
    if n < ENOUGH or sum(v != 0 for v in values) < DIFFERENT:
        return 0
    mean, halves = sum(values) / n, (values[:n // 2], values[n // 2:])
    if any(sum(h) * mean <= 0 for h in halves):  # only a good (or bad) phase
        return 0
    return deviation(values)


def rate(played):
    return [gain / stake if stake else 0 for stake, gain in played]


def compare(rows, bet):
    """What every strategy would have made of the same predictions, the other settings unchanged."""
    out = []
    for s in dict.fromkeys([bet["strategy"], *STRATEGIES]):
        played = [play(r, {**bet, "strategy": s}) for r in rows]
        bets = [(stake, gain) for stake, gain in played if stake]
        out.append({"strategy": s, "net": sum(g for _, g in bets), "played": len(bets), "won": sum(g > 0 for _, g in bets), "current": s == bet["strategy"]})
    return sorted(out, key=lambda x: -x["net"])


def widespread(rows, gains):
    """Is there still an advantage without the channel that profits most? Otherwise it is a matter of that channel."""
    sums = defaultdict(float)
    for r, gain in zip(rows, gains):
        sums[r["streamer"]] += gain
    best = max(sums, key=sums.get, default=None)
    rest = [gain for r, gain in zip(rows, gains) if r["streamer"] != best]
    return len(rest) >= DIFFERENT and deviation(rest) >= 1


def better(rows, bet, everywhere=False):
    """The change with the clearest advantage, or None. everywhere: it has to help more than one channel."""
    now = [play(r, bet) for r in rows]
    base, best = rate(now), None
    changes = [("strategy", s, {**bet, "strategy": s}) for s in STRATEGIES if s != bet["strategy"]]
    if not bet["filter"]["enabled"]:
        changes += [("filter", f, {**bet, "filter": f}) for f in ({"enabled": True, "by": b, "where": w, "value": v} for b, w, v in FILTERS)]
    for key, value, changed in changes:
        then = [play(r, changed) for r in rows]
        gains = [a - b for a, b in zip(rate(then), base)]
        sure = certainty(gains) if not everywhere or widespread(rows, gains) else 0
        more = sum(g for _, g in then) - sum(g for _, g in now)
        if sure >= SURE and more > 0 and (best is None or sure > best[0]):
            best = sure, {"kind": key, "value": value, "count": len(rows), "now": sum(g for _, g in now), "then": sum(g for _, g in then)}
    return best and best[1]


def losing(rows, everywhere=False):
    """Do the bets really placed lose for sure?"""
    known = [r for r in rows if r["result"] != "REFUND" and r.get("stake") and r.get("odds")]
    rates = [r["points"] / r["stake"] for r in known]
    if certainty(rates) > -SURE or everywhere and not widespread(known, [-r for r in rates]):
        return None
    return {"kind": "pause", "count": len(known), "now": sum(r["points"] for r in known), "then": 0}


def earlier(records, bet):
    """Bets that came too late because the prediction was closed by hand: how much earlier would have been enough?"""
    late = [r for r in records if r["status"] == "late" and r.get("open") and r.get("window")]
    tried = len(late) + sum(r["status"] == "placed" for r in records)
    if bet["delay_mode"] != "FROM_END" or len(late) < 3 or len(late) < tried / 10:
        return None
    needed = sorted(math.ceil(r["window"] - r["open"]) + 2 for r in late)
    fits = [n for n in needed if bet["delay"] < n <= MAX_DELAY]
    if len(fits) < 3:
        return None
    return {"kind": "delay", "value": fits[math.ceil(len(fits) * .8) - 1], "count": len(late), "tried": tried}


def analyse(rows, records, settings):
    """rows: finished bets with details, records: everything the miner wrote down, both oldest first."""
    own = {s["username"]: s["overrides"] for s in settings["streamers"]}
    defaults = settings["defaults"]
    usable = [r for r in records if replayable(r)]

    def of(items, name):
        return [r for r in items if r["streamer"] == name]

    def rules(name):
        return {**defaults["bet"], **own.get(name, {}).get("bet", {})}

    def like_default(items, *keys):
        """Only channels for which the default settings decide."""
        return [r for r in items if not any(k in (own.get(r["streamer"], {}) if k == "make_predictions" else own.get(r["streamer"], {}).get("bet", {})) for k in keys)]

    advice = []
    base = like_default(usable, "strategy", "filter", "percentage_gap")
    general = better(base, defaults["bet"], everywhere=True)
    if not general and defaults["make_predictions"]:
        general = losing(like_default(rows, "make_predictions"), everywhere=True)
    if general:
        advice.append({"streamer": None, **general})
    if defaults["make_predictions"] and (late := earlier(like_default(records, "delay", "delay_mode"), defaults["bet"])):
        advice.append({"streamer": None, **late})

    channels = {}
    for name in dict.fromkeys(r["streamer"] for r in [*rows, *records]):
        mine, bet = of(usable, name), rules(name)
        channels[name] = {**tally(of(rows, name)), "replayed": len(mine), "strategies": compare(mine, bet) if mine else []}
        if not own.get(name, {}).get("make_predictions", defaults["make_predictions"]):
            continue
        found = better(mine, bet) or losing(of(rows, name))
        same = found and general and (found["kind"], found.get("value")) == (general["kind"], general.get("value"))
        if found and not (same and not own.get(name, {}).get("bet")):
            advice.append({"streamer": name, **found})
    left_out = [r for r in records if r["status"] == "filter" and replayable(r) and r.get("stake", 0) >= 10]
    return {"total": {**tally(rows), "replayed": len(base), "strategies": compare(base, defaults["bet"]) if base else []},
            "channels": channels, "advice": advice, "needed": ENOUGH,
            "filtered": {"count": len(left_out), "net": sum(payout(r, r["choice"], r["stake"]) for r in left_out)}}
