"""Discord messages as cards (Components V2) instead of plain log lines.

card() reads a line of the miner and builds the message from it, deliver() sends it. Lines it does not
know become a plain card with the original text, so nothing gets lost. Both containers use this file:
the miner for its alerts (alerts.py), the panel for the test message and its own alerts (notify.py).
"""
import re

import requests

from messages import recognize

NAME = "Twitch Miner"
# The logo as in webui/static/icon.svg. Discord loads it from the public repository
PICTURE = "https://raw.githubusercontent.com/SilberGecko6917/twitch-miner/main/docs/images/logo.png"
COMPONENTS_V2 = 1 << 15
CONTAINER, SECTION, TEXT, THUMBNAIL, SEPARATOR, ROW, BUTTON, LINK = 17, 9, 10, 11, 14, 1, 2, 5
TWITCH, GREEN, RED, ORANGE, BLUE, GRAY = 0x9146FF, 0x3BA55D, 0xED4245, 0xF5A623, 0x45C1FF, 0x80848E
BAR = 12  # segments of the progress bar
WEEKLY_DROPS = 8  # how many the weekly report names

TEXTS = {
    "online": ("🔴 {channel} ist live", "🔴 {channel} is live"),
    "offline": ("💤 {channel} ist offline", "💤 {channel} is offline"),
    "viewers": ("{count} Zuschauer", "{count} viewers"),
    "balance": ("Guthaben: {points} Punkte", "Balance: {points} points"),
    "streak": ("Streak: {count}", "Streak: {count}"),
    "watch": ("Zum Stream", "Open the stream"),
    "gain": ("🚀 +{amount} Punkte bei {channel}", "🚀 +{amount} points on {channel}"),
    "gain_streak": ("🔥 +{amount} Punkte bei {channel}", "🔥 +{amount} points on {channel}"),
    "WATCH": ("Fürs Zuschauen", "For watching"),
    "CLAIM": ("Aus dem Bonus", "From the bonus"),
    "WATCH_STREAK": ("Für den Streak", "For the streak"),
    "RAID": ("Für den Raid", "For the raid"),
    "bonus": ("🎁 Bonus bei {channel}", "🎁 Bonus on {channel}"),
    "bonus_text": ("Wird gerade eingesammelt.", "Being collected right now."),
    "moment": ("🎬 Moment bei {channel}", "🎬 Moment on {channel}"),
    "raid": ("🎭 Raid zu {target}", "🎭 Raid to {target}"),
    "raid_text": ("{channel} raidet, der Miner macht mit.", "{channel} is raiding, the miner joins in."),
    "bet_planned": ("⏰ Wette geplant bei {channel}", "⏰ Bet planned on {channel}"),
    "bet_delay": ("Einsatz in {seconds} Sekunden", "Placing it in {seconds} seconds"),
    "bet_placed": ("🍀 {points} Punkte gesetzt", "🍀 {points} points staked"),
    "bet_skipped": ("📌 Wette ausgelassen", "📌 Bet skipped"),
    "bet_filter": ("Der Filter passt nicht, der Wert ist {value}.", "The filter does not match, the value is {value}."),
    "bet_poor": ("{points} Punkte sind weniger als das Mindestguthaben von {minimum}.",
                 "{points} points are below the minimum balance of {minimum}."),
    "bet_small": ("Der Einsatz von {points} Punkten liegt unter dem Minimum von 10.",
                  "The stake of {points} points is below the minimum of 10."),
    "bet_failed": ("⚠️ Wette fehlgeschlagen", "⚠️ Bet failed"),
    "bet_closed": ("Die Wette war schon geschlossen.", "The bet was already closed."),
    "bet_refused": ("Twitch meldet: {error}", "Twitch says: {error}"),
    "WIN": ("🏆 Wette gewonnen: {amount} Punkte", "🏆 Bet won: {amount} points"),
    "LOSE": ("💸 Wette verloren: {amount} Punkte", "💸 Bet lost: {amount} points"),
    "REFUND": ("↩️ Wette erstattet", "↩️ Bet refunded"),
    "at": ("bei {channel}", "on {channel}"),
    "staked_on": ("Gesetzt auf: **{choice}**", "Staked on: **{choice}**"),
    "drop": ("📦 Drop eingesammelt", "📦 Drop collected"),
    "drop_received": ("📦 Drop erhalten", "📦 Drop received"),
    "reward": ("🎉 Belohnung geschafft", "🎉 Reward completed"),
    "reward_text": ("Du musst sie noch auf Twitch abholen.", "You still have to pick it up on Twitch."),
    "inventory": ("Zum Inventar", "Open the inventory"),
    "progress": ("⏳ Drop-Fortschritt bei {channel}", "⏳ Drop progress on {channel}"),
    "minutes": ("{done} von {required} Minuten", "{done} of {required} minutes"),
    "mention": ("💬 {who} erwähnt dich bei {channel}", "💬 {who} mentions you on {channel}"),
    "health_problem": ("🩺 Problem: {check}", "🩺 Problem: {check}"),
    "health_over": ("✅ Wieder in Ordnung: {check}", "✅ Working again: {check}"),
    "health_lasted": ("Das Problem hat {minutes} min gedauert.", "The problem lasted {minutes} min."),
    "week": ("📊 Deine Woche vom {first} bis {last}", "📊 Your week from {first} to {last}"),
    "week_total": ("**{amount} Punkte** gesammelt", "**{amount} points** collected"),
    "week_more": ("{percent} % mehr als in der Woche davor", "{percent}% more than the week before"),
    "week_less": ("{percent} % weniger als in der Woche davor", "{percent}% less than the week before"),
    "week_same": ("Etwa so viel wie in der Woche davor", "About as much as the week before"),
    "week_watch": ("👀 Zuschauen: {amount}", "👀 Watching: {amount}"),
    "week_claim": ("🎁 Bonus: {amount}", "🎁 Bonus: {amount}"),
    "week_streak": ("🔥 Streaks: {amount} ({count}×)", "🔥 Streaks: {amount} ({count}×)"),
    "week_raid": ("🎭 Raids: {amount} ({count}×)", "🎭 Raids: {amount} ({count}×)"),
    "week_bets": ("🍀 Wetten: {amount}", "🍀 Bets: {amount}"),
    "week_top": ("**Die meisten Punkte kamen von**", "**Most points came from**"),
    "week_drops": ("**📦 Drops und Belohnungen: {count}**", "**📦 Drops and rewards: {count}**"),
    "week_rest": ("und {count} weitere", "and {count} more"),
    "week_since": ("Gezählt wird erst seit dem {day}", "Counting only started on {day}"),
    # The checks, named in the log as in health.NAMES and here as in the panel
    "check_Miner": ("Miner", "Miner"),
    "check_Login": ("Twitch-Anmeldung", "Twitch sign-in"),
    "check_Connection": ("Live-Verbindung", "Live connection"),
    "check_Twitch": ("Antworten von Twitch", "Answers from Twitch"),
    "check_Watching": ("Zuschauen", "Watching"),
    "check_Points": ("Punkte", "Points"),
    "check_Drops": ("Drops", "Drops"),
    "check_Alerts": ("Meldungen", "Alerts"),
    "check_Storage": ("Speicherplatz", "Disk space"),
    "check_Tasks": ("Aufgaben im Hintergrund", "Background tasks"),
}
REASONS = ("WATCH", "CLAIM", "WATCH_STREAK", "RAID")

