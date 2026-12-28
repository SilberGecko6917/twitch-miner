# -*- coding: utf-8 -*-
"""
Drops status: writes config/runtime/drops.json for the page "Drops" in the panel.

- active: drops to be had by watching on the followed live channels right now. The drops filter already knows.
- available: rewards (reward campaigns) that only need watch time and are not completed yet, plus the campaigns
  the drop hunter found for the games you chose. What the hunter does about each of them is in "hunt",
  whether it can still be earned and what is in the way in "check" (drop_check.py).
- earned: received drops and completed rewards from the inventory. Completed only means that you watched long
  enough. You pick up the code on Twitch yourself, and Twitch does not tell whether you already did.
Rewards and inventory are loaded every REFRESH seconds at most. How far a drop is that is being watched comes
from its running session, for rewards from quests.py: the same numbers the pages on Twitch show. They are asked
for before every write.
New finds are reported once. If Twitch is down, the last status stays.

Started in run.py.
"""
import copy
import json
import logging
import re
import textwrap
import threading
import time

import drop_check
import drops_filter
import images
import miner_config as mc
import quests
from TwitchChannelPointsMiner.classes.Settings import Events
from TwitchChannelPointsMiner.classes.Twitch import Twitch
from TwitchChannelPointsMiner.constants import GQLOperations

REFRESH = 5 * 60
WRITE = 30
LIMIT = 60
MANY = 5  # this many new ones at once are not a find, but an existing stock that was loaded late
PICK_UP = "https://www.twitch.tv/drops/inventory"
# "Watch 15 minutes of /channelname to earn ...", but neither and/or nor addresses and paths
CHANNEL = re.compile(r"(?<![\w/.:\-])/([a-z0-9_]{3,25})(?![\w/]|\.\w)", re.I)
NOT_A_CHANNEL = {"drops", "directory", "downloads", "inventory", "settings", "turbo"}
# "... in the following Categories: A, B, C" or "Participating categories include: A, B, C"
CATEGORIES = re.compile(r"categor(?:y|ies)(?:\s+include)?\s*:\s*([^\n]+)", re.I)
# "Buy a sub to earn a Great Ball": the watch time only counts once the subscription is there. The name follows directly,
# because one summary can describe several rewards
PAID = r"\b(?:buy|purchase|gift)\b[^.\n]{0,60}?\bsub\w*[^.\n]{0,60}?\bto (?:earn|get|receive|unlock) (?:an? |the )?%s\b"
# Evolving badges: the time only counts for the badge you have selected on Twitch
CHOOSE = re.compile(r"\b(?:equip\w*|evolv\w*|evolutions?)\b", re.I)
WARN = 6 * 3600  # seconds between two warnings that Twitch refuses the request for the session
TRACE = 1_000_000  # bytes, after that the trace starts over and the old one is kept once
# What twitch.tv itself asks for the progress of the drop on the channel you are watching
SESSION = {"operationName": "DropCurrentSessionContext", "extensions": {"persistedQuery": {
    "version": 1, "sha256Hash": "4d06b702d25d652afb9ef835d2a550031f1cf762b193523a92166f40ea3d142b"}}}
CLAIMED = 3600  # how long after claiming by the miner a new drop counts as already reported

logger = logging.getLogger("TwitchChannelPointsMiner.drops_status")

_claimed = {}  # name -> when the miner claimed it itself and already said so
_claim_drop = Twitch.claim_drop


def claim_drop(self, drop):
    success = _claim_drop(self, drop)
    if success and (drop.drop_instance_id, logging.INFO) in self.drops_reported:
        for name in (drop.name, *drop.benefit.split(", ")):
            _claimed[name.casefold()] = time.time()
    return success


Twitch.claim_drop = claim_drop


def _unix(text):
    try:
        return round(drops_filter.parse_time(text).timestamp())
    except (TypeError, ValueError, AttributeError):
        return None


def _game(entry):
    return (entry.get("game") or {}).get("displayName") or None


