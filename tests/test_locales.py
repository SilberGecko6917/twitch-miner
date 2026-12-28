"""Offline test: the texts of the panel. Same keys and placeholders in both languages, none missing, none unused."""
import re
import sys
from pathlib import Path

JS = Path("/app/webui/static/js")
FILES = {lang: {p.stem: p for p in sorted((JS / "locales" / lang).glob("*.js")) if p.stem != "index"} for lang in ("de", "en")}
if not FILES["de"] or not FILES["en"]:
    print("SKIPPED: there are no locale files yet")
    sys.exit(0)
PLURALS = {"zero", "one", "two", "few", "many", "other"}
TOKEN = re.compile(r"""\s*(?:(?P<skip>//[^\n]*|/\*.*?\*/)|(?P<string>'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|`(?:\\.|[^`\\])*`)|(?P<word>[\w$]+)|(?P<sign>[{}\[\]:,+;]|\.\.\.))""", re.S)


def ok(text):
    print("OK", text)


class Reader:
    """Reads the one object literal of a locale file. Keys, strings, lists and nested objects, nothing else."""

    def __init__(self, path):
        text = path.read_text(encoding="utf-8")
        start = re.search(r"export\s+default\s*", text)
        assert start, f"{path}: no export default"
        self.path, self.tokens, at = path, [], start.end()
        while text[at:].strip(" \n\t\r;"):
            m = TOKEN.match(text, at)
            assert m, f"{path}: cannot read {text[at:at + 60]!r}"
            if not m["skip"]:
                self.tokens.append(m)
            at = m.end()
        self.at = 0

    def peek(self):
        return self.tokens[self.at][0].strip()

    def take(self, expected=None):
        m = self.tokens[self.at]
        assert expected is None or m[0].strip() == expected, f"{self.path}: {expected!r} expected, found {m[0].strip()!r}"
        self.at += 1
        return m

    def value(self):
        if self.peek() == "{":
            self.take()
            out = {}
            while self.peek() != "}":
                m = self.take()
                key = m["word"] or m["string"][1:-1]
                self.take(":")
                assert key not in out, f"{self.path}: {key} twice"
                out[key] = self.value()
                if self.peek() == ",":
                    self.take()
            self.take("}")
            return out
        if self.peek() == "[":
            self.take()
            out = []
            while self.peek() != "]":
                out.append(self.value())
                if self.peek() == ",":
                    self.take()
            self.take("]")
            return {str(i): v for i, v in enumerate(out)}
        text = ""
        while True:
            m = self.take()
            assert m["string"], f"{self.path}: a text was expected, found {m[0].strip()!r}"
            assert not (m["string"][0] == "`" and "${" in m["string"]), f"{self.path}: use {{name}} instead of ${{...}}"
            text += m["string"][1:-1]
            if self.at < len(self.tokens) and self.peek() == "+":
                self.take()
                continue
            return text


def flat(value, prefix):
    """Key -> text, plural forms -> {form: text}"""
    if isinstance(value, str):
        return {prefix: value}
    if value and value.keys() <= PLURALS and "other" in value:
        return {prefix: value}
    out = {}
    for k, v in value.items():
        out.update(flat(v, f"{prefix}.{k}"))
    return out


texts = {lang: {k: v for area, path in files.items() for k, v in flat(Reader(path).value(), area).items()} for lang, files in FILES.items()}
de, en = texts["de"], texts["en"]
problems = []
if FILES["de"].keys() != FILES["en"].keys():
    problems.append(f"files differ: {sorted(FILES['de'].keys() ^ FILES['en'].keys())}")
problems += [f"only in German: {k}" for k in sorted(de.keys() - en.keys())] + [f"only in English: {k}" for k in sorted(en.keys() - de.keys())]


def placeholders(text):
    return {p for t in (text.values() if isinstance(text, dict) else [text]) for p in re.findall(r"\{(\w+)\}", t)}


for key in sorted(de.keys() & en.keys()):
    if placeholders(de[key]) != placeholders(en[key]):
        problems.append(f"placeholders differ: {key} {placeholders(de[key])} {placeholders(en[key])}")
    if (de[key] == "") != (en[key] == ""):
        problems.append(f"empty in one language: {key}")
    for lang, text in (("de", de[key]), ("en", en[key])):
        if isinstance(text, dict) and "one" not in text:
            problems.append(f"no singular in {lang}: {key}")

# --- Used and missing keys ------------------------------------------------
code = "\n".join(p.read_text(encoding="utf-8") for p in sorted(JS.rglob("*.js")) if "locales" not in p.parts)
code = re.sub(r"/\*.*?\*/|(?<![:'\"`\w])//[^\n]*", "", code, flags=re.S)  # examples in comments are no usage
areas = "|".join(sorted(FILES["en"]))
used = set(re.findall(rf"""['"`]((?:{areas})\.[\w.]+)['"`]""", code))
# t(`area.group.${name}`): everything below this prefix counts as used
prefixes = {p for p in re.findall(rf"""`((?:{areas})\.[\w.]*)\$\{{""", code)}
known = {k for key in en for k in [key, *(key.rsplit(".", n)[0] for n in range(1, key.count(".") + 1))]}
missing = sorted(k for k in used if k not in known and not any(k.startswith(p) for p in prefixes))
problems += [f"missing: {k}" for k in missing if not k.endswith((".js", "."))]
unused = [k for k in sorted(en) if k not in used and not any(k == u or k.startswith(u + ".") for u in used) and not any(k.startswith(p) for p in prefixes)]
problems += [f"unused: {k}" for k in unused]
for p in problems[:80]:
    print("   ", p)
assert not problems, f"{len(problems)} problems"
ok(f"{len(en)} texts in {len(FILES['en'])} files: same keys and placeholders in both languages, all of them used, none missing")

# --- Credits: the panel names the same projects as CREDITS.md ---------------
named = set(re.findall(r"^\s*\['\w+', '([\w-]+/[\w.-]+)'", (JS / "credits.js").read_text(encoding="utf-8"), re.M))
listed = set(re.findall(r"\]\(https://github\.com/([\w-]+/[\w.-]+)\)", Path("/app/CREDITS.md").read_text(encoding="utf-8")))
assert named and named == listed, f"panel and CREDITS.md differ: {sorted(named ^ listed)}"
ok(f"credits: the same {len(named)} projects in the panel and in CREDITS.md")
print("ALL OK")
