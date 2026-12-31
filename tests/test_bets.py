"""Offline test: bets. What the miner writes down about a prediction, why a bet was lost, what is suggested."""
import copy
import json
import random
import time
from types import SimpleNamespace

import bet_analysis as ba
import bet_records
import miner_config as mc
import run
from bets import BetBook
from TwitchChannelPointsMiner.classes.Settings import Settings
from TwitchChannelPointsMiner.classes.WebSocketsPool import WebSocketsPool
from TwitchChannelPointsMiner.classes.entities.Bet import Bet
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer
from TwitchChannelPointsMiner.logger import LoggerSettings

Settings.logger, Settings.enable_analytics = LoggerSettings(), False


def ok(text):
    print("OK", text)


# --- The real library with made-up messages ---------------------------------------
answer = {"data": {"makePrediction": {"error": None}}}
run.Twitch.post_gql_request = lambda self, data: answer
bet_records.install()
bet_records.SETTLE = 0.05
twitch = object.__new__(run.Twitch)
values = copy.deepcopy(mc.DEFAULTS["defaults"])
values["make_predictions"] = True
values["bet"].update(strategy="MOST_VOTED", percentage=10, minimum_points=100, stealth_mode=False, delay=0, max_points=5000)
values["bet"]["filter"].update(enabled=True, by="total_users", where="LTE", value=800)
streamer = Streamer("alpha", settings=run.streamer_settings(values))
streamer.channel_id, streamer.channel_points, streamer.is_online = "77", 5000, True
ws = SimpleNamespace(index=0, twitch=twitch, streamers=[streamer], events_predictions={}, last_message_timestamp=None,
                     last_message_type_channel=None, topics=[])


def stamp(seconds=0):
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + seconds)) + "Z"


count = 0


def send(topic, kind, data):
    global count
    count += 1
    WebSocketsPool.on_message(ws, json.dumps({"type": "MESSAGE", "data": {
        "topic": topic, "message": json.dumps({"type": kind, "data": {"timestamp": f"{stamp()[:-1]}.{count:06d}Z", **data}})}}))


