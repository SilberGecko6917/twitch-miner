"""Panel for the Twitch Miner (HTTPS, password protected)."""
import gzip
import hashlib
import os
import re
import secrets
import socket
import ssl
import subprocess
import sys
import threading
import time
from datetime import timedelta
from pathlib import Path

from flask import Flask, Response, abort, jsonify, request, send_from_directory, session
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.serving import ThreadedWSGIServer

import import_config
import miner_config as mc
import notify
import timeline
from bets import BetBook
from eventlog import EventLog
from ledger import Ledger, totals
from messages import LANGUAGES, Message, Problem, say, unpack
from updates import Updates
from watchdog import Watchdog
from weekly import WeeklyReport

APP = Path(__file__).resolve().parent.parent  # /app in the image, the miner is there too


def folder(variable, name):
    """A folder from the environment, otherwise /name (own container) or next to the miner."""
    given, mounted = os.environ.get(variable), Path("/") / name
    return Path(given) if given else mounted if mounted.is_dir() else APP / name


CONFIG = folder("CONFIG_DIR", "config")
ANALYTICS = folder("ANALYTICS_DIR", "analytics")
PORT = int(os.environ.get("PORT", "8443"))
SETTINGS, CONTROL, AUTH = CONFIG / "settings.json", CONFIG / "control.json", CONFIG / "web_auth.json"
INITIAL_PASSWORD = CONFIG / "initial_password.txt"
TEMPLATE = Path(__file__).with_name("template.json")
STATE, EVENTS = CONFIG / "runtime/state.json", CONFIG / "runtime/events.jsonl"
SESSIONS, DROPS = CONFIG / "runtime/sessions.json", CONFIG / "runtime/drops.json"
REDEEMED = CONFIG / "redeemed.json"  # keys of the rewards whose code has been redeemed
AVATARS, DROP_IMAGES = CONFIG / "images/avatars", CONFIG / "images/drops"
REDEEMED_MOST = 500
UPTIME_GAP = 15 * 60  # how long the miner may be away without the uptime starting over

write_lock = threading.Lock()
mc.upgrade_layout(CONFIG)


def private_write(path, text):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)


def load_auth():
    auth = mc.read_json(AUTH)
    if auth is None:
        password = secrets.token_urlsafe(12)
        auth = {"hash": generate_password_hash(password), "version": 1,
                "secret": secrets.token_hex(32)}
        private_write(INITIAL_PASSWORD, password + "\n")
        mc.write_json(str(AUTH), auth)
    return auth


def first_settings():
    """New installation: start with the template that comes along, if there is one."""
    if SETTINGS.exists() or not TEMPLATE.exists():
        return
    try:
        settings, _ = import_config.read(TEMPLATE.read_text("utf-8"), mc.validate({})[0])
    except (OSError, ValueError) as error:
        print(f"template.json is not used: {error}", flush=True)
        return
    mc.write_json(str(SETTINGS), settings)


app = Flask(__name__, static_folder=None)
auth = load_auth()
first_settings()
app.config.update(
    SECRET_KEY=auth["secret"], MAX_CONTENT_LENGTH=1024 * 1024,
    SESSION_COOKIE_NAME="miner_session", SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=True, SESSION_COOKIE_SAMESITE="Strict",
    PERMANENT_SESSION_LIFETIME=timedelta(days=14),
)

# --- Language ---------------------------------------------------------------
def language():
    """The panel says which language it shows. Everyone else gets the setting or what their browser asks for."""
    asked = request.headers.get("X-Miner-Lang")
    if asked in LANGUAGES:
        return asked
    chosen = current_settings()["appearance"]["language"]
    if chosen in LANGUAGES:
        return chosen
    return "de" if (request.accept_languages.best or "").lower().startswith("de") else "en"


def refuse(status, text, fields=None):
    """Error answer in the language of the panel. text: Message or its key, fields: path -> Message."""
    lang = language()
    answer = {"error": say(text if isinstance(text, Message) else Message(text), lang)}
    if fields:
        answer["fields"] = {path: say(text, lang) for path, text in fields.items()}
    return jsonify(answer), status


# --- Access -----------------------------------------------------------------
PUBLIC = {"index", "static_file", "logo", "me", "login"}
MAX_FAILS, LOCK_SECONDS = 5, 300
fails, fails_lock = {}, threading.Lock()
checking = threading.BoundedSemaphore(2)  # every check is slow on purpose and takes 32 MB


