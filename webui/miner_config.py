"""The settings model shared by the miner (run.py) and the panel (app.py), plus file helpers.

Standard library only, so both containers can load it without further dependencies.
"""
import base64
import binascii
import copy
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path
from zoneinfo import ZoneInfo

from messages import LANGUAGES, Message

EVENTS = [
    "STREAMER_ONLINE", "STREAMER_OFFLINE", "GAIN_FOR_RAID", "GAIN_FOR_CLAIM",
    "GAIN_FOR_WATCH", "GAIN_FOR_WATCH_STREAK", "BET_WIN", "BET_LOSE", "BET_REFUND",
    "BET_FILTERS", "BET_GENERAL", "BET_FAILED", "BET_START", "BONUS_CLAIM",
    "MOMENT_CLAIM", "JOIN_RAID", "DROP_CLAIM", "DROP_STATUS", "CHAT_MENTION",
    "HEALTH_PROBLEM", "HEALTH_OK",
]
COLORS = ["RESET", "BLACK", "RED", "GREEN", "YELLOW", "BLUE", "MAGENTA", "CYAN", "WHITE"]
PRIORITIES = ["STREAK", "DROPS", "ORDER", "SUBSCRIBED", "POINTS_ASCENDING", "POINTS_DESCENDING"]
STRATEGIES = ["SMART", "SMART_MONEY", "MOST_VOTED", "HIGH_ODDS", "PERCENTAGE"] + [
    f"NUMBER_{n}" for n in range(1, 9)
]
DELAY_MODES = ["FROM_END", "FROM_START", "PERCENTAGE"]
CONDITIONS = ["LTE", "LT", "GTE", "GT"]
FILTER_KEYS = [
    "total_users", "total_points", "percentage_users", "odds_percentage", "odds",
    "top_points", "decision_users", "decision_points",
]
CHAT = ["ONLINE", "ALWAYS", "OFFLINE", "NEVER"]
LEVELS = ["DEBUG", "INFO", "WARNING", "ERROR"]
SWITCHES = [
    "make_predictions", "follow_raid", "claim_drops", "claim_moments",
    "watch_streak", "community_goals",
]

# Placeholder: "there is a value, but it is not sent to the browser".
SECRET_SET = "__set__"
PLACEHOLDERS = {SECRET_SET, "__gesetzt__"}  # the second one is in backups made before 2027
SECRETS = [
    ("telegram", "token"), ("discord", "webhook_api"), ("webhook", "endpoint"),
    ("matrix", "password"), ("pushover", "userkey"), ("pushover", "token"),
    ("gotify", "endpoint"),
]

# Where a secret is sent, if that is a setting of its own. Changing the target means entering the secret
# again, otherwise it could be sent to a stranger's server. For Discord, webhook and Gotify the target is
# part of the secret, Telegram and Pushover have a fixed address.
TARGETS = {("matrix", "password"): "homeserver"}

HEALTH = ["HEALTH_PROBLEM", "HEALTH_OK"]
_EV = ["BET_WIN", "BET_LOSE", "BET_FAILED", "DROP_CLAIM", "CHAT_MENTION", *HEALTH]

LOGO_LIMIT = 200_000  # characters; the browser shrinks images first
PNG = "data:image/png;base64,"
# Seed color and variant from which the panel computes its scheme (Material You)
VARIANTS = ["expressive", "vibrant", "tonal"]
HEX = re.compile(r"#[0-9a-fA-F]{6}")
UI_LANGUAGES = ["auto", *LANGUAGES]  # auto: the language of the browser
HUNT_LANGUAGES = 10
LANGUAGE = re.compile(r"[a-z]{2,3}(_[a-z]{2})?")  # as Twitch writes them, in lower case: de, zh_hk
HUNT_GAMES, HUNT_SKIP = 30, 300  # how many entries the drop hunter's lists may have

