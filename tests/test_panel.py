"""Offline test: panel backend. Contract, languages, images, history, appearance, corrupt files."""
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

FOLDER = Path(tempfile.mkdtemp())
CONFIG, ANALYTICS = FOLDER / "config", FOLDER / "analytics"
(CONFIG / "runtime").mkdir(parents=True)
ANALYTICS.mkdir()
os.environ.update(CONFIG_DIR=str(CONFIG), ANALYTICS_DIR=str(ANALYTICS))

import miner_config as mc  # noqa: E402
import app as panel  # noqa: E402
import messages  # noqa: E402
import timeline  # noqa: E402
from bets import BetBook  # noqa: E402
from eventlog import EventLog  # noqa: E402
from ledger import Ledger  # noqa: E402
from messages import Message  # noqa: E402

HEAD = {"X-Miner-UI": "1", "X-Miner-Lang": "en"}
now = time.time()


def ok(text):
    print("OK", text)


web = panel.app.test_client()
stranger = panel.app.test_client()
password = (CONFIG / "initial_password.txt").read_text().strip()
assert web.post("/api/login", json={"password": password}, headers=HEAD, base_url="https://localhost").status_code == 200


def get(path, status=200, lang="en"):
    response = web.get(path, headers={"X-Miner-Lang": lang} if lang else {}, base_url="https://localhost")
    assert response.status_code == status, (path, response.status_code, response.data[:200])
    return response.get_json() if response.mimetype == "application/json" else response


# --- Appearance and settings ----------------------------------------------
assert stranger.get("/api/me").get_json() == {"logged_in": False, "protected": True, "name": "Twitch Miner", "color": "#9146ff",
                                              "variant": "expressive", "language": "auto"}
old = json.loads(json.dumps(mc.DEFAULTS))  # complete file of the first version, with the values of that time
old["username"], old["appearance"] = "me", {"name": "My Miner", "logo": ""}
old["defaults"]["make_predictions"] = True
old["defaults"]["bet"].update(percentage=5, max_points=50000)
old["streamers"] = [{"username": "a", "enabled": True, "overrides": {"bet": {"percentage": 7}}}]
del old["hunt"]
checked, errors = mc.validate(old)
assert not errors and {k: v for k, v in checked.items() if k not in ("appearance", "hunt")} == {k: v for k, v in old.items() if k != "appearance"}
assert checked["appearance"] == {"name": "My Miner", "logo": "", "color": "#9146ff", "variant": "expressive", "language": "auto"}
assert checked["hunt"] == {"enabled": True, "games": [], "skip": [], "languages": ["de", "en"], "suggest": False}
for languages, good in ((["fr", "zh_hk"], True), ([], True), (["de", "de"], True), (["German"], False), (["de", 5], False), ([f"a{c}" for c in "abcdefghijk"], False)):
    result, errors = mc.validate({"username": "me", "hunt": {"languages": languages}})
    assert (not errors) == good and (not good or result["hunt"]["languages"] == list(dict.fromkeys(languages))), (languages, errors)
mc.write_json(str(panel.SETTINGS), old)
read = get("/api/settings")
assert read["settings"]["defaults"] == old["defaults"]
ok("an old settings.json stays valid as it is, new fields get their default")
new = mc.validate({})[0]["defaults"]
template = json.loads(panel.TEMPLATE.read_text("utf-8"))
for values in (new, template["defaults"]):
    assert values["make_predictions"] is False and values["bet"]["percentage"] == 2 and values["bet"]["max_points"] == 5000
assert template["appearance"] == mc.DEFAULTS["appearance"] and template["hunt"] == mc.DEFAULTS["hunt"]
ok("new installations start without bets")


def save(values, status, lang="en"):
    response = web.put("/api/settings", json={"settings": values, "rev": get("/api/settings")["rev"]}, headers={**HEAD, "X-Miner-Lang": lang}, base_url="https://localhost")
    assert response.status_code == status, response.data
    return response.get_json()