def logged_in():
    return auth.get("open") is True or session.get("v") == auth["version"]


@app.before_request
def guard():
    # Header of our own: other sites cannot send it without CORS permission
    if request.method not in ("GET", "HEAD") and request.headers.get("X-Miner-UI") != "1":
        abort(403)
    if request.endpoint not in PUBLIC and not logged_in():
        return refuse(401, "sign_in")


@app.after_request
def headers(response):
    response.headers.update({
        "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; "
                                   "frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
    })
    if request.endpoint not in ("avatar", "drop_image"):  # images set it themselves
        response.headers["Cache-Control"] = "no-store" if request.path.startswith("/api/") else "no-cache"
    # The state of hundreds of channels is loaded every few seconds
    if response.mimetype == "application/json" and "gzip" in request.headers.get("Accept-Encoding", ""):
        data = response.get_data()
        if len(data) > 1000:
            response.set_data(gzip.compress(data, 5))
            response.headers["Content-Encoding"] = "gzip"
            response.headers["Vary"] = "Accept-Encoding"
    return response


def attempt(who):
    """Counts an attempt before it is checked. Returns 0 or the seconds until the next one is allowed.

    Counting afterwards would let many attempts at the same time slip past the limit.
    """
    now = time.time()
    with fails_lock:
        for key in [k for k, (_, t) in fails.items() if now - t > LOCK_SECONDS]:
            del fails[key]
        count, last = fails.get(who, (0, 0))
        if count >= MAX_FAILS:
            return int(LOCK_SECONDS - (now - last)) + 1
        fails[who] = (count + 1, now)
    return 0


def check_password(password):
    """Checks the password and counts failures; returns an error answer or None."""
    # Behind a proxy everybody has the same address. Whoever is signed in is therefore counted
    # separately, so that strangers cannot lock them out with their failures
    who = "signed in" if session.get("v") == auth["version"] else request.remote_addr
    wait = attempt(who)
    if wait:
        return refuse(429, Message("wait", seconds=wait))
    if not checking.acquire(blocking=False):
        with fails_lock:  # not checked, so not counted either
            count, last = fails.get(who, (1, 0))
            fails[who] = (count - 1, last)
        return refuse(429, "busy")
    try:
        right = isinstance(password, str) and check_password_hash(auth["hash"], password[:200])
    finally:
        checking.release()
    if not right:
        return refuse(403, "wrong_password")
    with fails_lock:
        fails.pop(who, None)
    return None


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400)
    return data


@app.get("/")
def index():
    return send_from_directory("static", "index.html")


@app.get("/static/<path:name>")
def static_file(name):
    return send_from_directory("static", name)


@app.get("/api/me")
def me():
    look = current_settings()["appearance"]
    return jsonify(logged_in=logged_in(), protected=not auth.get("open"),
                   name=look["name"], color=look["color"], variant=look["variant"], language=look["language"])


@app.get("/logo")
def logo():
    data = mc.logo_bytes(current_settings()["appearance"]["logo"])
    if data is None:
        return send_from_directory("static", "icon.svg")
    return Response(data, mimetype="image/png")


@app.post("/api/login")
def login():
    problem = check_password(body().get("password"))
    if problem:
        return problem
    session.clear()
    session["v"], session.permanent = auth["version"], True
    return jsonify(ok=True)


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify(ok=True)


@app.post("/api/password")
def change_password():
    data = body()
    new = data.get("new")
    if not isinstance(new, str) or not 10 <= len(new) <= 200:
        return refuse(400, "short_password")
    problem = check_password(data.get("current"))
    if problem:
        return problem
    with write_lock:
        auth.update(hash=generate_password_hash(new), version=auth["version"] + 1)
        mc.write_json(str(AUTH), auth)
        INITIAL_PASSWORD.unlink(missing_ok=True)
    session["v"] = auth["version"]
    return jsonify(ok=True)


@app.post("/api/protection")
def protection():
    """Switches the password protection. Both directions ask for the password:

    off, so that no stranger can do it; on, so that nobody locks themselves out.
    """
    data = body()
    if not isinstance(data.get("on"), bool):
        abort(400)
    problem = check_password(data.get("current"))
    if problem:
        return problem
    with write_lock:
        auth["open"] = not data["on"]
        mc.write_json(str(AUTH), auth)
    session["v"], session.permanent = auth["version"], True
    return jsonify(ok=True)