# The miner writes its objects in a long or a short form ("less" in the logger settings)
CHANNEL = [re.compile(r"username=(\w+), channel_id=[^,]*, channel_points=([^)]*)\)"),
           re.compile(r"(\w+) \((-?[\d.]+[kMBT]?) points\)")]
BET = [re.compile(r"EventPrediction\(event_id=[^,]*, streamer=Streamer\([^)]*\), title=(.*?)\)(?: - Decision: .*)?$", re.S),
       re.compile(r"EventPrediction: \w+ \([^)]*\) - (.*?)(?: - Decision: .*)?$", re.S)]
RESULT = re.compile(r" - Decision: \w+: (.*) \(\w+\) - Result: (WIN|LOSE|REFUND), \w+: (\S+)$", re.S)
CLAIMED = [re.compile(r"^Claim Drop\(id=.*?, name=(.*?), benefit=(.*?), minutes_required=", re.S),
           re.compile(r"^Claim (.*?) \(((?:[^()]|\([^()]*\))*)\) \d+/\d+ \([\d.]+%\)$", re.S)]
DROP = [re.compile(r"^Drop: Drop\(id=.*?, name=(.*?), benefit=(.*?), minutes_required=", re.M),
        re.compile(r"^Drop: (.*?) \(((?:[^()]|\([^()]*\))*)\) \d+/\d+ \([\d.]+%\)$", re.M)]