e = read["settings"]
e["appearance"].update(color="#7C4DFF", variant="tonal", language="de")
assert save(e, 200)["settings"]["appearance"]["color"] == "#7c4dff"
me = stranger.get("/api/me").get_json()
assert me["color"] == "#7c4dff" and me["variant"] == "tonal" and me["language"] == "de"
good = {"name": "x", "logo": "", "color": "#7c4dff", "variant": "tonal", "language": "en"}
for field, values in {"color": ["red", "#fff", "#12345g", "#7c4dff;x", "", None, 5, "#7c4dff\n"], "variant": ["neon", "", None, 5, ["tonal"]], "language": ["fr", "", None, 5]}.items():
    for value in values:
        e["appearance"] = {**good, field: value}
        assert f"appearance.{field}" in save(e, 422)["fields"], (field, value)
panel.SETTINGS.write_text(json.dumps({**old, "appearance": {"name": "x", "color": "url(x)", "variant": {}, "language": []}}))
assert {k: stranger.get("/api/me").get_json()[k] for k in ("color", "variant", "language")} == {"color": "#9146ff", "variant": "expressive", "language": "auto"}
ok("color, variant and language are checked, the login page never gets anything invalid")
mc.write_json(str(panel.SETTINGS), old)
backup = json.dumps({"appearance": {"color": "#00ff00", "variant": "vibrant", "language": "en"}, "hunt": {"games": ["Chess"]}, "notifications": {"matrix": {"password": "__gesetzt__"}}})
imported = web.post("/api/settings/import", json={"text": backup}, headers=HEAD, base_url="https://localhost").get_json()["settings"]
assert imported["appearance"] == {"name": "My Miner", "logo": "", "color": "#00ff00", "variant": "vibrant", "language": "en"}
assert imported["hunt"] == {"enabled": True, "games": ["Chess"], "skip": [], "languages": ["de", "en"], "suggest": False} and imported["notifications"]["matrix"]["password"] == ""
assert get("/api/meta")["variants"] == mc.VARIANTS and get("/api/meta")["languages"] == ["auto", "de", "en"]
ok("backup and import know the new settings, and the placeholder of older backups")
e["appearance"] = good
for wish, wrong in (({"enabled": "yes"}, "hunt.enabled"), ({"games": "Chess"}, "hunt.games.0"), ({"games": ["Chess", ""]}, "hunt.games.1"), ({"skip": [5]}, "hunt.skip.0"),
                    ({"games": [f"g{i}" for i in range(31)]}, "hunt.games"), ({"games": ["x" * 101]}, "hunt.games.0")):
    e["hunt"] = {**mc.DEFAULTS["hunt"], **wish}
    assert wrong in save(e, 422)["fields"], (wish, wrong)
e["hunt"] = {"enabled": True, "games": [" Chess ", "chess", "Sims"], "skip": ["id-1"]}
assert save(e, 200)["settings"]["hunt"] == {"enabled": True, "games": ["Chess", "Sims"], "skip": ["id-1"], "languages": ["de", "en"], "suggest": False}
ok("settings of the drop hunter are checked, duplicates disappear")

# --- Languages ------------------------------------------------------------
fields = set(re.findall(r"\{(\w+)\}", " ".join(messages.TEXTS["does_not_fit"])))
assert fields == {"path", "problem"}
for key, texts in messages.TEXTS.items():
    assert len(texts) == 2 and all(texts), key
    assert set(re.findall(r"\{(\w+)\}", texts[0])) == set(re.findall(r"\{(\w+)\}", texts[1])), key
source = "".join(p.read_text("utf-8") for p in Path("/app/webui").glob("*.py")) + Path("/app/run.py").read_text("utf-8") + Path("/app/health.py").read_text("utf-8")
unused = {k for k in messages.TEXTS if f'"{k}"' not in source.replace(f'    "{k}": (', "")}
assert not unused, unused
e["defaults"]["bet"]["percentage"] = 0
assert save(e, 422, "de") == {"error": "Einige Eingaben stimmen noch nicht.", "fields": {"defaults.bet.percentage": "Muss zwischen 1 und 100 liegen."}}
assert save(e, 422, "en") == {"error": "Some entries are not right yet.", "fields": {"defaults.bet.percentage": "Must be between 1 and 100."}}


def refused(headers):
    return stranger.get("/api/state", headers=headers).get_json()["error"]


e["defaults"]["bet"]["percentage"] = 5
for language, accept, expected in (("auto", "de-AT,de;q=0.9,en;q=0.5", "Bitte anmelden."), ("auto", "fr,en;q=0.5", "Please sign in."), ("auto", "", "Please sign in."),
                                   ("de", "en", "Bitte anmelden."), ("en", "de", "Please sign in.")):
    e["appearance"]["language"] = language
    save(e, 200)
    assert refused({"Accept-Language": accept}) == expected, (language, accept)