# --- Miner ----------------------------------------------------------------
def current_settings():
    return mc.validate(mc.read_json(SETTINGS, {}) or {})[0]


def miner_version():
    """Miner and panel run from the same image, so the version is here as well."""
    for base in (APP, APP / "upstream"):  # in the image, in the repository
        try:
            text = (base / "TwitchChannelPointsMiner/__init__.py").read_text(encoding="utf-8")
            return re.search(r'__version__\s*=\s*"([^"]+)"', text)[1]
        except (OSError, TypeError):
            pass
    return None


@app.get("/api/meta")
def meta():
    return jsonify(events=mc.EVENTS, colors=mc.COLORS, priorities=mc.PRIORITIES,
                   strategies=mc.STRATEGIES, delay_modes=mc.DELAY_MODES,
                   conditions=mc.CONDITIONS, filter_keys=mc.FILTER_KEYS, chat=mc.CHAT,
                   levels=mc.LEVELS, switches=mc.SWITCHES, variants=mc.VARIANTS, languages=mc.UI_LANGUAGES,
                   secret=mc.SECRET_SET,
                   secrets=[f"notifications.{a}.{b}" for a, b in mc.SECRETS],
                   version=miner_version())


def health(state, lang, now):
    """What the miner found out about itself (health.py). If it is gone, that is the only thing that counts."""
    if state.get("status") == "offline" and state.get("heartbeat"):
        beat = state["heartbeat"]
        return {"checked": None, "checks": [{"key": "miner", "state": "error", "since": beat,
                                             "text": Message("health_offline", minutes=max(1, round((now - beat) / 60))).say(lang)}]}
    report = state.get("health")
    if not report or state.get("status") not in ("starting", "loading", "login", "running"):
        return None
    return {**report, "checks": [{**c, "text": say(unpack(c["text"]), lang)} for c in report["checks"]]}


@app.get("/api/state")
def get_state():
    state, now, lang = mc.read_json(STATE, {}) or {}, time.time(), language()
    if now - state.get("heartbeat", 0) > 30:
        state["status"] = "offline"
    running = state.get("status") == "running"
    # Without a break of more than 15 minutes: the miner carries the time over restarts
    active = state.pop("last_active", None) or state.get("heartbeat", 0)
    state["uptime_since"] = state.get("uptime_since") or state.get("started")
    if now - active > UPTIME_GAP:
        state["uptime_since"] = None
    state["now"] = now
    state["login_problem"] = state.get("login_problem") is True
    problem = [(path, say(unpack(text), lang)) for path, text in state.pop("problem", None) or []]
    if problem:
        state["error"] = "; ".join(f"{path}: {text}" if path else text for path, text in problem)
    state["pending"] = [say(unpack(p), lang) for p in state.get("pending", [])]
    state.pop("guests", None)  # only for the ledger
    state.pop("wanted_guests", None)  # only for /api/points
    state["health"] = health(state, lang, now)

    slots = state["slots"] = state.get("slots", []) if running else []
    watched, faces = {s["name"] for s in slots}, avatars()
    for s in state.get("streamers", []):
        s["watching"], s["avatar"] = s["name"] in watched, faces.get(s["name"])
        s.setdefault("streak", None)
    for s in slots:
        s["avatar"] = faces.get(s["name"])
        s.setdefault("guest", False)
    state["watching"] = ([s["name"] for s in slots] or ledger.watching()) if running else []
    state["saved_rev"] = mc.revision(current_settings())
    state["update"] = updates.status(now)
    return jsonify(state)


@app.get("/api/settings")
def get_settings():
    settings = current_settings()
    return jsonify(settings=mc.mask(settings), rev=mc.revision(settings))


@app.put("/api/settings")
def put_settings():
    data = body()
    with write_lock:
        current = current_settings()
        if data.get("rev") != mc.revision(current):
            return refuse(409, "changed_elsewhere")
        settings, errors = mc.validate(mc.unmask(data.get("settings"), current))
        errors.update({k: v for k, v in mc.withheld(data.get("settings"), current).items() if k in errors})
        if errors:
            return refuse(422, "invalid_input", errors)
        mc.write_json(str(SETTINGS), settings)
    return jsonify(settings=mc.mask(settings), rev=mc.revision(settings))


