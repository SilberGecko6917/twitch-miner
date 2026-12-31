# -*- coding: utf-8 -*-
"""
Bet records: what a prediction looked like when the miner decided, and how it ended.

The log only knows the chosen answer and the gain. To tell why a bet went wrong, and what other settings would
have brought, the panel (webui/bet_analysis.py) needs all answers, also of predictions the miner left out.
One line per finished prediction in config/runtime/predictions.jsonl. Nothing here changes how the miner bets.

Started in run.py, after its switches (gate) are in place.
"""
import json
import logging
import os
import threading
import time
from pathlib import Path

from dateutil import parser

from TwitchChannelPointsMiner.classes.Twitch import Twitch
from TwitchChannelPointsMiner.classes.WebSocketsPool import WebSocketsPool

FILE = Path(__file__).resolve().parent / "config" / "runtime" / "predictions.jsonl"
KEEP = 3000
SETTLE = 30          # seconds between the end of a prediction and writing it down: our own result is a separate message
FORGET = 2 * 86400   # a prediction that never ended
FINAL = {"RESOLVED", "CANCELED"}

logger = logging.getLogger("TwitchChannelPointsMiner.bet_records")
_lock = threading.RLock()
_open = {}      # event id -> record
_answers = {}   # event id -> what Twitch said to our bet: None (accepted), an error code or "no_answer"
_installed = False


def outcomes(rows):
    """The answers as the library keeps them, or as Twitch sends them."""
    out = []
    for o in rows:
        top = o.get("top_points")
        if top is None:
            top = max((p.get("points") or 0 for p in o.get("top_predictors") or []), default=0)
        out.append({"id": o.get("id"), "title": o.get("title"), "users": int(o.get("total_users") or 0),
                    "points": int(o.get("total_points") or 0), "top": int(top)})
    return out


def _seconds(event):
    """How long the prediction was open, if Twitch says so."""
    try:
        return round((parser.parse(event["locked_at"]) - parser.parse(event["created_at"])).total_seconds())
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def created(streamer, event, known):
    """A new prediction. known: the library wants to bet on it."""
    if not streamer.settings.make_predictions or event["id"] in _open:
        return
    bet = streamer.settings.bet
    record = {"id": event["id"], "t": time.time(), "streamer": streamer.username, "title": event["title"].strip(),
              "window": event.get("prediction_window_seconds"), "status": "waiting"}
    if not known:
        poor = bet.minimum_points is not None and streamer.channel_points <= bet.minimum_points
        record.update(status="poor" if poor else "offline" if not streamer.is_online else "late",
                      balance=streamer.channel_points)
        if poor:
            record["minimum"] = bet.minimum_points
    for number in [n for n, r in _open.items() if r["t"] < time.time() - FORGET]:
        _open.pop(number)
        _answers.pop(number, None)
    _open[event["id"]] = record


def decided(event, active):
    """The miner has just made its choice: keep the numbers it was based on."""
    record = _open.get(event.event_id)
    decision, bet = event.bet.decision, event.bet.settings
    if record is None or not decision or decision.get("choice") is None:
        return
    skip, value = event.bet.skip()
    if not active:
        status = "late"
    elif skip:
        status, flt = "filter", bet.filter_condition
        record["filter"] = {"by": flt.by, "where": str(flt.where), "limit": flt.value, "value": value}
    elif decision["amount"] < 10:
        status = "small"
    else:
        error = _answers.pop(event.event_id, "no_answer")
        status = "refused" if error else "placed"
        if error:
            record["error"] = error
    record.update(status=status, balance=event.streamer.channel_points, choice=decision["choice"],
                  stake=decision["amount"], strategy=str(bet.strategy), gap=bet.percentage_gap,
                  before=outcomes(event.bet.outcomes), decided=time.time())


def updated(event):
    record = _open.get(event["id"])
    if record is None:
        return
    status = event.get("status")
    if status != "ACTIVE" and "open" not in record:
        record["open"] = _seconds(event) or round(time.time() - record["t"])
    if status not in FINAL:
        return
    record["after"] = outcomes(event["outcomes"])
    if status == "CANCELED":
        record["canceled"] = True
    else:
        ids = [o["id"] for o in record["after"]]
        winner = event.get("winning_outcome_id")
        record["winner"] = ids.index(winner) if winner in ids else None
    finish(event["id"])