def _picture(url):
    return url if isinstance(url, str) else None


def _reward_picture(campaign, reward):
    return _picture((reward.get("thumbnailImage") or {}).get("image1xURL") or (campaign.get("image") or {}).get("image1xURL"))


def _address(url):
    """Where to pick up a reward. https only, otherwise the page where everything is listed."""
    return url if isinstance(url, str) and re.match(r"https://[^\s/]", url) else PICK_UP


def channels_in(text):
    names = [n.lower() for n in CHANNEL.findall(text or "")]
    return [n for n in dict.fromkeys(names) if n not in NOT_A_CHANNEL]


def categories_in(text):
    """The list after "Categories:". A comma only separates if a space follows (Warhammer 40,000)."""
    found = CATEGORIES.search(text or "")
    names = re.split(r",\s+|\s*;\s*", found[1]) if found else []
    names = [re.sub(r"^and\s+", "", n.strip()).strip(" .") for n in names]
    return [n for n in dict.fromkeys(names) if n]


def needs_sub(text, reward):
    """Does the description say that this reward takes a subscription first? The goals Twitch names leave that out."""
    return bool(reward and re.search(PAID % re.escape(reward), text or "", re.I))


def offers(campaigns):
    """Running rewards that only need watch time."""
    rows, now = [], time.time()
    for c in campaigns:
        goal = (c or {}).get("unlockRequirements") or {}
        if not (goal.get("minuteWatchedGoal") or 0) > 0 or goal.get("subsGoal"):
            continue
        start, end = _unix(c.get("startsAt")), _unix(c.get("endsAt"))
        if start and start > now or end and end <= now:
            continue
        summary = c.get("summary") or ""
        categories = [_game(c)] if _game(c) else categories_in(f"{summary}\n{c.get('instructions') or ''}")
        for r in c.get("rewards") or [{}]:
            rows.append({
                "id": c.get("id"), "picture": _reward_picture(c, r), "campaign": c.get("name") or "Campaign",
                "reward": r.get("name") or c.get("name") or "Reward", "game": _game(c), "categories": categories,
                "required": goal["minuteWatchedGoal"], "ends_at": end, "channels": channels_in(summary),
                "paid": needs_sub(f"{summary}\n{c.get('instructions') or ''}", r.get("name")),
                "choose": bool(CHOOSE.search(f"{summary}\n{c.get('instructions') or ''}")),
                "text": textwrap.shorten(summary, 300, placeholder=" …"),
            })
    return rows


def from_inventory(inventory):
    """Turns the inventory into a list per kind. None means that Twitch sent nothing about it."""
    drops, campaigns = inventory.get("gameEventDrops"), inventory.get("completedRewardCampaigns")
    if drops is not None:
        drops = [{"key": f"drop:{d.get('id')}", "name": d.get("name") or "Drop", "campaign": None, "game": _game(d),
                  "at": _unix(d.get("lastAwardedAt")), "kind": "drop", "claimed": True, "ends_at": None, "url": None,
                  "picture": _picture(d.get("imageURL"))}
                 for d in drops if d]
        for d in drops:
            d["sort"] = d["at"] or 0
    if campaigns is not None:
        campaigns = [{"key": f"reward:{c.get('id')}:{r.get('id') or r.get('name')}", "name": r.get("name") or c.get("name") or "Reward",
                      "campaign": c.get("name"), "game": _game(c), "at": None, "kind": "reward", "claimed": None,
                      "ends_at": _unix(r.get("earnableUntil")), "url": _address(r.get("redemptionURL")),
                      "picture": _reward_picture(c, r), "campaign_id": c.get("id"),
                      # Twitch does not say when it was completed. The start of the campaign is good enough for sorting
                      "sort": _unix(c.get("startsAt")) or 0}
                     for c in campaigns if c for r in c.get("rewards") or [{}]]
    return {"drop": drops, "reward": campaigns}