@app.post("/api/settings/import")
def import_settings():
    """Reads a backup or run.py without saving it."""
    text = body().get("text")
    if not isinstance(text, str):
        abort(400)
    current = current_settings()
    try:
        settings, notes = import_config.read(text, current)
    except Problem as error:
        return refuse(422, error.message)
    shown = mc.mask(settings)
    for section, key in mc.SECRETS:  # new credentials from the file have to be saved as well
        if settings["notifications"][section][key] != current["notifications"][section][key]:
            shown["notifications"][section][key] = settings["notifications"][section][key]
    lang = language()
    return jsonify(settings=shown, notes=[say(n, lang) for n in notes])


@app.post("/api/notify/<name>/test")
def notify_test(name):
    if name not in notify.SENDERS:
        abort(404)
    current = current_settings()
    raw = {"notifications": {name: {**body(), "enabled": True}}}
    values = mc.unmask(raw, current)["notifications"][name]
    settings, errors = mc.validate(
        {**current, "notifications": {**current["notifications"], name: values}})
    errors.update({k: v for k, v in mc.withheld(raw, current).items() if k in errors})
    fields = {k: v for k, v in errors.items() if k.startswith(f"notifications.{name}.")}
    if fields:
        return refuse(422, "missing_input", fields)
    problem = notify.send_test(name, settings["notifications"][name], language(), settings["appearance"]["name"])
    return refuse(502, problem) if problem else jsonify(ok=True)


@app.post("/api/miner/<action>")
def miner(action):
    if action not in ("start", "stop", "restart", "relogin"):
        abort(404)
    with write_lock:
        control = mc.read_json(CONTROL, {}) or {}
        control["paused"] = action == "stop"
        if action in ("restart", "relogin"):
            control["restart"] = secrets.token_hex(8)
        if action == "relogin":
            control["relogin"] = True
        mc.write_json(str(CONTROL), control)
    return jsonify(ok=True)


@app.post("/api/update/search")
def search_update():
    now = time.time()
    return jsonify(result=updates.search(now), update=updates.status(now))


@app.post("/api/update")
def start_update():
    with write_lock:
        return jsonify(ok=True) if updates.start() else refuse(409, "no_update")


@app.get("/api/events")
def events():
    return jsonify(log.after(request.args.get("after", 0, type=int), 1500))


@app.get("/api/history/<name>")
def history(name):
    user = current_settings()["username"]
    if not mc.NAME.fullmatch(name) or not mc.NAME.fullmatch(user):
        abort(404)
    days = min(max(request.args.get("days", 7, type=int), 1), 3650)
    data = mc.read_json(ANALYTICS / user / f"{name.lower()}.json", {})
    return jsonify(timeline.build(data, (time.time() - days * 86400) * 1000))


NO_HUNT = {"state": "searching", "channel": None, "minutes": None, "until": None}


@app.get("/api/drops")
def drops():
    data, now = mc.read_json(DROPS, {}) or {}, time.time()
    settings, status = current_settings(), mc.read_json(STATE, {}) or {}
    wish = settings["hunt"]
    # The hunter only gets a slot through the rule DROPS, and only if drops are collected at all
    enabled = wish["enabled"] and settings["defaults"]["claim_drops"] and "DROPS" in settings["priority"]
    running = status.get("status") == "running" and now - status.get("heartbeat", 0) <= 30

    def current(key):  # some of it has expired if the miner has been off for a while
        return [r for r in data.get(key, []) if not r.get("ends_at") or r["ends_at"] > now]

    def hunt(entry):
        """What the hunter does. A changed setting shows at once, not only after the miner has seen it."""
        state = {**NO_HUNT, **(entry.get("hunt") or {})}
        if entry.get("id") in wish["skip"]:
            return {**NO_HUNT, "state": "skipped"}
        if not enabled:
            return {**NO_HUNT, "state": "off"}
        if state["state"] in ("skipped", "off"):
            return {**NO_HUNT}
        return state if running or state["state"] != "watching" else {**state, "state": "waiting"}

    available = [{"id": None, "kind": "reward", "categories": [], **r, "hunt": hunt(r)} for r in current("available")]
    earned = [{**r, "kind": "reward" if r.get("kind") == "belohnung" else r.get("kind")} for r in data.get("earned", [])]
    redeemed = set(mc.read_json(REDEEMED, []) or [])
    earned = [{"key": None, "watched": [], **r, "redeemed": r.get("key") in redeemed} for r in earned]
    known = {g["name"].casefold(): g for g in data.get("games", [])}
    games = [known.get(g.casefold()) or {"name": g, "state": "unknown"} for g in wish["games"]]
    return jsonify(updated=data.get("updated"), twitch=data.get("twitch"), active=current("active"), available=available, earned=earned[:60],
                   suggestions=data.get("suggestions") if wish["suggest"] else None,
                   games=[{**g, "name": name} for g, name in zip(games, wish["games"])])


