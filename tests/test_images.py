"""Offline test: downloading images. Allowed addresses only, checked content, slowly, a look at Twitch once a day."""
import json
import time
from types import SimpleNamespace

import requests

import run
import images

PNG, JPG = b"\x89PNG\r\n\x1a\n" + b"x" * 500, b"\xff\xd8\xff" + b"y" * 500
WEBP = b"RIFF\x00\x00\x00\x00WEBP" + b"z" * 50
BASE = "https://static-cdn.jtvnw.net/"
net, fetched, pauses = {}, [], []


def ok(text):
    print("OK", text)


class Answer:
    def __init__(self, status=200, data=b"", delay=0):
        self.status_code, self.data, self.delay = status, data, delay

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def iter_content(self, size):
        for i in range(0, len(self.data), size):
            CLOCK[0] += self.delay
            yield self.data[i:i + size]


def get(url, **kw):
    assert kw["timeout"] and kw["stream"] and kw["allow_redirects"] is False and "headers" not in kw
    fetched.append(url)
    answer = net.get(url)
    if answer is None:
        raise requests.ConnectionError("gone")
    return answer


CLOCK = [time.time()]
images.requests = SimpleNamespace(get=get, RequestException=requests.RequestException)
images.time = SimpleNamespace(time=lambda: CLOCK[0], monotonic=lambda: CLOCK[0], sleep=lambda s: pauses.append(s))
for folder in (images.AVATARS, images.DROPS):
    folder.mkdir(parents=True, exist_ok=True)

# --- Addresses ------------------------------------------------------------
for url in ("http://static-cdn.jtvnw.net/a.png", "https://static-cdn.jtvnw.net.example.com/a.png", "https://example.com/a.png",
            "https://static-cdn.jtvnw.net@example.com/a.png", "https://x:y@static-cdn.jtvnw.net/a.png", "https://static-cdn.jtvnw.net:8080/a.png",
            "file:///etc/passwd", "//static-cdn.jtvnw.net/a.png", "https://[broken", "", None, 5):
    assert not images.allowed(url) and not images.download(url, images.DROPS / "x") and images.drop_image(url) is None, url
assert not fetched and images.allowed(BASE + "a.png")
ok("https from the image server only, nothing else is even requested")

# --- Content --------------------------------------------------------------
target = images.DROPS / "test"
for name, answer in {"redirect": Answer(302, PNG), "missing": Answer(404, PNG), "big": Answer(data=PNG + b"0" * images.SIZE_LIMIT),
                      "html": Answer(data=b"<html><script>"), "svg": Answer(data=b"<svg onload=alert(1)>"), "empty": Answer(),
                      "slow": Answer(data=PNG * 1000, delay=5)}.items():
    net[BASE + name] = answer
    assert not images.download(BASE + name, target) and not target.exists(), name
assert not images.download(BASE + "gone", target)
assert not list(images.DROPS.iterdir()), "nothing half done is left behind"
for data in (PNG, JPG, WEBP, PNG + b"0" * (images.SIZE_LIMIT - len(PNG))):
    net[BASE + "good"] = Answer(data=data)
    assert images.download(BASE + "good", target) and target.read_bytes() == data
target.unlink()
ok("redirects and files that are too big, too slow or wrong are thrown away, PNG, JPEG and WebP are taken")

# --- Profile pictures -----------------------------------------------------
names = [f"channel_{i}" for i in range(120)]
questions = []


class Twitch:
    broken = False

    def post_gql_request(self, data):
        questions.append(data["query"])
        if self.broken:
            return {}
        asked = [n for n in names if f'"{n}"' in data["query"]]
        return {"data": {"users": [None] + [{"login": n, "profileImageURL": addresses.get(n)} for n in asked]}}


addresses = {n: f"{BASE}{n}-150x150.png" for n in names}
addresses["channel_1"], addresses["channel_2"] = "https://example.com/evil.png", None
for url in addresses.values():
    if url:
        net[url] = Answer(data=PNG)
net.pop(addresses["channel_3"])
b, twitch = images.Images(run), Twitch()
fetched.clear(), pauses.clear()
for _ in range(4):
    assert b.avatars(twitch, names)
there = {p.name for p in images.AVATARS.iterdir()}
assert there == set(names) - {"channel_1", "channel_2", "channel_3"} and len(questions) == 3, (len(there), len(questions))
assert len(pauses) >= len(fetched) == 118 and min(pauses) >= 1
assert "users(logins: [" in questions[0] and "profileImageURL(width: 150)" in questions[0]
ok("profile pictures in batches of 50, slowly, missing ones are skipped")

questions.clear(), fetched.clear()
b = images.Images(run)  # restart
assert b.avatars(twitch, names) and not questions
CLOCK[0] += 7 * 3600
net[addresses["channel_3"]] = Answer(data=JPG)
assert b.avatars(twitch, names) and len(questions) == 1 and (images.AVATARS / "channel_3").read_bytes() == JPG
questions.clear(), fetched.clear()
CLOCK[0] += 25 * 3600
addresses["channel_5"] = BASE + "new.png"
net[BASE + "new.png"] = Answer(data=JPG)
for _ in range(4):
    b.avatars(twitch, names)
assert len(questions) == 3 and fetched == [BASE + "new.png"], fetched
assert (images.AVATARS / "channel_5").read_bytes() == JPG
ok("nothing twice after a restart, one look per day, only pictures with a new address are loaded again")

CLOCK[0] += 25 * 3600
addresses["channel_5"] = BASE + "broken.png"
net[BASE + "broken.png"] = Answer(404)
for _ in range(4):
    b.avatars(twitch, names)
assert (images.AVATARS / "channel_5").read_bytes() == JPG and b.index["channel_5"]["url"] == BASE + "new.png"
CLOCK[0] += 7 * 3600
net[BASE + "broken.png"] = Answer(data=PNG)
assert b.avatars(twitch, names) and (images.AVATARS / "channel_5").read_bytes() == PNG
ok("if a new picture cannot be loaded, the old one stays and it is tried again later")

twitch.broken = True
CLOCK[0] += 8 * 86400
assert not b.avatars(twitch, names) and len(list(images.AVATARS.iterdir())) == 118
ok("if Twitch does not answer, the old pictures stay")

run.state.data["streamers"] = [{"name": "good_1"}, {"name": '"]) { x } #'}, {"name": "../../x"}]
run.state.data["slots"] = [{"name": "good_1"}, {"name": "a_guest"}]
assert b.channels() == ["good_1", "a_guest"]
ok("only valid names get into the query, guests of the drop hunter included")

# --- Drop images ----------------------------------------------------------
url = BASE + "drops/hat.png"
assert images.drop_image(url) is None and images.drop_image(url) is None
b.drops()
net[url] = Answer(data=PNG)
fetched.clear()
b.drops()
assert not fetched, "after an error not right away again"
CLOCK[0] += 7 * 3600
b.drops()
path = images.drop_image(url)
assert path.startswith("/dropimg/") and len(path) == 41 and fetched == [url]
b.drops()
assert fetched == [url]
ok("drop images loaded once, after an error again later")

(run.RUNTIME / "drops.json").write_text(json.dumps({"earned": [{"image": path}]}))
CLOCK[0] += 91 * 86400
b.clean_up(["channel_7"])
assert [p.name for p in images.AVATARS.iterdir()] == ["channel_7"] and len(list(images.DROPS.iterdir())) == 1
ok("after 90 days, what nobody needs any more disappears")
print("ALL OK")