def progress(inventory):
    """Drop id -> watched minutes, in case the inventory names running campaigns (mostly it does not)."""
    return {d["id"]: (d.get("self") or {}).get("currentMinutesWatched") or 0
            for c in inventory.get("dropCampaignsInProgress") or [] for d in c.get("timeBasedDrops") or [] if d.get("id")}


def _translated(entry):
    """An entry as it was written until December 2026, with today's names."""
    names = {"bild": "picture", "aktion": "campaign_id"}
    entry = {"ends_at": None, "categories": [entry["game"]] if entry.get("game") else [],
             **{names.get(k, k): v for k, v in entry.items()}}
    if entry.get("kind") == "belohnung":
        entry.update(kind="reward", key=entry["key"].replace("belohnung:", "reward:", 1))
    return entry


class DropsStatus:
    def __init__(self, run):
        self.run, self.file, self.lock = run, run.RUNTIME / "drops.json", threading.RLock()
        data = mc.read_json(str(self.file), {})
        data = data if isinstance(data, dict) else {}
        stock = data.get("stock", data.get("bestand"))
        self.updated = data.get("updated")
        self.stock = [_translated(e) for e in stock or []]  # like earned, plus key, sort and the real image address
        self.offers = [_translated(e) for e in data.get("offers", data.get("angebot")) or []]  # like available
        self.known = {e["key"]: e["at"] for e in self.stock} if stock is not None else None
        self.hunter = None  # set by drop_hunter.py
        self.written = None
        self.warned = 0

    def load_inventory(self, twitch):
        """Asks for the inventory. False if Twitch sends nothing usable."""
        response = twitch.post_gql_request(copy.deepcopy(GQLOperations.Inventory))
        inventory = (((response or {}).get("data") or {}).get("currentUser") or {}).get("inventory")
        if not inventory:
            return False
        with self.lock:
            drops_filter.set_progress(progress(inventory))
            current = []
            for kind, rows in from_inventory(inventory).items():
                old = [e for e in self.stock if e["kind"] == kind]
                current += old if rows is None else rows
                if rows is not None:
                    self.report(rows, bool(old))
            self.known = {**(self.known or {}), **{e["key"]: e["at"] for e in current}}
            self.stock = sorted(current, key=lambda e: e["sort"], reverse=True)
            self.updated = time.time()
        return True

    def load_offers(self, twitch):
        """Asks which rewards there are right now. dropCampaigns is always empty there for this login."""
        response = twitch.post_gql_request(copy.deepcopy(GQLOperations.ViewerDropsDashboard))
        campaigns = ((response or {}).get("data") or {}).get("rewardCampaignsAvailableToUser")
        if campaigns is not None:
            self.offers = offers(campaigns)

    def load_sessions(self, miner):
        """Asks how far the drops are that are being watched right now. Without an answer the last number stays."""
        names = {s["name"] for s in self.run.state.data.get("slots", [])}
        hunted, target = (self.hunter.streamer, self.hunter.target) if self.hunter else (None, None)
        watched = [s for s in list(miner.streamers) if s.username in names and (drops_filter.running(s) or s.guest or s is hunted)]
        if watched:
            quests.load_account(miner.twitch)
        for s in watched:
            if s is hunted and target and not quests.current(target["id"], target["campaign"], target["reward"], drops_filter.game_names(s.stream.game)):
                quests.load_channel(miner.twitch, s.channel_id)
            response = miner.twitch.post_gql_request(
                {**copy.deepcopy(SESSION), "variables": {"channelID": str(s.channel_id), "channelLogin": ""}}) or {}
            session = ((response.get("data") or {}).get("currentUser") or {}).get("dropCurrentSession") or {}
            if session.get("dropID") and session.get("currentMinutesWatched") is not None:
                drops_filter.set_session(session["dropID"], session["currentMinutesWatched"], session.get("requiredMinutesWatched"))
            elif response.get("errors") and time.time() - self.warned > WARN:
                self.warned = time.time()
                logger.warning(f"Drops status: Twitch refuses the request for the progress ({str(response['errors'])[:200]})")
            self.trace(miner, s, session, bool(response.get("errors")))

    def trace(self, miner, streamer, session, refused):
        """Notes in runtime/drop_trace.jsonl what Twitch counts next to what the miner did, to look into missing minutes."""
        states = getattr(getattr(miner.twitch, "hls", None), "states", {})
        row = {"t": round(time.time()), "channel": streamer.username, "watched": round(streamer.stream.minute_watched, 1),
               "drop": session.get("dropID"), "minutes": session.get("currentMinutesWatched"),
               "goal": session.get("requiredMinutesWatched"), "refused": refused,
               "open": [[d["id"], d["name"], drops_filter.minutes(d), d["requiredMinutesWatched"]]
                        for _, drops in drops_filter.running(streamer) for d in drops],
               "quests": self.quest_rows(),
               "segments": {n: [p.segments_requested, "light" if p.light else "full", p.failures] for n, p in list(states.items())}}
        self.note(row)

    @staticmethod
    def quest_rows():
        return [{k: g[k] for k in ("campaign", "title", "names", "minutes", "required", "status", "grants", "open", "raw")} for g in quests.rows()]

    def note(self, row):
        file = self.run.RUNTIME / "drop_trace.jsonl"
        if file.exists() and file.stat().st_size > TRACE:
            file.replace(file.with_suffix(".old.jsonl"))
        with file.open("a", encoding="utf-8") as out:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")

    def completed(self):
        """Ids of the campaigns whose reward is earned."""
        return {e.get("campaign_id") for e in self.stock if e["kind"] == "reward"}

    def paid(self):
        """Ids of the rewards that take a subscription first. Once it is there, Twitch lists them with their progress."""
        return {o["id"] for o in self.offers if o.get("paid") and not quests.groups(o["id"], o["campaign"], o["reward"])}

    def open_offers(self):
        over = self.completed() | self.paid()
        return [o for o in self.offers if o["id"] not in over and (o["ends_at"] or 10**12) > time.time()]

    def available(self):
        """What is not completed yet, first what can be had on channels of your own list."""
        own = {r["name"] for r in self.run.state.data["streamers"]}
        extra = self.hunter.campaigns() if self.hunter else []
        paid = self.paid()
        offers = [*self.open_offers(), *(o for o in self.offers if o["id"] in paid - self.completed() and (o["ends_at"] or 10**12) > time.time())]
        rows = [{"kind": "reward", **{k: o.get(k) for k in ("id", "campaign", "reward", "game", "categories", "required", "ends_at", "channels", "text")},
                 "image": images.drop_image(o["picture"]), "followed": bool(own & set(o["channels"])),
                 "check": self.check(o, paid=o["id"] in paid)} for o in offers]
        rows += [{"kind": "campaign", **{k: c[k] for k in ("id", "campaign", "reward", "game", "categories", "required", "ends_at", "channels", "text")},
                  "image": images.drop_image(c["picture"]), "followed": False,
                  "check": self.check(c, c.get("minutes"))} for c in extra]
        for row in rows:
            if self.hunter:
                row["hunt"] = self.hunter.status(row["id"])
                if row["id"] in paid and row["hunt"]["state"] not in ("skipped", "off"):
                    row["hunt"] = {"state": "paid", "channel": None, "minutes": None, "until": None}
        return sorted(rows, key=lambda r: (r["id"] in paid, not r["followed"], r["ends_at"] or 10**12))

    def check(self, row, minutes=None, paid=False):
        """Can it still be earned, and what is in the way? See drop_check.py."""
        return drop_check.check(row, minutes, self.hunter.entry(row["id"]) if self.hunter else None, paid)

    def report(self, rows, had_stock):
        """Remembers when rewards showed up and reports new finds. In the very first run everything is old."""
        new = [e for e in rows if self.known is not None and (
            e["key"] not in self.known or e["kind"] == "drop" and (e["at"] or 0) > (self.known[e["key"]] or 0))]
        if len(new) > MANY and not had_stock:
            new = []
        for e in rows:
            if e["kind"] == "reward":
                e["at"] = round(time.time()) if e in new else (self.known or {}).get(e["key"])
                e["sort"] = e["at"] or e["sort"]
        for e in new:
            if e["kind"] == "drop" and time.time() - _claimed.pop(e["name"].casefold(), 0) < CLAIMED:
                continue  # already in the log as "Claim ..."
            what = "Drop received" if e["kind"] == "drop" else "Reward completed, pick it up on Twitch"
            extra = e["game"] or e["campaign"]
            logger.info(f"{what}: {e['name']}" + (f" ({extra})" if extra else ""),
                        extra={"emoji": ":package:", "event": Events.DROP_CLAIM})
        if new:
            drops_filter.received([e["name"] for e in new])

    def active(self, miner):
        """Per campaign the channel that is being watched, otherwise the topmost one in the list."""
        watched = {s["name"] for s in self.run.state.data.get("slots", [])}
        rows, seen = [], set()
        streamers = [s for s in list(miner.streamers) if not s.guest]
        for s in sorted(streamers, key=lambda s: (s.username not in watched, drops_filter.position(s.username))):
            for campaign, drops in drops_filter.running(s):
                if campaign["id"] in seen:
                    continue
                seen.add(campaign["id"])
                for drop in drops:
                    rows.append({
                        "campaign": campaign["name"], "game": _game(campaign), "name": drop["name"],
                        "required": drop["requiredMinutesWatched"],
                        "minutes": drops_filter.progress(drop),  # None: Twitch does not tell
                        "channel": s.username, "ends_at": _unix(drop["endAt"]),
                        "image": images.drop_image(drop_picture(drop)),
                        "check": self.check({"id": campaign["id"], "campaign": campaign["name"], "reward": drop["name"], "required": drop["requiredMinutesWatched"],
                                             "ends_at": _unix(drop["endAt"]), "account": drops_filter.account(campaign)}, drops_filter.progress(drop)),
                    })
        return rows

    def write(self, miner):
        with self.lock:
            top = [{**{k: e.get(k) for k in ("key", "name", "campaign", "game", "at", "kind", "claimed", "ends_at", "url")},
                    "watched": self.hunter.watched(e.get("campaign_id")) if self.hunter else [],
                    "image": images.drop_image(e["picture"])} for e in self.stock[:LIMIT]]
            data = {"updated": self.updated, "twitch": quests.answered(), "active": self.active(miner), "available": self.available(), "earned": top,
                    "games": self.hunter.games() if self.hunter else [],
                    "suggestions": self.hunter.suggestions() if self.hunter else None, "offers": self.offers, "stock": self.stock}
            if self.known is None:  # never loaded: the first run is still to come
                del data["stock"]
            if data != self.written:
                mc.write_json(str(self.file), data)
                self.written = copy.deepcopy(data)

    def loop(self):
        after = (self.updated or 0) + REFRESH  # also holds across a restart
        while True:
            time.sleep(WRITE)
            miner = self.run.state.miner
            try:
                if miner is None or not miner.running or not self.run.ready(miner):
                    continue
                if time.time() >= after:
                    after = time.time() + REFRESH
                    self.load_inventory(miner.twitch)
                    self.load_offers(miner.twitch)
                    quests.load_account(miner.twitch)
                    self.note({"t": round(time.time()), "quests": self.quest_rows()})  # also while everything rests
                self.load_sessions(miner)
                self.write(miner)
            except Exception as error:
                logger.error(f"Drops status: {error!r}")


def drop_picture(drop):
    benefit = ((drop.get("benefitEdges") or [{}])[0] or {}).get("benefit") or {}
    return _picture(benefit.get("imageAssetURL"))


def start(run):
    status = DropsStatus(run)
    threading.Thread(target=status.loop, name="Drops status", daemon=True).start()
    return status