@app.post("/api/drops/redeemed")
def redeemed():
    """Twitch does not tell whether a code has been redeemed, so it can be ticked off by hand."""
    entry = body()
    key, done = entry.get("key"), entry.get("redeemed")
    if not isinstance(key, str) or not key.startswith("reward:") or len(key) > 200 or not isinstance(done, bool):
        abort(400)
    with write_lock:
        keys = [k for k in mc.read_json(REDEEMED, []) or [] if k != key] + [key] * done
        mc.write_json(str(REDEEMED), keys[-REDEEMED_MOST:])
    return jsonify(ok=True)


# --- Images -----------------------------------------------------------------
# Only the miner downloads them (images.py), here they are served.
IMAGE_HASH = re.compile(r"[0-9a-f]{32}")
FOREVER = "public, max-age=31536000, immutable"
_faces = {"folder": None, "files": {}}


def fingerprint(data):
    return hashlib.sha256(data).hexdigest()[:10]


def avatars():
    """Channel -> short hash of its picture. The folder is only read again after a change."""
    try:
        changed = AVATARS.stat().st_mtime_ns
        if changed != _faces["folder"]:
            files = {}
            for entry in os.scandir(AVATARS):
                if mc.NAME.fullmatch(entry.name):
                    stamp, old = entry.stat().st_mtime_ns, _faces["files"].get(entry.name)
                    files[entry.name] = old if old and old[0] == stamp else (
                        stamp, fingerprint((AVATARS / entry.name).read_bytes()))
            _faces.update(files=files, folder=changed)
    except OSError:
        return {}
    return {name: mark for name, (_, mark) in _faces["files"].items()}


def image(path, forever):
    """forever(data) says whether the address changes together with the picture."""
    try:
        data = path.read_bytes()
    except OSError:
        abort(404)
    kind = mc.image_type(data)
    if kind is None:
        abort(404)
    response = Response(data, mimetype=kind)
    response.headers["Cache-Control"] = FOREVER if forever(data) else "no-cache"
    response.add_etag()
    return response.make_conditional(request)


@app.get("/avatar/<name>")
def avatar(name):
    if not mc.NAME.fullmatch(name):
        abort(404)
    return image(AVATARS / name.lower(), lambda data: request.args.get("v") == fingerprint(data))


@app.get("/dropimg/<name>")
def drop_image(name):
    if not IMAGE_HASH.fullmatch(name):
        abort(404)
    return image(DROP_IMAGES / name, lambda data: True)  # the name is the hash of Twitch's address


# --- Points and bets --------------------------------------------------------
log = EventLog(EVENTS)
ledger = Ledger(CONFIG / "points")
bets = BetBook(CONFIG / "points" / "bets.json", CONFIG / "runtime" / "predictions.jsonl")
updates = Updates(APP, CONFIG / "runtime")
PERIODS = {"today": 1, "7": 7, "30": 30, "all": None}


def book_points():
    settings = current_settings()
    zone = settings["logger"]["time_zone"]
    # The order matters: the miner writes the final reading before the new run shows up
    state = mc.read_json(STATE, {}) or {}
    sessions = mc.read_json(SESSIONS, []) or []
    ledger.finish(sessions, zone, state.get("started"))
    ledger.update(state, zone)
    if not ledger.now["refunds"]:
        ledger.move_refunds([state, *sessions], [
            (file.stem, *found) for file in sorted((ANALYTICS / settings["username"]).glob("*.json"))
            for found in timeline.refunds(mc.read_json(file, {}), zone)])


