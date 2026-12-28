"""Is there a newer version on GitHub, and does the miner have to restart for it?

The panel only looks and asks. Updating is done by update.sh on the server, because a container must not
control Docker. With "./update.sh --button on" the server watches for the file REQUEST and then starts
update.sh by itself; what comes of it is in the file REPORT. Without that, the panel shows the command.
"""
import re
import threading
import time

import requests

import miner_config as mc

COMPARE = "https://api.github.com/repos/SilberGecko6917/twitch-miner/compare/{}...main"
AGAIN = 10         # seconds in which the button "search for updates" does not ask a second time
EVERY, RETRY = 6 * 3600, 3600  # seconds between two looks at GitHub, and after a failed one
PICK_UP = 60       # the server takes a request within a second or two
LONGEST = 45 * 60  # building takes some minutes, on a small computer more
LISTED = 20        # changes shown in the panel
MANY_FILES = 300   # GitHub does not list more, so the miner may be among the rest


def read(path):
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def summary(answer, miner_files):
    """What GitHub says about the versions between ours and the newest one."""
    files = answer.get("files") or []
    names = {f.get(key) for f in files for key in ("filename", "previous_filename")} - {None}
    restart = len(files) >= MANY_FILES or any(n == own or n.startswith(own + "/") for n in names for own in miner_files)
    commits = answer.get("commits") or []
    titles = [re.sub(r" \(#\d+\)$", "", c["commit"]["message"].split("\n")[0]) for c in reversed(commits)]
    return {"count": answer["ahead_by"], "newest": commits[-1]["sha"] if commits else None, "restart": restart, "changes": titles[:LISTED]}


class Updates:
    def __init__(self, app_folder, runtime):
        commit = read(app_folder / "commit").strip()  # written by the Dockerfile
        self.commit = commit if re.fullmatch(r"[0-9a-f]{40}", commit) else None
        self.miner_files = read(app_folder / "miner-files").split()
        self.request, self.report = runtime / "update-request", runtime / "update.json"
        self.found, self.checked, self.next = None, None, 0
        self.searched, self.result = 0, None
        self.lock = threading.Lock()

    def check(self, now):
        """Called every few seconds, asks GitHub a few times a day."""
        if not self.commit or now < self.next:
            return
        self.next = now + RETRY
        answer = requests.get(COMPARE.format(self.commit), timeout=10, headers={"Accept": "application/vnd.github+json"})
        if answer.status_code == 404:  # own changes that GitHub does not know
            self.found, self.checked, self.next = None, None, now + EVERY
            return
        answer.raise_for_status()
        self.found, self.checked, self.next = summary(answer.json(), self.miner_files), now, now + EVERY

    def search(self, now):
        """Somebody wants to know right now. Returns ok, failed or unknown (GitHub does not know our version)."""
        with self.lock:
            if now - self.searched >= AGAIN:
                self.searched, self.next = now, 0
                try:
                    self.check(now)
                    self.result = "ok" if self.checked else "unknown"
                except (requests.RequestException, ValueError, KeyError):
                    self.result = "failed"
            return self.result

    def progress(self, report, now):
        """None, waiting, running, failed or stuck (the server does not react)."""
        try:
            return "waiting" if now - self.request.stat().st_mtime < PICK_UP else "stuck"
        except OSError:
            pass
        state, age = report.get("state"), now - report.get("at", 0)
        if state == "running":
            return "running" if age < LONGEST else "stuck"
        return state if state == "failed" else None

    def status(self, now):
        """For the panel. available is None if there is nothing new or nothing is known."""
        report = mc.read_json(self.report)
        report = report if isinstance(report, dict) else {}
        available = self.found if self.found and self.found["count"] else None
        progress = self.progress(report, now)
        if progress not in ("waiting", "running") and not available:
            progress = None  # an old failure is of no interest once the version is up to date
        return {"commit": self.commit, "checked": self.checked, "available": available, "button": report.get("button") is True,
                "progress": progress, "message": str(report.get("message") or "")[:2000] if progress == "failed" else None}

    def start(self, now=None):
        """Asks the server for the update. False if that is not possible right now."""
        status = self.status(now or time.time())
        if not (status["button"] and status["available"]) or status["progress"] in ("waiting", "running"):
            return False
        self.request.unlink(missing_ok=True)  # an old request nobody took
        self.request.touch(mode=0o600)
        return True
