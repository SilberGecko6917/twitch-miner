"""Offline test: Discord cards. Real objects of the library in both log formats, limits, foreign text, sending."""
import json
from types import SimpleNamespace

import run
import alerts
import discord_card as dc
import miner_config as mc
import health
import images
import messages
import notify
from TwitchChannelPointsMiner.classes.Settings import Events, Settings
from TwitchChannelPointsMiner.classes.entities.Bet import FilterCondition, Condition
from TwitchChannelPointsMiner.classes.entities.Campaign import Campaign
from TwitchChannelPointsMiner.classes.entities.Drop import Drop
from TwitchChannelPointsMiner.classes.entities.EventPrediction import EventPrediction
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer
from TwitchChannelPointsMiner.logger import LoggerSettings

Settings.enable_analytics = False


def ok(text):
    print("OK", text)


def walk(node):
    if isinstance(node, list):
        for n in node:
            yield from walk(n)
    elif isinstance(node, dict):
        if "type" in node:
            yield node
        for n in node.values():
            yield from walk(n)


def words(card):
    return "\n".join(n["content"] for n in walk(card["components"]) if n["type"] == dc.TEXT)


def check(card):
    """The limits of Discord."""
    parts = list(walk(card["components"]))
    texts = [n["content"] for n in parts if n["type"] == dc.TEXT]
    assert len(parts) <= 40 and all(texts) and sum(map(len, texts)) <= 4000, card
    assert card["flags"] == 32768 and card["allowed_mentions"] == {"parse": []} and not {"content", "embeds"} & card.keys()
    for n in parts:
        if n["type"] == dc.SECTION:
            assert 1 <= len(n["components"]) <= 3 and n["accessory"]["media"]["url"].startswith("https://")
        if n["type"] == dc.BUTTON:
            assert len(n["label"]) <= 80 and n["url"].startswith("https://www.twitch.tv/")
    return card


PICTURE = "https://static-cdn.jtvnw.net/a.png"
info = {"avatar": PICTURE, "points": 12345, "title": "Ranked **bis** zum [Umfallen](https://bad.example) @everyone", "game": "Mistwood", "viewers": 1234, "streak": 7}
raw_drop = {"id": "d1", "name": "Sword (rare)", "benefitEdges": [{"benefit": {"name": "Iron Sword"}}], "requiredMinutesWatched": 120,
            "startAt": "2020-01-01T00:00:00Z", "endAt": "2099-01-01T00:00:00Z"}