DEFAULTS = {
    "appearance": {"name": "Twitch Miner", "logo": "", "color": "#9146ff", "variant": "expressive",
                   "language": "auto"},
    "username": "",
    "claim_drops_startup": False,
    "disable_ssl_cert_verification": False,
    "disable_at_in_nickname": False,
    "priority": ["STREAK", "DROPS", "ORDER"],
    "analytics": {"enabled": True, "refresh": 5, "days_ago": 7},
    "logger": {
        "save": True, "console_level": "INFO", "file_level": "INFO",
        "console_username": False, "auto_clear": True, "time_zone": "Europe/Berlin",
        "emoji": True, "less": False, "colored": True,
        "colors": {**{e: "RESET" for e in EVENTS}, "BET_WIN": "GREEN", "BET_LOSE": "RED",
                   "HEALTH_PROBLEM": "RED", "HEALTH_OK": "GREEN"},
    },
    "notifications": {
        "telegram": {"enabled": False, "chat_id": "", "token": "",
                     "disable_notification": True, "events": _EV},
        "discord": {"enabled": False, "webhook_api": "", "weekly": True, "events": _EV},
        "webhook": {"enabled": False, "endpoint": "", "method": "GET", "events": _EV},
        "matrix": {"enabled": False, "username": "", "password": "",
                   "homeserver": "matrix.org", "room_id": "", "events": _EV},
        "pushover": {"enabled": False, "userkey": "", "token": "", "priority": 0,
                     "sound": "pushover", "events": _EV},
        "gotify": {"enabled": False, "endpoint": "", "priority": 8, "events": _EV},
    },
    # Drop hunter: watches a channel you do not follow if a reward is only to be had there
    # languages: which ones come first, suggest: look for games with drops and offer them in the panel
    "hunt": {"enabled": True, "games": [], "skip": [], "languages": ["de", "en"], "suggest": False},
    # New installations only bet once you switch it on, and then with small stakes
    "defaults": {
        "make_predictions": False, "follow_raid": True, "claim_drops": True,
        "claim_moments": True, "watch_streak": True, "community_goals": False,
        "chat": "ONLINE",
        "bet": {
            "strategy": "SMART", "percentage": 2, "percentage_gap": 20,
            "max_points": 5000, "minimum_points": 20000, "stealth_mode": True,
            "delay_mode": "FROM_END", "delay": 6,
            "filter": {"enabled": True, "by": "total_users", "where": "LTE", "value": 800},
        },
    },
    "streamers": [],
    "blacklist": [],
    "followers": True,
    "followers_order": "ASC",
}

NAME = re.compile(r"[A-Za-z0-9_]{1,25}")
PLAIN = re.compile(r"[^\s/?#@]+")


class _Check:
    """Collects cleaned values and errors (path -> Message)."""

    def __init__(self):
        self.errors = {}

    def fail(self, path, key, **params):
        self.errors.setdefault(path, Message(key, **params))

    def boolean(self, path, value):
        if not isinstance(value, bool):
            self.fail(path, "switch")
        return value

    def choice(self, path, value, options):
        if value not in options:
            self.fail(path, "choice")
        return value

    def number(self, path, value, low, high, whole=True):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            self.fail(path, "number")
            return value
        if not low <= value <= high:  # catches NaN as well
            self.fail(path, "range", low=low, high=high)
            return value
        if whole and value != int(value):
            self.fail(path, "whole")
            return value
        return int(value) if whole else value

    def text(self, path, value, required=False, limit=500):
        if not isinstance(value, str):
            self.fail(path, "text")
            return ""
        value = value.strip()
        if required and not value:
            self.fail(path, "empty")
        elif len(value) > limit or any(ord(c) < 32 for c in value):
            self.fail(path, "characters")
        return value

    def subset(self, path, value, options):
        if not isinstance(value, list) or any(v not in options for v in value):
            self.fail(path, "unknown_entry")
            return []
        return list(dict.fromkeys(value))

    def words(self, path, value, limit):
        """A list of short texts. Case does not matter for duplicates."""
        out = {}
        for i, v in enumerate(value if isinstance(value, list) else [None]):
            v = self.text(f"{path}.{i}", v, required=True, limit=100)
            if v:
                out.setdefault(v.casefold(), v)
        if len(out) > limit:
            self.fail(path, "too_many", limit=limit)
        return list(out.values())

    def name(self, path, value):
        value = value.strip() if isinstance(value, str) else ""
        if not NAME.fullmatch(value):
            self.fail(path, "name")
        return value


def merge(base, given):
    """Adds missing keys from base and drops unknown ones."""
    if not isinstance(base, dict):
        return copy.deepcopy(given)
    given = given if isinstance(given, dict) else {}
    return {k: merge(v, given[k]) if k in given else copy.deepcopy(v) for k, v in base.items()}