def keep_books():
    """Keeps the points ledger and the bet book and looks after the miner. If one gets stuck, the others go on."""
    problems, watchdog, weekly = {}, Watchdog(time.time()), WeeklyReport(CONFIG / "points" / "weekly.json")

    def look_after():
        watchdog.check(mc.read_json(STATE, {}) or {}, current_settings(), time.time())

    def report():
        weekly.check(ledger, lambda: (mc.read_json(DROPS, {}) or {}).get("earned", []), current_settings(), time.time())

    while True:
        for name, task in (("Points ledger", book_points), ("Bet book", lambda: bets.update(log)),
                           ("Watchdog", look_after), ("Weekly report", report),
                           ("Update check", lambda: updates.check(time.time()))):
            try:
                task()
                problem = None
            except Exception as error:
                problem = f"{type(error).__name__}: {error}"
            if problem and problem != problems.get(name):  # report the same error only once
                print(f"{name}: {problem}", file=sys.stderr, flush=True)
            problems[name] = problem
        time.sleep(5)


@app.get("/api/points/<period>")
def points(period):
    if period == "start":
        state = mc.read_json(STATE, {}) or {}
        rows = {s["name"]: t for s in state.get("streamers", []) if (t := totals(s))}
        return jsonify(rows=rows, since=None, guests=[])
    if period not in PERIODS:
        abort(404)
    rows, since = ledger.rows(PERIODS[period])
    # A guest whose reward is earned is no longer listed. Its points stay in the ledger and in the sums per day
    wanted = (mc.read_json(STATE, {}) or {}).get("wanted_guests")
    return jsonify(rows=rows, since=since, guests=[n for n in ledger.now["guests"] if n in rows and (wanted is None or n in wanted)])


@app.get("/api/daily")
def daily():
    return jsonify(ledger.daily(min(max(request.args.get("days", 14, type=int), 1), 365)))


@app.get("/api/bets")
def bet_book():
    rows, _ = ledger.rows(None)
    net = sum(r["bets"][0] for r in rows.values() if "bets" in r)
    return jsonify(**bets.summary(current_settings()), net=net)


# --- HTTPS server -----------------------------------------------------------
def certificate():
    folder = CONFIG / "tls"
    folder.mkdir(mode=0o700, exist_ok=True)
    cert, key = folder / "cert.pem", folder / "key.pem"
    valid = cert.exists() and key.exists() and subprocess.run(
        ["openssl", "x509", "-checkend", str(30 * 86400), "-noout", "-in", str(cert)],
        capture_output=True).returncode == 0
    if not valid:
        subprocess.run(
            ["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1",
             "-nodes", "-days", "800", "-subj", "/CN=Twitch Miner",
             "-addext", "subjectAltName=DNS:twitch-miner,DNS:localhost,IP:127.0.0.1",
             "-keyout", str(key), "-out", str(cert)], check=True, capture_output=True)
        key.chmod(0o600)
    return cert, key


class Server(ThreadedWSGIServer):
    """TLS handshake in the thread of the connection instead of the main thread.

    Otherwise a single scanner that keeps its connection open could block everyone.
    """

    daemon_threads = True
    tls = None

    def finish_request(self, conn, address):
        conn.settimeout(20)
        try:
            first = conn.recv(1, socket.MSG_PEEK)
            if first != b"\x16":  # no TLS: the browser asked for http://
                if first:
                    self.redirect(conn)
                return
            with self.tls.wrap_socket(conn, server_side=True) as secure:
                super().finish_request(secure, address)
        except OSError:  # ssl.SSLError and timeouts as well
            pass

    @staticmethod
    def redirect(conn):
        text = conn.recv(8192).decode("latin-1")
        host = next((line[5:].strip() for line in text.split("\r\n")
                     if line.lower().startswith("host:")), "")
        if text.startswith(("GET ", "HEAD ")) and host and all(c.isalnum() or c in ".-:[]" for c in host):
            conn.sendall(f"HTTP/1.1 308 Permanent Redirect\r\nLocation: https://{host}/\r\n"
                         "Content-Length: 0\r\nConnection: close\r\n\r\n".encode())


def serve(host="0.0.0.0", port=PORT):
    server = Server(host, port, app)
    server.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.tls.load_cert_chain(*certificate())
    server.ssl_context = server.tls  # tells Flask that this is https
    print(f"Panel running at https://{host}:{port}", flush=True)
    threading.Thread(target=keep_books, name="Books", daemon=True).start()
    server.serve_forever()


if __name__ == "__main__":
    serve()