for less in (False, True):
    Settings.logger = LoggerSettings(less=less)
    streamer = Streamer("some_channel", settings=run.streamer_settings(mc.DEFAULTS["defaults"]))
    streamer.channel_id, streamer.channel_points = "1", 12345
    bet = EventPrediction(streamer, "e1", "Win (this) one?", "2026-01-01T00:00:00Z", 60, "ACTIVE",
                          [{"id": i, "title": t, "color": c, "total_users": 5, "total_points": 900} for i, t, c in (("a", "Yes (sure)", "BLUE"), ("b", "No", "PINK"))])
    drop = Drop(raw_drop)
    drop.current_minutes_watched, drop.percentage_progress = 48, 40
    campaign = Campaign({"id": "c", "name": "Summer", "game": {"id": "7", "displayName": "Mistwood", "name": "Mistwood"}, "status": "ACTIVE", "startAt": raw_drop["startAt"],
                         "endAt": raw_drop["endAt"], "allow": {"channels": None}, "timeBasedDrops": []})
    place = f"Place 1.5k channel points on: {bet.bet.get_outcome(0)}"
    lines = [  # event, line, what has to be in there in German
        ("STREAMER_ONLINE", f"{streamer} is Online!", ["🔴 some\\_channel ist live", "Mistwood · 1.234 Zuschauer", "12.345 Punkte", "Streak: 7", r"\@everyone", r"\*\*bis\*\*", r"\[Umfallen\]"]),
        ("STREAMER_OFFLINE", f"{streamer} is Offline!", ["ist offline"]),
        ("GAIN_FOR_WATCH", f"+1450 → {streamer} - Reason: WATCH.", ["+1.450 Punkte bei some", "Fürs Zuschauen"]),
        ("GAIN_FOR_WATCH_STREAK", f"+450 --> {streamer} - Reason: WATCH_STREAK.", ["🔥 +450", "Für den Streak"]),
        ("BONUS_CLAIM", f"Claiming the bonus for {streamer}!", ["🎁 Bonus bei some"]),
        ("MOMENT_CLAIM", f"Claiming the moment for {streamer}!", ["🎬 Moment bei some"]),
        ("JOIN_RAID", f"Joining raid from {streamer} to other!", ["Raid zu other", "some\\_channel raidet"]),
        ("CHAT_MENTION", "someone at #some_channel wrote: hi @me\n# big", [r"someone erwähnt dich bei some\_channel", r"> hi \@me \# big"]),
        ("BET_START", f"Place the bet after: 12.5s for: {bet}", ["Wette geplant", "Win \\(this\\) one?", "in 12 Sekunden"]),
        ("BET_GENERAL", f"Going to complete bet for {bet}", None),
        ("BET_GENERAL", place, ["1,5k Punkte gesetzt", "Win \\(this\\) one?", "Yes \\(sure\\)", "bei some"]),
        ("BET_GENERAL", f"Going to complete bet for {bet}", None),
        ("BET_FILTERS", f"Skip betting for the event {bet}", None),
        ("BET_FILTERS", f"Skip settings {FilterCondition(by="total_users", where=Condition.GTE, value=10)}, current value is: 5.5", ["Wette ausgelassen", "5,5", "Win \\(this\\) one?"]),
        ("BET_FILTERS", f"{streamer} have only 50 channel points and the minimum for bet is: 2000", ["50 Punkte", "2.000"]),
        ("BET_FAILED", "Failed to place bet, error: NOT_ENOUGH", ["Wette fehlgeschlagen", "NOT\\_ENOUGH"]),
        ("BET_FAILED", "Oh no! The event is not active anymore! Current status: LOCKED", ["schon geschlossen"]),
        ("BET_GENERAL", "Bet won't be placed as the amount 5 is less than the minimum required 10", ["5 Punkten"]),
        *((f"BET_{kind}", f"{bet} - Decision: 0: Yes (sure) (BLUE) - Result: {kind}, x: {amount}", [text, "Win \\(this\\) one?", "**Yes \\(sure\\)**"])
          for kind, amount, text in (("WIN", "+1.5k", "gewonnen: +1,5k"), ("LOSE", "-300", "verloren: -300"), ("REFUND", "+0", "erstattet"))),
        ("DROP_CLAIM", f"Claim {drop}", ["Drop eingesammelt", "Sword \\(rare\\)", "Iron Sword"]),
        ("DROP_CLAIM", "Drop received: Sword (Mistwood)", ["Drop erhalten", "Sword"]),
        ("DROP_CLAIM", "Reward completed, pick it up on Twitch: Emote", ["Belohnung geschafft", "abholen"]),
        ("DROP_STATUS", "\n".join([f"{streamer} is streaming {streamer.stream}", f"Campaign: {campaign}", f"Drop: {drop}", drop.progress_bar()]),
         ["Drop-Fortschritt bei some", "Sword \\(rare\\)", "Summer", "▰▰▰▰▰▱▱▱▱▱▱▱ **40 %**", "48 von 120 Minuten"]),
    ]
    for prefix in ("", "[me_too] 🚀  "):
        for lang in ("de", "en"):
            cards = dc.Cards()
            for event, line, expected in lines:
                assert event in mc.EVENTS, event
                card = cards.card(prefix + line, Events[event], lang, lambda name: info if name == "some_channel" else {})
                assert (card is None) == (expected is None), (event, line)
                if card is None:
                    continue
                shown = words(check(card))
                assert "Streamer(" not in shown and "points)" not in shown and "EventPrediction" not in shown, shown
                assert lang == "en" or all(e in shown for e in expected), (expected, shown)
                if any("some" in e for e in expected):
                    assert PICTURE in json.dumps(card), event
assert {e for e, _, _ in lines} | {"GAIN_FOR_RAID", "GAIN_FOR_CLAIM"} >= {e for e in mc.EVENTS if not e.startswith("HEALTH")}
ok("every event has a card, in both log formats and languages, within the limits")

cards = dc.Cards()
cards.card(f"Going to complete bet for {bet}", "BET_GENERAL"), cards.card(f"Going to complete bet for {bet}", "BET_GENERAL")
assert "this" not in words(cards.card(place, "BET_GENERAL"))
ok("two bets at the same moment do not get each other's question")

for line in ("", "Something *new*\nsecond line", "x" * 5000, "\n".join("y" * 2000 for _ in range(50))):
    for event in ("BET_WIN", "DROP_STATUS", "STREAMER_ONLINE", "NEW_EVENT", None):
        if line:
            check(dc.Cards().card(line, event))
problem = dc.Cards().card("[me] 🩺  Health check: Watching has a problem. No minute since 12:00.", "HEALTH_PROBLEM")
assert problem["components"][0]["accent_color"] == dc.RED and "\nNo minute" in words(problem), words(problem)
assert dc.simple("Health check: Watching works again.", "HEALTH_OK")["components"][0]["accent_color"] == dc.GREEN
ok("unknown lines become a plain card, health checks are red or green")

for name in health.NAMES.values():
    assert f"check_{name}" in dc.TEXTS, name
for key, both in messages.TEXTS.items():
    if key.startswith("health_"):
        values = {k: "12" for k in ("minutes", "free", "error", "names", "services")}
        line = f"[me] Health check: Tasks has a problem. {both[1].format(**values)}"
        for lang, title in (("de", "Problem: Aufgaben im Hintergrund"), ("en", "Problem: Background tasks")):
            card = check(dc.Cards().card(line, "HEALTH_PROBLEM", lang))
            assert title in words(card) and dc.plain(messages.Message(key, **values).say(lang)) in words(card), words(card)
            assert card["components"][0]["accent_color"] == dc.RED