def _streamer_settings(c, path, raw, parent=None):
    """Checks the settings of a streamer. With a parent they are deviations: None = default."""
    partial = parent is not None
    raw = raw if isinstance(raw, dict) else {}
    out = {}

    def take(src, key, check, dst, base):
        value = src.get(key)
        if value is None and partial:
            return
        dst[key] = check(f"{base}.{key}", value)

    for key in SWITCHES:
        take(raw, key, c.boolean, out, path)
    take(raw, "chat", lambda p, v: c.choice(p, v, CHAT), out, path)

    src = raw.get("bet") if isinstance(raw.get("bet"), dict) else {}
    bet, bp = {}, f"{path}.bet"
    take(src, "strategy", lambda p, v: c.choice(p, v, STRATEGIES), bet, bp)
    take(src, "percentage", lambda p, v: c.number(p, v, 1, 100), bet, bp)
    take(src, "percentage_gap", lambda p, v: c.number(p, v, 0, 100), bet, bp)
    take(src, "max_points", lambda p, v: c.number(p, v, 10, 250000), bet, bp)
    take(src, "minimum_points", lambda p, v: c.number(p, v, 0, 10**9), bet, bp)
    take(src, "stealth_mode", c.boolean, bet, bp)
    take(src, "delay_mode", lambda p, v: c.choice(p, v, DELAY_MODES), bet, bp)
    take(src, "delay", lambda p, v: c.number(p, v, 0, 1800, whole=False), bet, bp)

    inherited = parent["bet"] if partial else {}
    mode = bet.get("delay_mode", inherited.get("delay_mode"))
    delay = bet.get("delay", inherited.get("delay"))
    own = not partial or "delay" in bet or "delay_mode" in bet
    if own and mode == "PERCENTAGE" and isinstance(delay, (int, float)) and delay > 1:
        c.fail(f"{bp}.delay", "share")

    flt = src.get("filter")
    if isinstance(flt, dict):
        fp = f"{bp}.filter"
        bet["filter"] = {
            "enabled": c.boolean(f"{fp}.enabled", flt.get("enabled")),
            "by": c.choice(f"{fp}.by", flt.get("by"), FILTER_KEYS),
            "where": c.choice(f"{fp}.where", flt.get("where"), CONDITIONS),
            "value": c.number(f"{fp}.value", flt.get("value"), 0, 10**12, whole=False),
        }
    elif not partial:
        c.fail(f"{bp}.filter", "filter_missing")
    if bet or not partial:
        out["bet"] = bet
    return out


def logo_bytes(value):
    """Image data of the logo or None. PNG only, so that foreign code is never served."""
    if not isinstance(value, str) or not value.startswith(PNG) or len(value) > LOGO_LIMIT:
        return None
    try:
        data = base64.b64decode(value[len(PNG):], validate=True)
    except (binascii.Error, ValueError):
        return None
    return data if data.startswith(b"\x89PNG\r\n\x1a\n") else None