assert refused({"X-Miner-Lang": "de"}) == "Bitte anmelden." and refused({"X-Miner-Lang": "xx", "Accept-Language": "de"}) == "Please sign in."
nested = Message("does_not_fit", path="a.b", problem=Message("range", low=1, high=5))
assert messages.unpack(json.loads(json.dumps(nested.pack()))) == nested and nested.say("de") == "Die Datei passt nicht. a.b: Muss zwischen 1 und 5 liegen."
for text, status, de in (("def x(:", 422, "gültige run.py"), ("x = 1", 422, "kein Twitch Channel Points Miner"), ("{", 422, "keine gültige Sicherung"), ('{"priority": []}', 422, "Mindestens eine Regel")):
    response = web.post("/api/settings/import", json={"text": text}, headers={**HEAD, "X-Miner-Lang": "de"}, base_url="https://localhost")
    assert response.status_code == status and de in response.get_json()["error"], (text, response.data)
notes = web.post("/api/settings/import", json={"text": "import os\nTwitchChannelPointsMiner(username='me', priority=pick()).mine([Streamer(pick())], followers=True)"}, headers=HEAD, base_url="https://localhost").get_json()
assert "a channel without a readable name" in notes["notes"], notes
ok("both languages have the same texts and placeholders, the header decides, then the setting, then the browser")


class Reply:
    ok, status_code = True, 200


sent = []
panel.notify.requests.post = lambda url, **kw: sent.append(kw) or Reply()
for lang, word in (("de", "Testnachricht"), ("en", "Test message")):
    response = web.post("/api/notify/discord/test", json={"webhook_api": "https://example.com/x", "events": []}, headers={**HEAD, "X-Miner-Lang": lang}, base_url="https://localhost")
    assert response.status_code == 200 and word in json.dumps(sent.pop()["json"]), response.data
Reply.status_code = 404
response = web.post("/api/notify/discord/test", json={"webhook_api": "https://example.com/x", "events": []}, headers=HEAD, base_url="https://localhost")
assert response.status_code == 502 and "error 404" in response.get_json()["error"]
ok("test messages speak the language of the panel")

# --- Health check -----------------------------------------------------------
report = {"checked": now, "checks": [{"key": "points", "state": "warning", "since": now - 60, "text": Message("health_points_none", minutes=50).pack()}]}
mc.write_json(str(panel.STATE), {"status": "running", "heartbeat": now, "health": report})
assert get("/api/state")["health"] == {"checked": now, "checks": [{"key": "points", "state": "warning", "since": now - 60, "text": Message("health_points_none", minutes=50).say("en")}]}
assert "50 Minuten" in get("/api/state", lang="de")["health"]["checks"][0]["text"]
mc.write_json(str(panel.STATE), {"status": "running", "heartbeat": now - 600, "health": report})
gone = get("/api/state")["health"]
assert [(c["key"], c["state"]) for c in gone["checks"]] == [("miner", "error")] and "10 minutes" in gone["checks"][0]["text"], gone
for quiet in ({"status": "paused", "health": report}, {"status": "running"}, {"status": "running", "health": None}):
    mc.write_json(str(panel.STATE), {"heartbeat": now, **quiet})
    assert get("/api/state")["health"] is None, quiet
ok("the result of the health check arrives in the language of the panel, a miner that is gone is the only problem shown")
old["hunt"] = {"enabled": True, "games": ["Chess", "Sims"], "skip": ["skipped"]}
mc.write_json(str(panel.SETTINGS), old)

# --- State ----------------------------------------------------------------
row = {"points": 5, "gained": 0, "title": None, "game": None, "viewers": None, "history": {}}
streak = {"count": 5, "state": "ACTIVE", "bonus": 450, "missed": None, "expires_at": None}
slot = {"name": "a", "title": "T", "game": "G", "viewers": 3, "since": now, "minutes": 4, "reason": "order", "next_bonus_at": None, "drop": None}
state = {"status": "running", "started": now - 50, "uptime_since": now - 90000, "last_active": now, "heartbeat": now, "slots": [slot, {**slot, "name": "visitor", "guest": True}],
         "guests": [{"name": "visitor", "gained": 10, "history": {}}], "pending": [Message("account").pack(), "Old text"],
         "streamers": [{"name": "a", "online": True, "streak": streak, **row}, {"name": "b", "online": False, **row}]}