def pool(a, b, users=(60, 40)):
    return [{"id": f"o{i}", "color": "BLUE", "title": ("Yes", "No")[i], "total_points": p, "total_users": u,
             "top_predictors": [{"points": p // 2}] if p else []} for i, (p, u) in enumerate(zip((a, b), users))]


def prediction(number, before, after=None, status="RESOLVED", winner="o1", window=2, own=None, early=False):
    def event(outcomes, state, **more):
        return {"event": {"id": number, "channel_id": "77", "title": f" Question {number} ", "created_at": stamp(), "status": state,
                          "prediction_window_seconds": window, "outcomes": outcomes, "locked_at": None, "winning_outcome_id": None, **more}}
    send("predictions-channel-v1.77", "event-created", event(pool(0, 0, (0, 0)), "ACTIVE"))
    send("predictions-channel-v1.77", "event-updated", event(before, "LOCKED" if early else "ACTIVE"))
    until = time.time() + 5
    while number in ws.events_predictions and not ws.events_predictions[number].bet.decision and time.time() < until:
        time.sleep(.05)
    time.sleep(.1)
    if own:
        user = {"prediction": {"event_id": number, "channel_id": "77", "result": own}}
        send("predictions-user-v1.1", "prediction-made", {"prediction": {**user["prediction"], "result": None}})
        send("predictions-user-v1.1", "prediction-result", user)
    send("predictions-channel-v1.77", "event-updated", event(after or before, status, winning_outcome_id=winner))
    time.sleep(.2)
    rows = ba.load(bet_records.FILE)
    assert rows and rows[-1]["id"] == number, (number, rows[-1:])
    return rows[-1]


row = prediction("lost", pool(6000, 4000), pool(6500, 9000), own={"type": "LOSE", "points_won": 0})
assert (row["status"], row["result"], row["gained"], row["stake"], row["choice"], row["winner"]) == ("placed", "LOSE", -500, 500, 0, 1), row
assert row["title"] == "Question lost" and row["before"][0] == {"title": "Yes", "users": 60, "points": 6000, "top": 3000} and row["balance"] == 5000
seen = ba.explain(row)
assert seen["reason"] == "flipped" and seen["chance"] == 59.88 and seen["right"] == ["HIGH_ODDS"], seen
ok("a lost bet: all answers, the stake, the winner and why")

row = prediction("won", pool(6000, 4000), winner="o0", own={"type": "WIN", "points_won": 800})
assert row["result"] == "WIN" and row["gained"] == 300 and ba.explain(row)["reason"] is None
row = prediction("back", pool(6000, 4000), status="CANCELED", winner=None, own={"type": "REFUND", "points_won": 0})
assert row["result"] == "REFUND" and row["gained"] == 0 and ba.explain(row)["reason"] == "canceled"
ok("won and called off")

row = prediction("big", pool(90000, 10000, (900, 100)))
assert row["status"] == "filter" and row["filter"] == {"by": "total_users", "where": "LTE", "limit": 800, "value": 1000}, row
assert ba.explain(row)["would"] == -500, ba.explain(row)
answer = {"data": {"makePrediction": {"error": {"code": "NOT_ENOUGH_POINTS"}}}}
row = prediction("no", pool(6000, 4000))
assert row["status"] == "refused" and row["error"] == "NOT_ENOUGH_POINTS" and "result" not in row
answer = {}
assert prediction("silent", pool(6000, 4000))["error"] == "no_answer"
answer = {"data": {"makePrediction": {"error": None}}}
row = prediction("closed", pool(6000, 4000), early=True)
assert row["status"] == "late" and row["open"] >= 0 and row["window"] == 2, row
streamer.channel_points = 90
row = prediction("poor", pool(6000, 4000))
assert row["status"] == "poor" and row["minimum"] == 100 and ba.explain(row)["answers"][1]["won"]
streamer.channel_points = 5000
ok("bets that were not placed: filter, refused, no answer, too late, too few points")

before = len(ba.load(bet_records.FILE))
streamer.settings.make_predictions = False
bet_records.guarded(bet_records.heard, ws, '{"type": "MESSAGE", "data": {"topic": "predictions-channel-v1.77", "message": "{}"}}')
bet_records.guarded(bet_records.heard, ws, '"MESSAGE" predictions- broken')
assert len(ba.load(bet_records.FILE)) == before and not bet_records._open
bet_records.KEEP = 3
bet_records.trim()
assert [r["id"] for r in ba.load(bet_records.FILE)] == ["silent", "closed", "poor"]
ok("strange messages do no harm, the file stays short")

# --- The analysis calculates like the miner ----------------------------------------
rng = random.Random(3)
settings = copy.deepcopy(mc.DEFAULTS)
for _ in range(400):
    n = rng.choice([2, 2, 3, 5])
    raw = [{"id": str(i), "title": "a", "color": "BLUE", "total_users": rng.randrange(0, 200), "total_points": rng.randrange(0, 90000),
            "top_predictors": [{"points": rng.randrange(1, 5000)}]} for i in range(n)]
    plain = {**settings["defaults"]["bet"], "strategy": rng.choice(ba.STRATEGIES), "percentage_gap": rng.randrange(0, 60),
             "filter": {"enabled": True, "by": rng.choice(mc.FILTER_KEYS), "where": rng.choice(mc.CONDITIONS), "value": rng.choice([1.5, 20, 100, 30000])}}
    real = Bet(copy.deepcopy(raw), run.BetSettings(**run.bet_values(plain)))
    real.update_outcomes(copy.deepcopy(raw))
    choice = real.calculate(100000)["choice"]
    mine = bet_records.outcomes(real.outcomes)
    assert ba.choose(mine, plain) == choice, (plain, mine)
    assert ba.passes(mine, choice, plain["filter"]) != real.skip()[0], (plain, mine)
ok("same choice and same filter as in the miner, 400 predictions")

record = {"before": [{"title": "a", "users": 5, "points": 1000, "top": 500}, {"title": "b", "users": 5, "points": 1000, "top": 500}],
          "winner": 0, "balance": 5000, "status": "placed", "choice": 1, "stake": 1000, "result": "LOSE", "gained": -1000}
record["after"] = [{**record["before"][0]}, {**record["before"][1], "points": 2000}]  # our 1000 are in there
assert ba.payout(record, 1, 1000) == -1000 and ba.payout(record, 0, 1000) == 500, "a stake changes the odds"
assert ba.payout({**record, "winner": 1, "result": "WIN"}, 1, 1000) == 500


# --- Suggestions --------------------------------------------------------------------
def world(rng, n, name="alpha", true=lambda p: p, start=0):
    """Predictions in which the first answer wins with true(its chance), and the bets the default settings place."""
    records, rows, bet = [], [], settings["defaults"]["bet"]
    for i in range(n):
        p = rng.uniform(.15, .85)
        points, users = rng.randrange(20000, 200000), rng.randrange(50, 500)
        lean = min(.95, max(.05, p + rng.uniform(-.1, .1)))
        sides = [{"title": t, "users": round(users * s), "points": round(points * q), "top": rng.randrange(3000, 9000)} for t, s, q in (("Yes", lean, p), ("No", 1 - lean, 1 - p))]
        r = {"t": start + i * 1000, "streamer": name, "title": f"{name} {i}", "status": "placed", "balance": 50000, "before": sides, "after": sides,
             "winner": 0 if rng.random() < true(p) else 1, "window": 120, "gap": 20, "strategy": bet["strategy"]}
        r["choice"] = ba.choose(sides, bet)
        r["stake"], r["gained"] = ba.play(r, bet)
        r["result"] = "WIN" if r["gained"] > 0 else "LOSE"
        records.append(r)
        rows.append({"t": r["t"], "streamer": name, "title": r["title"], "result": r["result"], "points": r["gained"], **ba.explain(r)})
    return rows, records


settings["defaults"]["make_predictions"] = True
settings["defaults"]["bet"]["filter"]["enabled"] = False
noise = sum(bool(ba.analyse(*world(random.Random(i), 150), settings)["advice"]) for i in range(200))
print(f"   suggestions out of pure luck: {noise} of 200")
assert noise <= 20, noise
rows, records = world(random.Random(1), 20, true=lambda p: 0)
assert not ba.analyse(rows, records, settings)["advice"], "too few"
ok("no suggestion from a few bets, and rarely one out of pure luck")

rows, records = world(random.Random(5), 120, true=lambda p: .95)  # the first answer nearly always wins there
other = world(random.Random(6), 120, "beta", start=500)
result = ba.analyse(sorted(rows + other[0], key=lambda r: r["t"]), sorted(records + other[1], key=lambda r: r["t"]), settings)
mine = next(a for a in result["advice"] if a["streamer"] == "alpha")
assert not any(a["streamer"] is None for a in result["advice"]), "one channel does not speak for all"
assert mine["kind"] == "strategy" and mine["value"] == "NUMBER_1" and mine["then"] > mine["now"], result["advice"]
assert result["channels"]["alpha"]["strategies"][0]["strategy"] == "NUMBER_1" and result["channels"]["alpha"]["replayed"] == 120
custom = copy.deepcopy(settings)
custom["streamers"] = [{"username": "alpha", "enabled": True, "overrides": {"bet": {"strategy": "NUMBER_1"}}}]
again = ba.analyse(rows, records, custom)
assert not any(a.get("value") == "NUMBER_1" for a in again["advice"]), "already set"
ok("a better strategy is found for the channel and not suggested twice")

lost = [{"streamer": "alpha", "result": "WIN" if i % 5 == 0 else "LOSE", "points": 90 if i % 5 == 0 else -100, "stake": 100, "odds": 1.9, "chance": 52} for i in range(60)]
advice = ba.analyse(lost, [], settings)["advice"]
assert advice[0]["kind"] == "pause" and advice[0]["count"] == 60 and advice[0]["now"] < 0, advice
custom["streamers"][0]["overrides"] = {"make_predictions": False}
assert not ba.analyse(lost, [], custom)["advice"], "betting is off there"
late = [{"t": i, "streamer": "alpha", "title": "x", "status": "late", "window": 120, "open": 100 + i} for i in range(5)]
assert ba.analyse([], late, settings)["advice"] == [{"streamer": None, "kind": "delay", "value": 21, "count": 5, "tried": 5}], ba.analyse([], late, settings)["advice"]
ok("stop betting where it only loses, bet earlier if too many come too late")

# --- Bet book: log, records and older bets --------------------------------------------
folder = run.CONFIG / "points"
folder.mkdir(exist_ok=True)
event = "EventPrediction(event_id=e1, streamer=Streamer(username=alpha, channel_id=1, channel_points=5k), title=Win (this)?)"
short = "EventPrediction: beta (5k points) - Second?"
lines = [(100, "BET_GENERAL", f"Going to complete bet for {event}"),
         (101, "BET_GENERAL", "Place 1.5k channel points on: Yes (sure) (BLUE), Points: 84.2k, Users: 312 (64.1%), Odds: 1.72 (58.14%)"),
         (400, "BET_LOSE", f"{event} - Decision: 0: Yes (sure) (BLUE) - Result: LOSE, Lost: -1.5k"),
         (900, "BET_WIN", f"{short} - Decision: 1: No (PINK) - Result: WIN, Gained: +1.23k")]
entries = [{"id": i, "t": t, "event": e, "msg": m} for i, (t, e, m) in enumerate(lines, 1)]
log = SimpleNamespace(last_id=lambda: len(entries), after=lambda n: [e for e in entries if e["id"] > n])
old = {"last": 4, "since": 100, "counts": {"WIN": 1, "LOSE": 1}, "rows": [
    {"t": 400, "streamer": "alpha", "title": "Win (this)?", "pick": "Yes (sure)", "result": "LOSE", "gain": "-1.5k"},
    {"t": 900, "streamer": "beta", "title": "Second?", "pick": "No", "result": "WIN", "gain": "+1.23k"}]}
mc.write_json(str(folder / "bets.json"), old)
records = run.CONFIG / "runtime" / "test.jsonl"
records.write_text(json.dumps({"t": 800, "streamer": "beta", "title": "Second?", "status": "placed", "choice": 1, "stake": 1000, "balance": 9000, "gap": 20, "strategy": "SMART",
                               "before": [{"title": "Yes", "users": 9, "points": 2000, "top": 5}, {"title": "No", "users": 1, "points": 1000, "top": 5}],
                               "after": [{"title": "Yes", "users": 9, "points": 2460, "top": 5}, {"title": "No", "users": 2, "points": 2000, "top": 5}],
                               "winner": 1, "result": "WIN", "gained": 1230}) + '\n{"half')
book = BetBook(folder / "bets.json", records)
book.update(log)
seen = book.summary(settings)
win, lose = seen["rows"]
assert lose["stake"] == 1500 and lose["odds"] == 1.72 and lose["reason"] == "favorite" and lose["points"] == -1500, lose
assert win["points"] == 1230 and win["strategy"] == "SMART" and win["answers"][1]["won"] and win["answers"][1]["picked"], win
assert seen["counts"] == {"WIN": 1, "LOSE": 1} and seen["analysis"]["total"]["net"] == -270 and seen["missed"] == []
assert book.summary(settings)["rows"] is seen["rows"], "nothing new, nothing to calculate"
assert BetBook(folder / "bets.json").summary(settings)["rows"][1]["stake"] == 1500, "saved, and works without records"
json.dumps(seen)
ok("the bet book adds stake and odds to older bets and everything else to new ones")
print("All tests passed.")
