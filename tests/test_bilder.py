"""Offline-Test: Bilder laden. Nur erlaubte Adressen, geprüfter Inhalt, gedrosselt, einmal pro Woche."""
import json
import time
from types import SimpleNamespace

import requests

import run
import bilder

PNG, JPG = b"\x89PNG\r\n\x1a\n" + b"x" * 500, b"\xff\xd8\xff" + b"y" * 500
WEBP = b"RIFF\x00\x00\x00\x00WEBP" + b"z" * 50
BASIS = "https://static-cdn.jtvnw.net/"
netz, geholt, pausen = {}, [], []


def ok(text):
    print("OK", text)


class Antwort:
    def __init__(self, status=200, daten=b"", dauer=0):
        self.status_code, self.daten, self.dauer = status, daten, dauer

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def iter_content(self, groesse):
        for i in range(0, len(self.daten), groesse):
            UHR[0] += self.dauer
            yield self.daten[i:i + groesse]


def get(url, **kw):
    assert kw["timeout"] and kw["stream"] and kw["allow_redirects"] is False and "headers" not in kw
    geholt.append(url)
    antwort = netz.get(url)
    if antwort is None:
        raise requests.ConnectionError("weg")
    return antwort


UHR = [time.time()]
bilder.requests = SimpleNamespace(get=get, RequestException=requests.RequestException)
bilder.time = SimpleNamespace(time=lambda: UHR[0], monotonic=lambda: UHR[0], sleep=lambda s: pausen.append(s))
for o in (bilder.AVATARE, bilder.DROPS):
    o.mkdir(parents=True, exist_ok=True)

# --- Adressen -------------------------------------------------------------
for url in ("http://static-cdn.jtvnw.net/a.png", "https://static-cdn.jtvnw.net.example.com/a.png", "https://example.com/a.png",
            "https://static-cdn.jtvnw.net@example.com/a.png", "https://x:y@static-cdn.jtvnw.net/a.png", "https://static-cdn.jtvnw.net:8080/a.png",
            "file:///etc/passwd", "//static-cdn.jtvnw.net/a.png", "https://[kaputt", "", None, 5):
    assert not bilder.erlaubt(url) and not bilder.laden(url, bilder.DROPS / "x") and bilder.drop_bild(url) is None, url
assert not geholt and bilder.erlaubt(BASIS + "a.png")
ok("nur https vom Bilderserver, alles andere wird nicht einmal angefragt")

# --- Inhalt ---------------------------------------------------------------
ziel = bilder.DROPS / "test"
for name, antwort in {"umleitung": Antwort(302, PNG), "fehlt": Antwort(404, PNG), "gross": Antwort(daten=PNG + b"0" * bilder.GRENZE),
                      "html": Antwort(daten=b"<html><script>"), "svg": Antwort(daten=b"<svg onload=alert(1)>"), "leer": Antwort(),
                      "langsam": Antwort(daten=PNG * 1000, dauer=5)}.items():
    netz[BASIS + name] = antwort
    assert not bilder.laden(BASIS + name, ziel) and not ziel.exists(), name
assert not bilder.laden(BASIS + "weg", ziel)
assert not list(bilder.DROPS.iterdir()), "es bleibt nichts Halbes liegen"
for daten in (PNG, JPG, WEBP, PNG + b"0" * (bilder.GRENZE - len(PNG))):
    netz[BASIS + "gut"] = Antwort(daten=daten)
    assert bilder.laden(BASIS + "gut", ziel) and ziel.read_bytes() == daten
ziel.unlink()
ok("Umleitungen, zu große, zu langsame und falsche Dateien werden verworfen, PNG, JPEG und WebP genommen")

# --- Profilbilder ---------------------------------------------------------
namen = [f"kanal_{i}" for i in range(120)]
fragen = []


class Twitch:
    kaputt = False

    def post_gql_request(self, daten):
        fragen.append(daten["query"])
        if self.kaputt:
            return {}
        gefragt = [n for n in namen if f'"{n}"' in daten["query"]]
        return {"data": {"users": [None] + [{"login": n, "profileImageURL": adressen.get(n)} for n in gefragt]}}


adressen = {n: f"{BASIS}{n}-150x150.png" for n in namen}
adressen["kanal_1"], adressen["kanal_2"] = "https://example.com/boese.png", None
for url in adressen.values():
    if url:
        netz[url] = Antwort(daten=PNG)
netz.pop(adressen["kanal_3"])
b, twitch = bilder.Bilder(run), Twitch()
geholt.clear(), pausen.clear()
for _ in range(4):
    assert b.avatare(twitch, namen)
da = {p.name for p in bilder.AVATARE.iterdir()}
assert da == set(namen) - {"kanal_1", "kanal_2", "kanal_3"} and len(fragen) == 3, (len(da), len(fragen))
assert len(pausen) >= len(geholt) == 118 and min(pausen) >= 1
assert "users(logins: [" in fragen[0] and "profileImageURL(width: 150)" in fragen[0]
ok("Profilbilder in Blöcken zu 50, gedrosselt, fehlende werden übersprungen")

fragen.clear(), geholt.clear()
b = bilder.Bilder(run)  # Neustart
assert b.avatare(twitch, namen) and not fragen
UHR[0] += 7 * 3600
netz[adressen["kanal_3"]] = Antwort(daten=JPG)
assert b.avatare(twitch, namen) and len(fragen) == 1 and (bilder.AVATARE / "kanal_3").read_bytes() == JPG
fragen.clear(), geholt.clear()
UHR[0] += 8 * 86400
adressen["kanal_5"] = BASIS + "neu.png"
netz[BASIS + "neu.png"] = Antwort(daten=JPG)
for _ in range(4):
    b.avatare(twitch, namen)
assert len(fragen) == 3 and geholt == [BASIS + "neu.png"], geholt
assert (bilder.AVATARE / "kanal_5").read_bytes() == JPG
ok("nach einem Neustart nichts doppelt, nach einer Woche neu geprüft, nur geänderte neu geladen")

twitch.kaputt = True
UHR[0] += 8 * 86400
assert not b.avatare(twitch, namen) and len(list(bilder.AVATARE.iterdir())) == 118
ok("antwortet Twitch nicht, bleiben die alten Bilder")

run.state.data["streamers"] = [{"name": "gut_1"}, {"name": '"]) { x } #'}, {"name": "../../x"}]
assert b.kanaele() == ["gut_1"]
ok("nur gültige Namen kommen in die Abfrage")

# --- Drop-Bilder ----------------------------------------------------------
url = BASIS + "drops/hut.png"
assert bilder.drop_bild(url) is None and bilder.drop_bild(url) is None
b.drops()
netz[url] = Antwort(daten=PNG)
geholt.clear()
b.drops()
assert not geholt, "nach einem Fehler erst später wieder"
UHR[0] += 7 * 3600
b.drops()
pfad = bilder.drop_bild(url)
assert pfad.startswith("/dropimg/") and len(pfad) == 41 and geholt == [url]
b.drops()
assert geholt == [url]
ok("Drop-Bilder einmal geladen, nach einem Fehler später noch einmal")

(run.RUNTIME / "drops.json").write_text(json.dumps({"earned": [{"image": pfad}]}))
UHR[0] += 91 * 86400
b.aufraeumen(["kanal_7"])
assert [p.name for p in bilder.AVATARE.iterdir()] == ["kanal_7"] and len(list(bilder.DROPS.iterdir())) == 1
ok("nach 90 Tagen verschwindet, was niemand mehr braucht")
print("ALLES OK")