pictures = panel.AVATARS
pictures.mkdir(parents=True)
panel.DROP_IMAGES.mkdir()
(pictures / "a").write_bytes(b"\x89PNG\r\n\x1a\npicture")
(pictures / "visitor").write_bytes(b"\xff\xd8\xffvisitor")
mc.write_json(str(panel.STATE), state)
z = get("/api/state")
mark = z["streamers"][0]["avatar"]
assert re.fullmatch(r"[0-9a-f]{10}", mark) and z["streamers"][1]["avatar"] is None
assert z["slots"][0] == {**slot, "guest": False, "avatar": mark} and z["slots"][1]["guest"] is True and z["slots"][1]["avatar"]
assert z["uptime_since"] == now - 90000 and z["started"] == now - 50 and z["watching"] == ["a", "visitor"] and "last_active" not in z and "guests" not in z
assert [(s["watching"], s["streak"]) for s in z["streamers"]] == [(True, streak), (False, None)] and z["login_problem"] is False
assert z["pending"] == ["Twitch account", "Old text"] and get("/api/state", lang="de")["pending"] == ["Twitch-Konto", "Old text"]
mc.write_json(str(panel.STATE), {**state, "status": "error", "error": "in English", "problem": [["username", Message("name").pack()], [None, Message("nothing_saved").pack()]]})
assert get("/api/state", lang="de")["error"] == "username: Nur Buchstaben, Ziffern und _ (höchstens 25 Zeichen).; Noch keine Einstellungen gespeichert."
assert "problem" not in get("/api/state")
mc.write_json(str(panel.STATE), {**state, "heartbeat": now - 60})
z = get("/api/state")
assert z["status"] == "offline" and z["slots"] == [] and not z["streamers"][0]["watching"] and z["uptime_since"] == now - 90000
mc.write_json(str(panel.STATE), {**state, "heartbeat": now - 1000, "last_active": now - 1000})
assert get("/api/state")["uptime_since"] is None
older = {k: v for k, v in state.items() if k not in ("slots", "uptime_since", "last_active", "guests", "pending")}
mc.write_json(str(panel.STATE), older)
z = get("/api/state")
assert z["slots"] == [] and z["uptime_since"] == now - 50 and z["pending"] == []
panel.STATE.unlink()
z = get("/api/state")
assert z["status"] == "offline" and z["slots"] == [] and z["uptime_since"] is None
ok("state with slots, guests, streaks, uptime and pictures, also offline, from an older version and empty")

# --- Images ---------------------------------------------------------------
response = get(f"/avatar/a?v={mark}")
assert response.data.endswith(b"picture") and response.mimetype == "image/png" and response.headers["Cache-Control"] == "public, max-age=31536000, immutable"
assert response.headers["X-Content-Type-Options"] == "nosniff"
for address in ("/avatar/a", "/avatar/a?v=0000000000"):
    assert get(address).headers["Cache-Control"] == "no-cache", "only an address that changes with the picture may be kept forever"
assert web.get("/avatar/a", headers={"If-None-Match": response.headers["ETag"]}, base_url="https://localhost").status_code == 304
tmp = pictures / ".tmp-x"
tmp.write_bytes(b"\x89PNG\r\n\x1a\nnew picture")
os.replace(tmp, pictures / "a")
mc.write_json(str(panel.STATE), state)
fresh = get("/api/state")["streamers"][0]["avatar"]
assert fresh != mark and get(f"/avatar/a?v={mark}").headers["Cache-Control"] == "no-cache" and "immutable" in get(f"/avatar/a?v={fresh}").headers["Cache-Control"]
ok("a new profile picture gets a new address, everything else stays in the browser forever")
(pictures / "evil").write_bytes(b"<svg onload=alert(1)>")
(panel.DROP_IMAGES / ("f" * 32)).write_bytes(b"\xff\xd8\xffjpg")
assert get("/avatar/A").status_code == 200 and get("/dropimg/" + "f" * 32).mimetype == "image/jpeg" and "immutable" in get("/dropimg/" + "f" * 32).headers["Cache-Control"]
for path in ("/avatar/b", "/avatar/evil", "/avatar/..", "/avatar/../web_auth.json", "/avatar/..%2fweb_auth.json", "/avatar/%2e%2e%2f%2e%2e%2fweb_auth.json",
             "/avatar/.tmp-x", "/avatar/a%00", "/avatar/a%0a", "/dropimg/" + "e" * 32, "/dropimg/" + "F" * 32, "/dropimg/..%2favatars%2fa", "/dropimg/a"):
    get(path, 404)