def result(event):
    """Our own result, after the library has worked it out."""
    record = _open.get(event.event_id)
    if record is None or not event.result.get("type"):
        return
    # A placed bet can be confirmed although the answer to the request got lost
    record.update(status="placed", result=event.result["type"], gained=event.result["gained"])
    record.pop("error", None)
    finish(event.event_id)


def finish(number):
    record = _open[number]
    if not record.get("closing"):
        record["closing"] = True
        timer = threading.Timer(SETTLE, write, (number,))
        timer.daemon = True
        timer.start()


def compact(record):
    """Without the ids, which nobody needs later."""
    row = {k: v for k, v in record.items() if k not in ("closing", "decided")}
    for part in ("before", "after"):
        if part in row:
            row[part] = [{k: v for k, v in o.items() if k != "id"} for o in row[part]]
    if row.get("result") == "WIN" and row.get("winner") is None:
        row["winner"] = row.get("choice")
    return row


def write(number):
    with _lock:
        record = _open.pop(number, None)
        _answers.pop(number, None)
        if record is None or record["status"] == "waiting":  # betting was switched off in the meantime
            return
        try:
            fd = os.open(FILE, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as f:
                f.write(json.dumps(compact(record), ensure_ascii=False) + "\n")
        except OSError as error:
            logger.warning(f"Bet record not saved ({type(error).__name__})")


def trim():
    try:
        lines = FILE.read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError):
        return
    if len(lines) > KEEP:
        tmp = FILE.with_name(".tmp-predictions")
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            f.writelines(line + "\n" for line in lines[-KEEP:])
        os.replace(tmp, FILE)


def heard(ws, text):
    """Looks at a message of Twitch after the library has handled it."""
    if '"MESSAGE"' not in text or "predictions-" not in text:
        return
    data = json.loads(text)["data"]
    topic, _, channel = data["topic"].partition(".")
    message = json.loads(data["message"])
    kind, content = message.get("type"), message.get("data") or {}
    with _lock:
        if topic == "predictions-channel-v1":
            event = content["event"]
            if kind == "event-created" and event.get("status") == "ACTIVE":
                streamer = next((s for s in list(ws.streamers) if str(s.channel_id) == channel), None)
                if streamer is not None:
                    created(streamer, event, event["id"] in ws.events_predictions)
            elif kind == "event-updated":
                updated(event)
        elif topic == "predictions-user-v1" and kind == "prediction-result":
            event = ws.events_predictions.get(content["prediction"]["event_id"])
            if event is not None:
                result(event)


def guarded(task, *args):
    """A surprise here must never cost a bet or the connection."""
    try:
        return task(*args)
    except Exception as error:
        logger.warning(f"Bet record not complete ({type(error).__name__})")


def install():
    global _installed
    if _installed:
        return
    _installed = True
    guarded(trim)
    on_message, make, request = WebSocketsPool.on_message, Twitch.make_predictions, Twitch.post_gql_request

    def listen(ws, message):
        on_message(ws, message)
        guarded(heard, ws, message)

    def make_predictions(self, event):
        active = event.status == "ACTIVE"
        try:
            return make(self, event)
        finally:
            with _lock:
                guarded(decided, event, active)

    def post_gql_request(self, data, *args, **kwargs):
        response = request(self, data, *args, **kwargs)
        if isinstance(data, dict) and data.get("operationName") == "MakePrediction":
            guarded(answered, data, response)
        return response

    WebSocketsPool.on_message = staticmethod(listen)
    Twitch.make_predictions, Twitch.post_gql_request = make_predictions, post_gql_request


def answered(data, response):
    answer = ((response or {}).get("data") or {}).get("makePrediction")
    error = (answer or {}).get("error")
    _answers[data["variables"]["input"]["eventID"]] = (
        "no_answer" if answer is None else error.get("code") or "unknown" if error else None)