def image_type(data):
    """MIME type by the first bytes: PNG, JPEG or WebP, otherwise None."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    return "image/webp" if data[:4] == b"RIFF" and data[8:12] == b"WEBP" else None


def _add_health(raw):
    """Settings saved before there was a health check: whoever gets alerts gets its alerts, too.

    The panel always saves a color for every event, so a missing one shows that the file is older.
    Afterwards both events can be switched off like any other.
    """
    log, services = (raw.get(k) if isinstance(raw, dict) else None for k in ("logger", "notifications"))
    colors = log.get("colors") if isinstance(log, dict) else None
    if not isinstance(colors, dict) or not isinstance(services, dict) or HEALTH[0] in colors:
        return raw
    return {**raw, "notifications": {
        name: {**n, "events": n["events"] + [e for e in HEALTH if e not in n["events"]]}
        if isinstance(n, dict) and isinstance(n.get("events"), list) and n["events"] else n
        for name, n in services.items()}}


def validate(raw):
    """Returns (cleaned settings, errors as path -> Message)."""
    c = _Check()
    d = merge(DEFAULTS, _add_health(raw))
    look = d["appearance"]
    look["name"] = c.text("appearance.name", look["name"], required=True, limit=40)
    if look["logo"] != "" and logo_bytes(look["logo"]) is None:
        c.fail("appearance.logo", "logo")
        look["logo"] = ""
    if not isinstance(look["color"], str) or not HEX.fullmatch(look["color"]):
        c.fail("appearance.color", "color")
        look["color"] = DEFAULTS["appearance"]["color"]
    look["color"] = look["color"].lower()
    if c.choice("appearance.variant", look["variant"], VARIANTS) not in VARIANTS:
        look["variant"] = DEFAULTS["appearance"]["variant"]
    if c.choice("appearance.language", look["language"], UI_LANGUAGES) not in UI_LANGUAGES:
        look["language"] = "auto"
    d["username"] = c.name("username", d["username"])
    for key in ("claim_drops_startup", "disable_ssl_cert_verification",
                "disable_at_in_nickname", "followers"):
        c.boolean(key, d[key])
    d["priority"] = c.subset("priority", d["priority"], PRIORITIES)
    if not d["priority"]:
        c.fail("priority", "one_rule")
    c.choice("followers_order", d["followers_order"], ["ASC", "DESC"])

    hunt = d["hunt"]
    c.boolean("hunt.enabled", hunt["enabled"])
    c.boolean("hunt.suggest", hunt["suggest"])
    hunt["languages"] = c.words("hunt.languages", hunt["languages"], HUNT_LANGUAGES)
    if any(not LANGUAGE.fullmatch(code) for code in hunt["languages"]):
        c.fail("hunt.languages", "unknown_entry")
    hunt["games"] = c.words("hunt.games", hunt["games"], HUNT_GAMES)
    hunt["skip"] = c.words("hunt.skip", hunt["skip"], HUNT_SKIP)

    a = d["analytics"]
    c.boolean("analytics.enabled", a["enabled"])
    a["refresh"] = c.number("analytics.refresh", a["refresh"], 1, 1440)
    a["days_ago"] = c.number("analytics.days_ago", a["days_ago"], 1, 3650)

    log = d["logger"]
    for key in ("save", "console_username", "auto_clear", "emoji", "less", "colored"):
        c.boolean(f"logger.{key}", log[key])
    for key in ("console_level", "file_level"):
        c.choice(f"logger.{key}", log[key], LEVELS)
    log["time_zone"] = c.text("logger.time_zone", log["time_zone"], required=True)
    try:
        ZoneInfo(log["time_zone"])
    except Exception:
        c.fail("logger.time_zone", "time_zone")
    for event, color in log["colors"].items():
        c.choice(f"logger.colors.{event}", color, COLORS)

    for name, n in d["notifications"].items():
        p, on = f"notifications.{name}", n["enabled"] is True
        c.boolean(f"{p}.enabled", n["enabled"])
        n["events"] = c.subset(f"{p}.events", n["events"], EVENTS)
        for key in ("token", "userkey", "password", "username", "room_id", "sound"):
            if key in n:
                n[key] = c.text(f"{p}.{key}", n[key], required=on)
        for key in ("webhook_api", "endpoint"):
            if key in n:
                n[key] = c.text(f"{p}.{key}", n[key], required=on, limit=2000)
                if n[key] and not re.match(r"https?://[^\s/]+", n[key]):
                    c.fail(f"{p}.{key}", "url")
    n = d["notifications"]
    t = n["telegram"]
    t["chat_id"] = c.text("notifications.telegram.chat_id", str(t["chat_id"]), t["enabled"] is True)
    if t["chat_id"] and not re.fullmatch(r"-?\d+|@\w+", t["chat_id"]):
        c.fail("notifications.telegram.chat_id", "chat_id")
    c.boolean("notifications.telegram.disable_notification", t["disable_notification"])
    c.boolean("notifications.discord.weekly", n["discord"]["weekly"])
    c.choice("notifications.webhook.method", n["webhook"]["method"], ["GET", "POST"])
    m = n["matrix"]
    m["homeserver"] = c.text("notifications.matrix.homeserver", m["homeserver"], m["enabled"] is True)
    if m["homeserver"] and not PLAIN.fullmatch(m["homeserver"]):
        c.fail("notifications.matrix.homeserver", "homeserver")
    n["pushover"]["priority"] = c.number(
        "notifications.pushover.priority", n["pushover"]["priority"], -2, 1)
    n["gotify"]["priority"] = c.number(
        "notifications.gotify.priority", n["gotify"]["priority"], 0, 10)

    d["defaults"] = _streamer_settings(c, "defaults", d["defaults"])

    streamers, seen = [], set()
    for i, s in enumerate(d["streamers"] if isinstance(d["streamers"], list) else []):
        s = s if isinstance(s, dict) else {}
        p = f"streamers.{i}"
        name = c.name(f"{p}.username", s.get("username")).lower()
        if name in seen:
            c.fail(f"{p}.username", "listed_twice", name=name)
        seen.add(name)
        streamers.append({
            "username": name,
            "enabled": c.boolean(f"{p}.enabled", s.get("enabled", True)),
            "overrides": _streamer_settings(c, f"{p}.overrides", s.get("overrides"), d["defaults"]),
        })
    d["streamers"] = streamers
    names = d["blacklist"] if isinstance(d["blacklist"], list) else []
    d["blacklist"] = list(dict.fromkeys(
        c.name(f"blacklist.{i}", v).lower() for i, v in enumerate(names)))
    if not d["followers"] and not any(s["enabled"] for s in streamers):
        c.fail("streamers", "one_channel")
    return d, c.errors


def mask(settings):
    out = copy.deepcopy(settings)
    for section, key in SECRETS:
        if out["notifications"][section][key]:
            out["notifications"][section][key] = SECRET_SET
    return out


def _moved(raw, current, section, key):
    """Would a stored secret go somewhere else than before?"""
    target = TARGETS.get((section, key))
    if not target or raw["notifications"][section][key] not in PLACEHOLDERS:
        return False
    new, old = raw["notifications"][section].get(target), current["notifications"][section][target]
    return not isinstance(new, str) or new.strip().lower() != old.strip().lower()


def withheld(raw, current):
    """Path -> Message for secrets that unmask leaves out for that reason."""
    out = {}
    for section, key in TARGETS:
        try:
            if _moved(raw, current, section, key):
                out[f"notifications.{section}.{key}"] = Message("other_server")
        except (KeyError, TypeError, AttributeError):
            pass
    return out


def unmask(raw, current):
    """Fills in unchanged secrets from the stored settings."""
    out = copy.deepcopy(raw)
    for section, key in SECRETS:
        try:
            if out["notifications"][section][key] in PLACEHOLDERS:
                out["notifications"][section][key] = (
                    "" if _moved(raw, current, section, key) else current["notifications"][section][key])
        except (KeyError, TypeError):
            pass
    return out


def revision(settings):
    blob = json.dumps(settings, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def set_aside(path):
    """Moves a corrupt file to *.corrupt-<time>. Returns the new path or None."""
    target = base = f"{path}.corrupt-{time.strftime('%Y%m%d-%H%M%S')}"
    for n in range(2, 100):
        if not os.path.exists(target):
            break
        target = f"{base}-{n}"
    try:
        os.rename(path, target)
    except OSError:  # already gone, or mounted read-only
        return None
    print(f"{path} was corrupt and is now {os.path.basename(target)}.", file=sys.stderr, flush=True)
    return target


def read_json(path, default=None):
    """Reads a JSON file. A corrupt one is moved aside, never silently overwritten."""
    try:
        with open(path, encoding="utf-8") as f:
            inode = os.fstat(f.fileno()).st_ino
            return json.load(f)
    except FileNotFoundError:
        return default
    except ValueError:  # JSONDecodeError and UnicodeDecodeError as well
        try:
            same = os.stat(path).st_ino == inode  # otherwise it was replaced in the meantime
        except OSError:
            same = False
        if same:
            set_aside(path)
        return default


def write_json(path, data, sync=True):
    """Atomic, and readable for the owner only (mkstemp creates files with 0600).

    sync=False does not wait for the disk, for files that are rewritten every few seconds.
    """
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".tmp-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            if sync:
                f.flush()
                os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


# --- Older installations --------------------------------------------------
# Until December 2026 some files and folders had German names. Order matters: the folder first.
RENAMED = [
    ("bilder", "images"), ("images/avatare", "images/avatars"), ("images/stand.json", "images/index.json"),
    ("runtime/drops_geduld.json", "runtime/drops_patience.json"), ("runtime/plaetze.json", "runtime/slots.json"),
]


def upgrade_layout(config):
    """Renames what still has its old name. Miner and panel both call this on start, whoever comes first does it.

    During an update the old miner may save once more after the new panel has already renamed the file.
    So the newer one of two files wins.
    """
    for old, new in RENAMED:
        old, new = Path(config) / old, Path(config) / new
        try:
            if old.exists() and (not new.exists() or old.is_file() and old.stat().st_mtime > new.stat().st_mtime):
                old.replace(new)
        except OSError:  # the other container was faster
            pass