assert stranger.get("/avatar/a").status_code == 401 and stranger.get("/dropimg/" + "f" * 32).status_code == 401 and stranger.get("/api/drops").status_code == 401
ok("images only for those who are signed in, only with a valid name and content")

# --- Drops ----------------------------------------------------------------
assert get("/api/drops") == {"updated": None, "twitch": None, "active": [], "available": [], "earned": [], "suggestions": None, "games": [{"name": "Chess", "state": "unknown"}, {"name": "Sims", "state": "unknown"}]}
busy = {"state": "watching", "channel": "visitor", "minutes": 7, "until": None}
mc.write_json(str(panel.DROPS), {
    "updated": 5, "active": [{"ends_at": now - 1}, {"ends_at": now + 60}],
    "available": [{"id": "x", "ends_at": None, "hunt": busy}, {"ends_at": 1}, {"id": "skipped", "hunt": busy}, {"id": "back", "hunt": {**busy, "state": "skipped"}}, {"campaign": "from an older version"}],
    "earned": [{"name": str(i), "kind": "belohnung" if i else "drop"} for i in range(80)], "stock": [{"secret": 1}], "suggestions": {"state": "ok"}, "games": [{"name": "chess", "state": "open"}]})
d = get("/api/drops")
assert set(d) == {"updated", "twitch", "active", "available", "earned", "games", "suggestions"} and d["suggestions"] is None and len(d["active"]) == 1 and len(d["earned"]) == 60
assert [r["hunt"]["state"] for r in d["available"]] == ["watching", "skipped", "searching", "searching"] and d["available"][0]["hunt"] == busy
assert d["available"][3]["id"] is None and d["available"][3]["categories"] == [] and [e["kind"] for e in d["earned"][:2]] == ["drop", "reward"]
assert d["games"] == [{"name": "Chess", "state": "open"}, {"name": "Sims", "state": "unknown"}]
panel.STATE.unlink()
assert get("/api/drops")["available"][0]["hunt"]["state"] == "waiting", "nothing is watched while the miner is off"
for part in ({"hunt": {**old["hunt"], "enabled": False}}, {"priority": ["STREAK", "ORDER"]}, {"defaults": {**old["defaults"], "claim_drops": False}}):
    mc.write_json(str(panel.SETTINGS), {**old, **part})
    assert {r["hunt"]["state"] for r in get("/api/drops")["available"]} == {"skipped", "off"}, part
mc.write_json(str(panel.SETTINGS), old)
mc.write_json(str(panel.SETTINGS), {**old, "hunt": {**old["hunt"], "suggest": True}})
assert get("/api/drops")["suggestions"] == {"state": "ok"}
mc.write_json(str(panel.SETTINGS), old)
ok("drops: what has expired is gone, 60 received ones at most, changed hunter settings show at once")

mc.write_json(str(panel.DROPS), {"earned": [{"key": "reward:a:1", "kind": "reward", "watched": [{"channel": "x", "minutes": 3}]}, {"key": "drop:1", "kind": "drop"}, {"kind": "reward"}]})
ticked = lambda: [e["redeemed"] for e in get("/api/drops")["earned"]]
assert ticked() == [False, False, False] and get("/api/drops")["earned"][2]["key"] is None and get("/api/drops")["earned"][0]["watched"][0]["minutes"] == 3
def tick(status=200, **entry):
    assert web.post("/api/drops/redeemed", json=entry, headers=HEAD, base_url="https://localhost").status_code == status, entry


tick(key="reward:a:1", redeemed=True), tick(key="reward:a:1", redeemed=True)
assert ticked() == [True, False, False] and mc.read_json(str(panel.REDEEMED)) == ["reward:a:1"]
tick(key="reward:a:1", redeemed=False)
assert ticked() == [False, False, False]
tick(400, key="drop:1", redeemed=True), tick(400, key="reward:a:1"), tick(400, key="reward:" + "x" * 300, redeemed=True)
assert stranger.post("/api/drops/redeemed", json={"key": "reward:a:1", "redeemed": True}, headers=HEAD, base_url="https://localhost").status_code == 401
ok("drops: a code can be ticked off as redeemed and taken back")

