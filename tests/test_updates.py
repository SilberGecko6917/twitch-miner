"""Offline test: update check, request of the button, what the panel shows."""
import json
import os
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

FOLDER = Path(tempfile.mkdtemp())
CONFIG, RUNTIME = FOLDER / "config", FOLDER / "config/runtime"
RUNTIME.mkdir(parents=True)
os.environ.update(CONFIG_DIR=str(CONFIG), ANALYTICS_DIR=str(FOLDER))

import app as panel  # noqa: E402
import updates  # noqa: E402

HEAD = {"X-Miner-UI": "1", "X-Miner-Lang": "en"}
OURS, NEWEST = "a" * 40, "b" * 40
now = time.time()


def ok(text):
    print("OK", text)


def answer(files, count=2, status=200):
    commits = [{"sha": "c" * 40, "commit": {"message": "First (#1)\n\nMore"}}, {"sha": NEWEST, "commit": {"message": "Second"}}][:count]
    data = {"ahead_by": count, "files": files, "commits": commits}

    def refuse():
        assert status == 200, f"status {status}"
    return SimpleNamespace(status_code=status, json=lambda: data, raise_for_status=refuse)


asked = []


def github(reply):
    def get(url, **_):
        asked.append(url)
        return reply
    updates.requests = SimpleNamespace(get=get, RequestException=OSError)


(FOLDER / "miner-files").write_text("miner\nwebui/messages.py\nupstream\n")

# --- The real list: whatever the Dockerfile puts next to the miner ---------
listed = Path("/app/miner-files").read_text().split()
copied = next(line for line in Path("/app/Dockerfile").read_text().splitlines() if line.startswith("COPY miner/*.py")).split()[1:-1]
missing = [f for f in copied if f != "miner/*.py" and f not in listed]
assert "miner" in listed and not missing, missing
ok("docker/miner-files covers everything the miner is built from")

# --- No version known -----------------------------------------------------
github(answer([]))
unknown = updates.Updates(FOLDER, RUNTIME)
unknown.check(now)
assert not asked and unknown.status(now)["available"] is None and not unknown.start(now)
ok("without a known version nobody is asked")

# --- What GitHub answers --------------------------------------------------
(FOLDER / "commit").write_text(OURS + "\n")


def look(files, **more):
    github(answer(files, **more))
    u = updates.Updates(FOLDER, RUNTIME)
    u.check(now)
    return u


names = lambda *files: [{"filename": f} for f in files]  # noqa: E731
u = look(names("webui/app.py", "miner-notes.md", "README.md"))
assert OURS in asked[-1] and u.found == {"count": 2, "newest": NEWEST, "restart": False, "changes": ["Second", "First"]}, u.found
assert look(names("webui/messages.py")).found["restart"] and look(names("upstream")).found["restart"] and look(names("miner/run.py")).found["restart"]
assert look([{"filename": "old/run.py", "previous_filename": "miner/run.py"}]).found["restart"]
assert look(names(*map(str, range(300)))).found["restart"], "the list of files is cut off"
assert look([], count=0).status(now)["available"] is None
assert look([], status=404).found is None
ok("the miner only has to restart when its own files changed")

before = len(asked)
u = look([])
u.check(now + 60)
assert len(asked) == before + 1
u.check(now + updates.EVERY)
assert len(asked) == before + 2
github(answer([], status=500))
try:
    u.check(now + 2 * updates.EVERY)
    raise SystemExit("an error should be raised")
except AssertionError:
    pass
assert u.found and u.next == now + 2 * updates.EVERY + updates.RETRY
ok("a few times a day, after an error an hour later, the last result stays")

# --- Searching by hand ----------------------------------------------------
u = look([], count=0)
github(answer(names("webui/app.py")))
before = len(asked)
assert u.search(now + 60) == "ok" and u.status(now)["available"] and len(asked) == before + 1, "does not wait for the next look"
assert u.search(now + 61) == "ok" and len(asked) == before + 1, "not twice in a row"


def offline(*_, **__):
    raise updates.requests.RequestException("no network")


updates.requests = SimpleNamespace(get=offline, RequestException=OSError)
assert u.search(now + 120) == "failed" and u.found, "the last result stays"
github(answer([], status=404))
assert u.search(now + 180) == "unknown" and unknown.search(now) == "unknown"
ok("search right away, not too often, says when GitHub does not answer")

# --- Button ---------------------------------------------------------------


def report(**values):
    (RUNTIME / "update.json").write_text(json.dumps(values))


u = look(names("webui/app.py"))
assert not u.start(now), "not switched on"
report(button=True, state="ready", at=now)
assert u.start(now) and u.request.exists() and u.status(now)["progress"] == "waiting" and not u.start(now)
assert u.status(now + 100)["progress"] == "stuck"
u.request.unlink()
report(button=True, state="running", at=now)
assert u.status(now)["progress"] == "running" and not u.start(now) and u.status(now + 3 * 3600)["progress"] == "stuck"
report(button=True, state="failed", at=now, message="Aborted: no")
assert u.status(now)["message"] == "Aborted: no" and u.start(now)
u.request.unlink()
u.found = None
assert u.status(now)["progress"] is None, "old failure"
(RUNTIME / "update.json").write_text("[]")
assert u.status(now)["button"] is False
ok("request, in progress, failed, no reaction")

# --- Panel ----------------------------------------------------------------
web = panel.app.test_client()
password = (CONFIG / "initial_password.txt").read_text().strip()
assert web.post("/api/update", headers=HEAD, base_url="https://localhost").status_code == 401
assert web.post("/api/login", json={"password": password}, headers=HEAD, base_url="https://localhost").status_code == 200
assert web.post("/api/update/search").status_code == 403
panel.updates = look([], count=0)
github(answer(names("webui/app.py")))
found = web.post("/api/update/search", headers=HEAD, base_url="https://localhost").get_json()
assert found["result"] == "ok" and found["update"]["available"]["count"] == 2, found
assert web.post("/api/update", headers=HEAD, base_url="https://localhost").status_code == 409
report(button=True, state="ready", at=now)
assert web.post("/api/update", headers=HEAD, base_url="https://localhost").status_code == 200
state = web.get("/api/state", base_url="https://localhost").get_json()["update"]
assert state["progress"] == "waiting" and state["available"]["count"] == 2 and state["commit"] == OURS
ok("the panel shows it and passes the request on, only after signing in")
print("ALL OK")
