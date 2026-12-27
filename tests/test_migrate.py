"""Offline test: migrate.sh takes over an older installation, this project in another folder, or a backup."""
import os
import subprocess
import tempfile
from pathlib import Path

SOURCE = Path("/app/migrate.sh").read_text(encoding="utf-8")


def ok(text):
    print("OK", text)


def project():
    """A freshly cloned project: empty folders with their .gitkeep."""
    folder = Path(tempfile.mkdtemp()) / "new"
    for name in ("config", "cookies", "logs", "analytics"):
        (folder / name).mkdir(parents=True)
        (folder / name / ".gitkeep").touch()
    (folder / "migrate.sh").write_text(SOURCE, encoding="utf-8")
    return folder


def fill(folder, keep=False):
    """An installation with data. keep: like this project, with .gitkeep files."""
    for path, text in {"config/settings.json": "{}", "config/web_auth.json": "{}", "config/runtime/state.json": "{}",
                       "cookies/me.pkl": "secret", "analytics/me/channel.json": "{}", "logs/me.log": "old"}.items():
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).write_text(text)
    for name in ("config", "cookies", "logs", "analytics") if keep else ():
        (folder / name / ".gitkeep").touch()
    return folder


def run(new, source):
    return subprocess.run(["bash", str(new / "migrate.sh"), str(source)], capture_output=True, text=True)


def files(folder):
    return {str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file()}


TAKEN = {"config/settings.json", "config/web_auth.json", "config/runtime/state.json", "cookies/me.pkl", "analytics/me/channel.json"}
KEEP = {f"{n}/.gitkeep" for n in ("config", "cookies", "logs", "analytics")}

old = fill(Path(tempfile.mkdtemp()) / "dashboard")
new = project()
os.chmod(old / "config", 0o750)
before = files(old)
out = run(new, old)
assert out.returncode == 0, out.stderr
assert files(new) == TAKEN | KEEP | {"migrate.sh"} and files(old) == before, files(new)
assert (new / "config").stat().st_mode & 0o777 == 0o750 and (new / "cookies/me.pkl").read_text() == "secret"
assert "Your password stays the same" in out.stdout and "docker compose down" in out.stdout and not list(new.glob(".migrate.*"))
ok("the old dashboard: settings, login and history arrive, the source stays as it was")

again = run(new, old)
assert again.returncode == 1 and "already contains data" in again.stderr and files(new) == TAKEN | KEEP | {"migrate.sh"}
ok("existing data is never overwritten")

old = fill(Path(tempfile.mkdtemp()) / "twitch-miner", keep=True)
(old / ".env").write_text("PANEL_PORT=9000\n")
new = project()
out = run(new, old)
assert out.returncode == 0 and files(new) == TAKEN | KEEP | {"migrate.sh"} and ".env were not copied" in out.stdout, out.stderr
ok("this project in another folder")

for members in (["config", "cookies", "analytics"], ["./config", "./cookies", "./analytics"], ["../twitch-miner/config", "../twitch-miner/cookies", "../twitch-miner/analytics"]):
    backup = Path(tempfile.mkdtemp()) / "backup.tar.gz"
    base, names = (old.parent, [m[3:] for m in members]) if members[0].startswith("..") else (old, members)
    subprocess.run(["tar", "czf", str(backup), "-C", str(base), *names], check=True)
    new = project()
    out = run(new, backup)
    assert out.returncode == 0 and files(new) == TAKEN | KEEP | {"migrate.sh"}, (members, out.stderr)
    assert "on the old machine" in out.stdout and not list(new.glob(".migrate.*"))
ok("a backup from another machine, however it was packed")

junk = Path(tempfile.mkdtemp()) / "junk.tar.gz"
junk.write_text("not an archive")
empty = Path(tempfile.mkdtemp())
new = project()
for source, reason in ((junk, "cannot be unpacked"), (empty, "nothing to take over"), (Path("/nowhere"), "There is no folder"), (new, "That is this folder")):
    out = run(new, source)
    assert out.returncode == 1 and reason in out.stderr and files(new) == KEEP | {"migrate.sh"}, (source, out.stderr)
    assert not list(new.glob(".migrate.*"))
ok("a wrong source changes nothing")
print("ALL OK")