# --- History --------------------------------------------------------------
rng, ms = random.Random(1), int(now * 1000)
series, balance = [], 1000
reasons = {"Watch": 10, "Claim": 50, "Spent": -5}
for i in range(5000):
    z = rng.choice(["Watch", "Watch", "Claim", "Spent"])
    balance += reasons[z]
    series.append({"x": ms - (5000 - i) * 60000, "y": balance, "z": z})
series[2000]["y"], series[3000]["y"] = 999999, -5
series[4000] = {"x": series[4000]["x"], "y": series[3999]["y"] + 250, "z": "Raid"}
notes = [{"borderColor": f, "label": {"style": {}, "text": t}, "x": series[n]["x"]} for f, t, n in (
    ("#45c1ff", "+300 - WATCH_STREAK", 10), ("#ffe045", "Decision: 0 - Will it work?", 20), ("#36b535", "Will it work?", 30),
    ("#ff4545", "Again?", 40), ("#123456", "unknown", 50))]
(ANALYTICS / "me").mkdir()
(ANALYTICS / "me/a.json").write_text(json.dumps({"series": series[::-1] + [{"x": 5}, "broken"], "annotations": notes}))
v = get("/api/history/A?days=30")
p = v["points"]
assert len(p) == 600 and [{k: q[k] for k in "xyz"} for q in (p[0], p[-1])] == [series[0], series[-1]] and [q["x"] for q in p] == sorted(q["x"] for q in p)
assert max(q["y"] for q in p) == 999999 and min(q["y"] for q in p) == -5 and set(p[0]) == {"x", "y", "z", "from"} and p[0]["from"] == {}
for before, after in zip(p, p[1:]):
    assert sum(after["from"].values()) == after["y"] - before["y"], "every step is explained completely"
assert {k for q in p for k in q["from"]} <= {"watch", "claim", "bets", "raid", "other"}, {k for q in p for k in q["from"]}
kinds = {k: [m for m in v["marks"] if m["kind"] == k] for k in ("streak", "bet", "win", "lose", "raid", "bonus", "watch", "spent")}
assert sum(map(len, kinds.values())) == len(v["marks"]) and all(set(m) == {"x", "text", "kind", "amount", "count"} for m in v["marks"])
assert [(kinds[k][0]["text"], kinds[k][0]["amount"]) for k in ("streak", "bet", "win", "lose", "raid")] == [
    ("+300", 300), ("Will it work?", None), ("Will it work?", None), ("Again?", None), ("+250", 250)]
assert 1 < len(kinds["bonus"]) <= 40 and 1 < len(kinds["watch"]) <= 40 and sum(m["count"] for m in kinds["bonus"]) > 900
assert all(m["text"] == f"+{m['amount']}" for m in kinds["bonus"] + kinds["watch"]) and all(m["amount"] < 0 for m in kinds["spent"])
short = get("/api/history/a?days=1")
assert len(short["points"]) in range(598, 601) and short["points"][0]["x"] >= ms - 86400000
few = timeline.build({"series": [{"x": 1, "y": 100, "z": "Watch"}, {"x": 2, "y": 150, "z": "Claim"}, {"x": 100000, "y": 50, "z": "Spent"}, {"x": 200000, "y": 230, "z": "Prediction"}, {"x": 900000, "y": 200, "z": "Spent"}],
                      "annotations": [{"x": 100500, "borderColor": "#ffe045", "label": {"text": "Decision: 1 - Q"}}]}, 0)
assert [q["from"] for q in few["points"]] == [{}, {"claim": 50}, {"bets": -100}, {"bets": 180}, {"other": -30}]
assert [(m["kind"], m["text"]) for m in few["marks"]] == [("bonus", "+50"), ("bet", "Q"), ("spent", "-30")]
for n in (0, 1, 2, 599, 600, 601, 1200):
    thin = timeline.thin(series[:n])
    assert len(thin) == min(n, 600) or n > 600 and 300 < len(thin) <= 600
    assert not n or thin[0] == series[0] and thin[-1] == series[n - 1]
assert get("/api/history/nobody") == {"points": [], "marks": []}
get("/api/history/..%2fx", 404)
ok("history: 600 points at most with start, end and extremes, every step says where its points came from, marks of all kinds")