CAMPAIGN = [re.compile(r"^Campaign: Campaign\(id=.*?, name=(.*?), game=", re.M), re.compile(r"^Campaign: (.*?), Game: ", re.M)]
PROGRESS = re.compile(r"([\d.]+)% \[(\d+)/(\d+)\]\s*$")


def first(patterns, text):
    return next((m for p in patterns if (m := p.search(text))), None)


def plain(value, limit=300):
    """Foreign text in one line, without any effect as Markdown. Anybody can choose a stream title."""
    text = " ".join(str(value).split())
    text = text if len(text) <= limit else text[:limit - 1] + "…"
    return re.sub(r"([\\`*_~|<>\[\]()#@:-])", r"\\\1", text)


def number(value, lang):
    """1234 -> 1.234 or 1,234, and "+1.5k" -> "+1,5k" in German."""
    if isinstance(value, int):
        text = f"{value:,}"
        return text.replace(",", ".") if lang == "de" else text
    return str(value).replace(".", ",") if lang == "de" else str(value)


def text(content):
    return {"type": TEXT, "content": content}


def build(title, lines=(), footer=(), color=TWITCH, picture=None, link=None):
    """The message for Discord. title, lines and footer are finished Markdown, link is (label, address)."""
    body = [text(f"### {title}")]
    if any(lines):
        body.append(text("\n".join(line for line in lines if line)))
    if any(footer):
        body.append(text("-# " + "  •  ".join(part for part in footer if part)))
    if picture:
        body = [{"type": SECTION, "components": body, "accessory": {"type": THUMBNAIL, "media": {"url": picture}}}]
    if link:
        body.append({"type": ROW, "components": [{"type": BUTTON, "style": LINK, "label": link[0], "url": link[1]}]})
    return {"flags": COMPONENTS_V2, "allowed_mentions": {"parse": []},
            "components": [{"type": CONTAINER, "accent_color": color, "components": body}]}


def simple(message, event=None):
    """A card with the text as it is: the first line is the title. Used for everything without its own layout."""
    title, _, rest = message.strip().partition("\n")
    color = TWITCH
    if str(event).startswith("HEALTH_"):
        color = GREEN if str(event).endswith("_OK") else RED
        if not rest:  # "Health check: Watching has a problem. The reason."
            title, _, rest = title.partition(". ")
    return build(plain(title), [plain(line) for line in rest.splitlines()[:5] if line.strip()], color=color)


def words(card):
    """The texts of a card, for the case that Discord does not accept it."""
    return "\n".join(part["content"] for part in card["components"][0]["components"] if part["type"] == TEXT)


def weekly(report, lang="en"):
    """The weekly report, see weekly.collect for what is in it."""
    def say(key, **values):
        return TEXTS[key][lang != "de"].format(**values)

    def day(date):
        return f"{date.day}.{date.month}." if lang == "de" else f"{date:%b} {date.day}"

    total, before, sums = report["total"], report["before"], report["sums"]
    compared = None
    if before:
        percent = round((total - before) / before * 100)
        compared = say("week_more" if percent > 0 else "week_less" if percent < 0 else "week_same", percent=number(abs(percent), lang))
    card = build(say("week", first=day(report["from"]), last=day(report["to"])),
                 [say("week_total", amount=number(total, lang)), compared])
    parts = [[say(f"week_{kind}", amount=number(sums[kind][0], lang), count=number(sums[kind][1], lang))
              for kind in ("watch", "claim", "streak", "raid", "bets") if sums.get(kind, (0, 0))[0]]]
    if report["top"]:
        parts.append([say("week_top"), *(f"{i}. {plain(name)}: {number(amount, lang)}" for i, (name, amount) in enumerate(report["top"], 1))])
    drops = report["drops"]
    if drops:
        parts.append([say("week_drops", count=len(drops)),
                      *(f"- {plain(name, 100)}" + (f" ({plain(origin, 100)})" if origin else "") for name, origin in drops[:WEEKLY_DROPS]),
                      say("week_rest", count=len(drops) - WEEKLY_DROPS) if len(drops) > WEEKLY_DROPS else None])
    if report["since"]:
        parts.append(["-# " + say("week_since", day=day(report["since"]))])
    for lines in parts:
        if lines:
            card["components"][0]["components"] += [{"type": SEPARATOR}, text("\n".join(line for line in lines if line))]
    return card


