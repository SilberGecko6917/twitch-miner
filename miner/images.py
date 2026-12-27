# -*- coding: utf-8 -*-
"""
Images: downloads profile pictures and drop images in the background to config/images/. The panel only serves them.

So the browser needs no foreign address, and Twitch does not learn when somebody opens the panel.
Only HOST is contacted, over https, without redirects, with limits for time and size, one after the other.
Whatever is not PNG, JPEG or WebP is thrown away.

Started in run.py.
"""
import hashlib
import logging
import os
import re
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

import requests

import miner_config as mc

FOLDER = Path(__file__).resolve().parent / "config" / "images"
AVATARS, DROPS, INDEX = FOLDER / "avatars", FOLDER / "drops", FOLDER / "index.json"

HOST = "static-cdn.jtvnw.net"
SIZE_LIMIT = 1024 * 1024
TIMEOUT = (5, 10)            # connecting, waiting for data
TIME_LIMIT = 30              # seconds for a whole image
PAUSE = 1.0                  # seconds between two images
FRESH = 86400                # ask Twitch once a day whether a profile picture has a new address
AFTER_ERROR = 6 * 3600
BATCH = 50                   # channels per request
UNUSED = 90 * 86400          # after this, images nobody needs any more are deleted

logger = logging.getLogger("TwitchChannelPointsMiner.images")
_lock = threading.Lock()
_wanted = {}  # address of a drop image -> earliest next attempt


def allowed(url):
    try:
        parts = urlsplit(url)
        return (parts.scheme == "https" and parts.hostname == HOST and parts.port in (None, 443)
                and parts.username is None and parts.password is None)
    except (ValueError, TypeError, AttributeError):
        return False


def download(url, target):
    """Downloads an image. True if it is checked and in place afterwards."""
    if not allowed(url):
        return False
    end, data = time.monotonic() + TIME_LIMIT, b""
    try:
        with requests.get(url, stream=True, timeout=TIMEOUT, allow_redirects=False) as response:
            if response.status_code != 200:
                return False
            for piece in response.iter_content(16384):
                data += piece
                if len(data) > SIZE_LIMIT or time.monotonic() > end:
                    return False
    except (requests.RequestException, OSError):
        return False
    if mc.image_type(data) is None:
        return False
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, target)
    except BaseException:
        os.unlink(tmp)
        raise
    return True


def drop_image(url):
    """Path on our own server or None. A missing image is fetched in the background."""
    if not allowed(url):
        return None
    name = hashlib.sha256(url.encode()).hexdigest()[:32]
    if (DROPS / name).is_file():
        return f"/dropimg/{name}"
    with _lock:
        _wanted.setdefault(url, 0)
    return None


class Images:
    def __init__(self, run):
        self.run = run
        data = mc.read_json(str(INDEX), {})
        # channel -> {url, next}; "next" was called "naechste" until December 2026
        self.index = {n: {"url": e.get("url"), "next": e.get("next", e.get("naechste", 0))}
                      for n, e in data.items() if isinstance(e, dict)} if isinstance(data, dict) else {}

    def channels(self):
        """Names from the state for the panel: without retired channels, valid ones only. Guests are included."""
        with self.run.state.lock:
            rows = [*self.run.state.data["streamers"], *self.run.state.data.get("slots", [])]
        return [n for n in dict.fromkeys(r["name"] for r in rows) if mc.NAME.fullmatch(n)]

    def addresses(self, twitch, names):
        """Asks for the addresses of the profile pictures. None if Twitch does not answer."""
        quoted = ", ".join(f'"{n}"' for n in names)  # letters, digits and _ only, see channels()
        response = twitch.post_gql_request({
            "operationName": "ProfileImages", "variables": {},
            "query": "query ProfileImages { users(logins: [%s]) { login profileImageURL(width: 150) } }" % quoted})
        users = ((response or {}).get("data") or {}).get("users")
        if users is None:
            return None
        return {(u.get("login") or "").lower(): u.get("profileImageURL") for u in users if u}

    def avatars(self, twitch, names):
        """Checks profile pictures that are due, one batch at most, and downloads those with a new address.

        False if Twitch does not answer.
        """
        now = time.time()
        due = [n for n in names if self.index.get(n, {}).get("next", 0) <= now
               or self.index[n].get("url") and not (AVATARS / n).is_file()][:BATCH]
        if not due:
            return True
        addresses = self.addresses(twitch, due)
        if addresses is None:
            return False
        for name in due:
            url, old = addresses.get(name), self.index.get(name, {})
            there = (AVATARS / name).is_file()
            if url and not (there and url == old.get("url")):
                done = download(url, AVATARS / name)
                time.sleep(PAUSE)
                if there and not done:  # keep the old picture, try the new one again later
                    self.index[name] = {"url": old.get("url"), "next": now + AFTER_ERROR}
                    continue
                there = done
            self.index[name] = {"url": url if there else None, "next": now + (FRESH if there or not url else AFTER_ERROR)}
        mc.write_json(str(INDEX), self.index)
        return True

    def drops(self):
        now = time.time()
        with _lock:
            pending = [u for u, after in _wanted.items() if after <= now]
        for url in pending:
            done = download(url, DROPS / hashlib.sha256(url.encode()).hexdigest()[:32])
            with _lock:
                if done:
                    _wanted.pop(url, None)
                else:
                    _wanted[url] = now + AFTER_ERROR
            time.sleep(PAUSE)

    def clean_up(self, names):
        """Deletes old images of channels and drops that are not mentioned anywhere any more."""
        listing = self.run.RUNTIME / "drops.json"
        text = listing.read_text(encoding="utf-8") if listing.is_file() else ""
        needed = set(names) | set(re.findall(r"/dropimg/([0-9a-f]{32})", text))
        for file in [*AVATARS.iterdir(), *DROPS.iterdir()]:
            if file.name not in needed and time.time() - file.stat().st_mtime > UNUSED:
                file.unlink(missing_ok=True)
                self.index.pop(file.name, None)

    def loop(self):
        after = clean_up = 0
        while True:
            time.sleep(10)
            miner = self.run.state.miner
            try:
                if miner is None or not miner.running or not self.run.ready(miner):
                    continue
                names = self.channels()
                self.drops()
                if time.time() >= after and not self.avatars(miner.twitch, names):
                    after = time.time() + 3600
                if time.time() >= clean_up:
                    if clean_up:
                        self.clean_up(names)
                    clean_up = time.time() + 86400
            except Exception as error:  # images are a bonus, the miner works without them
                after = time.time() + 3600
                logger.debug(f"Images: {error!r}")


def start(run):
    for folder in (FOLDER, AVATARS, DROPS):
        folder.mkdir(parents=True, exist_ok=True)
        for rest in folder.glob(".tmp-*"):  # from an interrupted run
            rest.unlink(missing_ok=True)
    threading.Thread(target=Images(run).loop, name="Images", daemon=True).start()