# --- Log ------------------------------------------------------------------
file = panel.EVENTS


def write(numbers, mode="a", end="\n"):
    with open(file, mode, encoding="utf-8") as f:
        f.write("".join(json.dumps({"id": n, "t": n, "level": "INFO", "event": None, "msg": f"Line {n} äöü"}, ensure_ascii=False) + "\n" for n in numbers[:-1]))
        f.write(json.dumps({"id": numbers[-1], "t": 1, "level": "INFO", "event": None, "msg": "last"}) + end)


assert get("/api/events") == []
write([1, 2, 3])
assert [r["id"] for r in get("/api/events")] == [1, 2, 3] and [r["id"] for r in get("/api/events?after=2")] == [3]
with open(file, "a") as f:
    f.write('{"id": 4, "t": 1, "le')
assert [r["id"] for r in get("/api/events?after=2")] == [3]
with open(file, "a") as f:
    f.write('vel": "INFO", "event": null, "msg": "done"}\nnot a line\n{"id": "x"}\n')
write([5])
assert [r["id"] for r in get("/api/events?after=3")] == [4, 5]
log = EventLog(file)
log.after()
before = log.offset
write([6])
log.after()
assert log.offset > before and len(log.rows) == 6 and log.after(5)[0]["id"] == 6
tmp = file.with_suffix(".new")
tmp.write_text(file.read_text().split("\n", 3)[3])  # the miner shortens it at the front
os.replace(tmp, file)
assert [r["id"] for r in log.after()] == [4, 5, 6]
file.unlink()
assert log.after() == [] and log.last_id() == 0
write([1, 2], "w")
assert [r["id"] for r in log.after()] == [1, 2]
write([1], "w")
assert [r["id"] for r in log.after()] == [1]
write(list(range(2, 3000)))
assert len(get("/api/events")) == 1500 and get("/api/events")[-1]["id"] == 2999
t = time.perf_counter()
for _ in range(50):
    log.after(2998)
assert time.perf_counter() - t < 0.5
ok("the log is only read further, survives half lines, shortening and starting over")

# --- Bet book -------------------------------------------------------------
bet = "EventPrediction(event_id=1, streamer=Streamer(username=a, channel_id=1, channel_points=1k), title=Will it work?) - Decision: 0: Yes (BLUE) - Result: WIN, Gained: +1.2k"


def event(number, kind, text):
    with open(file, "a", encoding="utf-8") as f:
        f.write(json.dumps({"id": number, "t": number, "level": "INFO", "event": kind, "msg": text}) + "\n")


book = BetBook(CONFIG / "points" / "test_bets.json")
book.update(log)
event(3000, "BET_WIN", bet)
event(3001, "BET_FAILED", "Failed")
book.update(log), book.update(log)
assert book.summary(mc.DEFAULTS)["counts"] == {"WIN": 1, "FAILED": 1} and book.summary(mc.DEFAULTS)["rows"][0]["pick"] == "Yes"
assert BetBook(CONFIG / "points" / "test_bets.json").summary(mc.DEFAULTS) == book.summary(mc.DEFAULTS)
file.unlink()
event(1, "BET_WIN", bet)
book.update(log)
assert book.summary(mc.DEFAULTS)["counts"]["WIN"] == 2
ok("the bet book counts every bet once, even if the log starts over")

# --- Ledger and bet book do not depend on each other ----------------------
called, sleep = [], panel.time.sleep


class End(BaseException):
    pass


def once(seconds):
    raise End


def broken(*_):
    raise RuntimeError("ledger broken")


real_update, panel.ledger.update = panel.ledger.update, broken
mc.write_json(str(panel.STATE), state)
panel.bets.update = lambda log: called.append(log)
panel.time.sleep = once
try:
    panel.keep_books()
except End:
    pass