class Cards:
    """Turns the lines of the miner into cards. Expects all of them, in their order."""

    def __init__(self):
        self.bet = None  # (channel, question): the line after "Going to complete bet" does not repeat them

    def card(self, message, event, lang="en", lookup=lambda name: {}):
        """None: this line needs no message of its own, the next one says it all.

        lookup(channel) knows more than the line: avatar, points, title, game, viewers, streak. All optional.
        """
        # "[account] 🚀  +10 ..." -> "+10 ..."
        line = re.sub(r"^[^\w+|]+", "", re.sub(r"^\[\w+\] ", "", message)).strip()
        event = str(event)

        def say(key, **values):
            return TEXTS[key][lang != "de"].format(**values)

        def about(name):
            info = lookup(name) or {}
            return info, {"picture": info.get("avatar")}

        def stream(name):
            return say("watch"), f"https://www.twitch.tv/{name}"

        found = first(CHANNEL, line)
        name = found and found[1]
        question = first(BET, line) if name and "EventPrediction" in line else None
        info, look = about(name) if name else ({}, {})
        points = info.get("points")
        balance = say("balance", points=number(points if points is not None else found[2], lang)) if name else None
        channel = name and plain(name)

        if event == "STREAMER_ONLINE" and name:
            now = " · ".join(x for x in (plain(info["game"]) if info.get("game") else None,
                                         say("viewers", count=number(info["viewers"], lang)) if info.get("viewers") else None) if x)
            return build(say("online", channel=channel), [f"**{plain(info['title'])}**" if info.get("title") else None, now],
                         [balance, say("streak", count=info["streak"]) if info.get("streak") else None], link=stream(name), **look)
        if event == "STREAMER_OFFLINE" and name:
            return build(say("offline", channel=channel), footer=[balance], color=GRAY, **look)
        gain = re.match(r"\+(\d+) .*Reason: (\w+)\.$", line, re.S)
        if gain and name:
            streak = gain[2] == "WATCH_STREAK"
            return build(say("gain_streak" if streak else "gain", amount=number(int(gain[1]), lang), channel=channel),
                         [say(gain[2]) if gain[2] in REASONS else plain(gain[2])], [balance], ORANGE if streak else BLUE, **look)
        if event == "BONUS_CLAIM" and name:
            return build(say("bonus", channel=channel), [say("bonus_text")], [balance], BLUE, **look)
        if event == "MOMENT_CLAIM" and name:
            return build(say("moment", channel=channel), [say("bonus_text")], color=BLUE, **look)
        raid = re.match(r"Joining raid from .* to (\w+)!$", line)
        if raid and name:
            return build(say("raid", target=plain(raid[1])), [say("raid_text", channel=channel)], color=ORANGE, link=stream(raid[1]), **look)
        if event == "CHAT_MENTION":
            chat = re.match(r"(\S+) at #?(\w+) wrote: (.*)$", line, re.S)
            if chat:
                return build(say("mention", who=plain(chat[1]), channel=plain(chat[2])), [f"> {plain(chat[3], 500)}"],
                             link=stream(chat[2]), **about(chat[2])[1])
        if event.startswith("DROP_"):
            made = self._drop(line, say, lang, channel, look)
        elif event.startswith("BET_"):
            made = self._bet(line, say, lang, (name, question[1]) if question else None, about)
        elif event.startswith("HEALTH_"):
            made = self._health(line, say, lang)
        else:
            made = False
        return simple(line, event) if made is False else made

    @staticmethod
    def _drop(line, say, lang, channel, look):
        inventory = say("inventory"), "https://www.twitch.tv/drops/inventory"
        claimed = first(CLAIMED, line)
        if claimed:
            return build(say("drop"), [f"**{plain(claimed[1])}**", plain(claimed[2]) if claimed[2] != claimed[1] else None],
                         color=GREEN, link=inventory)
        other = re.match(r"(Drop received|Reward completed, pick it up on Twitch): (.*)$", line, re.S)
        if other:
            open_ = other[1] != "Drop received"
            return build(say("reward" if open_ else "drop_received"), [f"**{plain(other[2])}**", say("reward_text") if open_ else None],
                         color=GREEN, link=inventory)
        progress, drop, campaign = PROGRESS.search(line), first(DROP, line), first(CAMPAIGN, line)
        if not (progress and drop and channel):
            return False
        percent = min(100.0, float(progress[1]))
        done = round(percent / 100 * BAR)
        return build(say("progress", channel=channel),
                     [f"**{plain(drop[1])}**", plain(campaign[1]) if campaign else None,
                      f"{'▰' * done}{'▱' * (BAR - done)} **{number(f'{percent:g}', lang)}{' %' if lang == 'de' else '%'}**"],
                     [say("minutes", done=progress[2], required=progress[3])], **look)

    @staticmethod
    def _health(line, say, lang):
        found = re.match(r"Health check: (\w+) (?:has a problem\. (.+)|works again \(problem lasted (\d+) min\))$", line, re.S)
        if not found or f"check_{found[1]}" not in TEXTS:
            return False
        check = say(f"check_{found[1]}")
        if found[3]:
            return build(say("health_over", check=check), [say("health_lasted", minutes=found[3])], color=GREEN)
        reason = recognize(found[2], "health_")
        return build(say("health_problem", check=check), [plain(reason.say(lang) if reason else found[2])], color=RED)

    def _bet(self, line, say, lang, bet, about):
        if line.startswith("Going to complete bet"):
            # Two at the same moment: better no question than the wrong one
            self.bet = None if self.bet else bet
            return None
        if line.startswith("Skip betting"):
            self.bet = bet
            return None

        def made(title, lines=(), color=TWITCH, bet=bet):
            look = about(bet[0])[1] if bet else {}
            return build(title, [f"**{plain(bet[1])}**" if bet else None, *lines], [say("at", channel=plain(bet[0])) if bet else None],
                         color, **look)

        result = RESULT.search(line)
        if result and bet:
            return made(say(result[2], amount=number(result[3], lang)), [say("staked_on", choice=plain(result[1]))],
                        {"WIN": GREEN, "LOSE": RED, "REFUND": GRAY}[result[2]])
        planned = re.match(r"Place the bet after: ([\d.]+)s", line)
        if planned and bet:
            return build(say("bet_planned", channel=plain(bet[0])), [f"**{plain(bet[1])}**"],
                         [say("bet_delay", seconds=round(float(planned[1])))], **about(bet[0])[1])
        poor = re.search(r"have only (\d+) channel points and the minimum for bet is: (\d+)", line)
        if poor:
            found = first(CHANNEL, line)
            return build(say("bet_skipped"), [say("bet_poor", points=number(int(poor[1]), lang), minimum=number(int(poor[2]), lang))],
                         [say("at", channel=plain(found[1])) if found else None], GRAY, **(about(found[1])[1] if found else {}))
        refused = re.match(r"Failed to place bet, error: (.*)$", line, re.S)
        if refused:
            return made(say("bet_failed"), [say("bet_refused", error=plain(refused[1]))], RED)

        # What follows right after "Going to complete bet" or "Skip betting"
        before, self.bet = self.bet, None
        placed = re.match(r"Place (\S+) channel points on: (.*?) \(\w+\), Points", line, re.S)
        if placed:
            return made(say("bet_placed", points=number(placed[1], lang)), [say("staked_on", choice=plain(placed[2]))], bet=before)
        skipped = re.match(r"Skip settings .*current value is: (\S+)$", line, re.S)
        if skipped:
            return made(say("bet_skipped"), [say("bet_filter", value=number(skipped[1], lang))], GRAY, before)
        small = re.match(r"Bet won't be placed as the amount (\S+) is less", line)
        if small:
            return made(say("bet_skipped"), [say("bet_small", points=number(small[1], lang))], GRAY, before)
        if "The event is not active anymore" in line:
            return made(say("bet_failed"), [say("bet_closed")], RED, before)
        return False


def sender(name):
    """Name and picture above the message. Discord refuses some names, then it is the usual one."""
    refused = re.search("discord|clyde", name, re.I) or name.strip().lower() in ("everyone", "here")
    return {"username": NAME if refused else name, "avatar_url": PICTURE}


def deliver(url, message, original, name=NAME, timeout=20):
    """Sends a card. If Discord does not accept it, the original text goes out the old way."""
    response = requests.post(url, params={"with_components": "true"}, json={**sender(name), **message}, timeout=timeout)
    if response.status_code == 400:
        response = requests.post(url, json={**sender(name), "allowed_mentions": {"parse": []},
                                            "content": original[:2000]}, timeout=timeout)
    return response