over = check(dc.Cards().card("Health check: Watching works again (problem lasted 7 min)", "HEALTH_OK", "de"))
assert "Wieder in Ordnung: Zuschauen" in words(over) and "7 min" in words(over) and over["components"][0]["accent_color"] == dc.GREEN
ok("health checks: every sentence in both languages")

# --- Sending ---------------------------------------------------------------
sent, status = [], [204]


class Reply:
    def __init__(self, code):
        self.status_code = code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise dc.requests.HTTPError("https://d/SECRET")


def post(url, **kw):
    sent.append((url, kw))
    return Reply(status.pop(0) if len(status) > 1 else status[0])


dc.requests.post = post
images.FOLDER.mkdir(parents=True, exist_ok=True)
mc.write_json(str(images.INDEX), {"some_channel": {"url": PICTURE, "next": 0}, "evil": {"url": "http://10.0.0.1/x", "next": 0}})
streamer.is_online, streamer.stream.title, streamer.stream.game, streamer.stream.viewers_count = True, "Hello", {"name": "Mistwood"}, 5
appearance = {"language": "de", "name": "Geckos Miner"}
run.state.miner = SimpleNamespace(streamers=[streamer])
run.state.applier = SimpleNamespace(active={"appearance": appearance})
alerts.start(run)
service = run.notifier("discord", {"enabled": True, "webhook_api": "https://d/SECRET?thread_id=1", "events": ["STREAMER_ONLINE"]})
service.send(f"{streamer} is Online!", Events.STREAMER_ONLINE)
(url, kw), = sent
assert url.endswith("?thread_id=1") and kw["params"] == {"with_components": "true"} and kw["timeout"] == 20
assert "ist live" in words(kw["json"]) and "Hello" in words(kw["json"]) and PICTURE in json.dumps(kw["json"])
sent.clear()
settings = {"appearance": appearance, "notifications": {"discord": {"enabled": True, "webhook_api": "https://d/SECRET", "events": ["HEALTH_PROBLEM"]}}}
Reply.ok = True
assert notify.send_alert(f"Health check: Miner has a problem. {messages.Message('health_offline', minutes=6)}", "HEALTH_PROBLEM", settings) == []
assert "seit 6 Minuten" in words(sent[0][1]["json"]), "the panel sends the same card"
two = run.notifier("discord", {"enabled": True, "webhook_api": "https://d/SECRET", "events": ["BET_GENERAL"]})
sent.clear()
two.send(f"Skip betting for the event {bet}", Events.BET_FILTERS)
two.send(place, Events.BET_GENERAL)
assert len(sent) == 1 and "this" in words(sent[0][1]["json"]), "a card needs the line before, even if nobody wants that one"
sent.clear()
service.send(f"{streamer} is Online!", Events.STREAMER_ONLINE)
assert kw["json"]["username"] == "Geckos Miner" and kw["json"]["avatar_url"].endswith("/docs/images/logo.png")
appearance["language"] = "auto"
service.send(f"{streamer} is Online!", Events.STREAMER_ONLINE)
assert "is live" in words(sent[-1][1]["json"])
service.send(f"{streamer} is Offline!", Events.STREAMER_OFFLINE)  # not subscribed
assert len(sent) == 2 and alerts.lookup("evil")["avatar"] is None
sent.clear()
status[:] = [400, 204]
service.send(f"{streamer} is Online!", Events.STREAMER_ONLINE)
assert len(sent) == 2 and sent[1][1]["json"]["content"] == f"{streamer} is Online!" and "flags" not in sent[1][1]["json"]
status[:] = [404]
try:
    alerts.discord(service, f"{streamer} is Online!", Events.STREAMER_ONLINE)
    raise AssertionError("a deleted webhook went unnoticed")
except dc.requests.HTTPError:
    pass
ok("sending: language of the panel, plain text if Discord refuses the card, a deleted webhook is an error")

assert [dc.sender(n)["username"] for n in ("My Discord bot", "here", "Kumpel")] == [dc.NAME, dc.NAME, "Kumpel"]
status[:] = [200]
sent.clear()
run.notifier("pushover", {"enabled": True, "userkey": "u", "token": "t", "priority": 0, "sound": "x", "events": ["BET_WIN"]}).send("Won", Events.BET_WIN)
run.notifier("gotify", {"enabled": True, "endpoint": "https://g", "priority": 0, "events": ["BET_WIN"]}).send("Won", Events.BET_WIN)
settings["appearance"]["name"] = "Geckos Miner"
for name, values in mc.DEFAULTS["notifications"].items():
    if name in ("discord", "pushover", "gotify"):
        assert notify.send_test(name, {**values, "webhook_api": "https://d", "endpoint": "https://g"}, "de", "Geckos Miner") is None
names = [kw.get("json", {}).get("username") or kw["data"]["title"] for _, kw in sent]
assert names == ["Geckos Miner"] * 5, names
ok("the name of the panel is the sender with Discord, Pushover and Gotify")