panel.time.sleep, panel.ledger.update = sleep, real_update
assert called == [panel.log]
ok("an error in the points ledger does not hold up the bet book")
panel.ledger.update({"started": 1, "streamers": [], "guests": [{"name": "visitor", "gained": 10, "history": {"WATCH": {"amount": 10, "counter": 1}}}]}, "Europe/Berlin")
points = get("/api/points/today")
assert points["guests"] == ["visitor"] and points["rows"]["visitor"] == {"watch": [10, 1]} and get("/api/points/start")["guests"] == []
ok("points of guests are booked and marked")
mc.write_json(str(panel.STATE), {**state, "wanted_guests": ["visitor"]})
assert get("/api/points/today")["guests"] == ["visitor"] and "wanted_guests" not in get("/api/state")
mc.write_json(str(panel.STATE), {**state, "wanted_guests": []})
points = get("/api/points/today")
assert points["guests"] == [] and points["rows"]["visitor"] == {"watch": [10, 1]} and panel.ledger.now["guests"] == ["visitor"]
mc.write_json(str(panel.STATE), state)
ok("a guest leaves the list once its reward is earned, its points stay")

# --- Corrupt files --------------------------------------------------------
folder = CONFIG / "points"


def aside(name):
    return [p.read_text() for p in sorted(CONFIG.rglob(f"{name}.corrupt-*"))]


for content in ('{"session": 1, "se', "", '["wrong shape"]'):
    for p in folder.glob("current.json*"):
        p.unlink()
    (folder / "current.json").write_text(content)
    book = Ledger(folder)
    assert book.rows(None) == ({}, None) and aside("current.json") == [content], content
    book.update({"started": 1, "streamers": [{"name": "a", "gained": 10, "history": {"WATCH": {"amount": 10, "counter": 1}}}]}, "Europe/Berlin")
    assert Ledger(folder).rows(None)[0] == {"a": {"watch": [10, 1]}} and aside("current.json") == [content]
for n in (1, 2):
    (folder / "twice.json").write_text(f"{{{n}")
    assert mc.read_json(folder / "twice.json", "nothing") == "nothing"
assert sorted(aside("twice.json")) == ["{1", "{2"]
(folder / "bets.json").write_text("{broken")
assert BetBook(folder / "bets.json").summary(mc.DEFAULTS)["counts"] == {} and aside("bets.json") == ["{broken"]
panel.SETTINGS.write_bytes(b"\xff\xfe broken")
assert get("/api/settings")["settings"]["username"] == "" and not panel.SETTINGS.exists() and len(list(CONFIG.glob("settings.json.corrupt-*"))) == 1
panel.CONTROL.write_text("{")
assert web.post("/api/miner/stop", headers=HEAD, base_url="https://localhost").status_code == 200
assert mc.read_json(str(panel.CONTROL)) == {"paused": True} and aside("control.json") == ["{"]
ok("corrupt files are moved to *.corrupt-<time> and never overwritten")

synced = []
real_fsync, os.fsync = os.fsync, lambda fd: synced.append(fd)
mc.write_json(str(CONFIG / "x.json"), {"a": "ä"})
mc.write_json(str(CONFIG / "x.json"), {"a": "ö"}, sync=False)
os.fsync = real_fsync
assert len(synced) == 1 and mc.read_json(str(CONFIG / "x.json")) == {"a": "ö"} and (CONFIG / "x.json").stat().st_mode & 0o777 == 0o600
try:
    mc.write_json(str(CONFIG / "x.json"), {"a": object()})
    raise SystemExit("error not reported")
except TypeError:
    pass
assert mc.read_json(str(CONFIG / "x.json")) == {"a": "ö"} and not list(CONFIG.glob(".tmp-*"))
ok("writing is atomic, waits for the disk and leaves nothing behind")

# --- What the miner says, order of the modules ----------------------------
script = """
import run
class Stop(BaseException): pass
def stop(_): raise Stop
run.SETTINGS.write_text('{"username": ')
run.time.sleep = stop
try: run.load_settings()
except Stop: pass
print(run.state.data["status"], run.state.data["error"], run.state.data["problem"][0][1]["key"])
"""
out = subprocess.run([sys.executable, "-c", script], cwd="/app", capture_output=True, text=True)
assert out.stdout.startswith("error settings.json was corrupt and has been moved to config/settings.json.corrupt-") and "settings_corrupt" in out.stdout, (out.stdout, out.stderr)
ok("the miner says where the corrupt settings.json is")
for module in sorted(p.stem for p in Path("/app").glob("*.py") if p.stem != "start"):
    out = subprocess.run([sys.executable, "-c", f"import {module}, run"], cwd="/app", capture_output=True, text=True)
    assert out.returncode == 0, (module, out.stderr[-800:])
ok("every module may be loaded first, hls_playback as well")
print("ALL OK")
