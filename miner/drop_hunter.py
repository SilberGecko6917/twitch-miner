# -*- coding: utf-8 -*-
"""
Drop hunter: finds a channel for rewards that none of your channels offers, and watches it as a guest.

Many rewards ("watch 20 minutes on a participating channel in these categories") are only to be had on
channels you do not follow. The hunter looks for a live channel that takes part, first among the followed
ones, and gives it the slot of the rule DROPS until the reward is done. The rules:

- One reward at a time, in one slot at most, only while no followed channel has a drop of its own, and never
  at the expense of a pending watch streak.
- Guests get no chat, no bets, no raids and no place in the miner's channel list. Their points are booked, but marked.
- The panel lists a guest until the reward it was watched for is earned, has expired or is skipped, see wanted().
- Rewards bound to a channel ("/name") are only hunted there.
- Twitch does not always name the progress. Then the hunter watches EXTRA minutes longer than required and
  looks into the inventory. If the reward is not there, it tries another channel, TRIES channels in total, then
  leaves this reward alone for PAUSE, or for half of the time that is left if it ends soon.
- What ends within URGENT and can still be finished goes first. After that rewards come before the drops of games.
- A drop that is full is claimed right away. It never counts as a failure.
- Where Twitch does name the progress, that number decides: the hunter stays while it moves and leaves the channel
  after STALL minutes without movement. A reward with nothing left to fill rests until it goes on.
- If the channel goes offline, changes its game or Twitch refuses the playback, it looks for another one.
- For the games in the setting hunt.games, all campaigns with watch-time drops are hunted as well.
- So are drops you have begun on a followed channel, whatever the game. When that channel goes offline or changes its
  game, the hunter finishes them elsewhere.
- With hunt.suggest it also looks which games have such campaigns, for the panel to offer. It never hunts those by itself.
- Among channels that are otherwise equal, the languages in hunt.languages come first, in that order.

The minutes and failures survive a restart (config/runtime/drop_hunter.json). Started in run.py.
"""
import logging
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import drops_filter
import hls_playback
import miner_config as mc
import quests
import slots
from TwitchChannelPointsMiner.classes.Exceptions import StreamerDoesNotExistException, StreamerIsOfflineException
from TwitchChannelPointsMiner.classes.Settings import Priority
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer
from drops_filter import game_names

FILE = Path(__file__).resolve().parent / "config" / "runtime" / "drop_hunter.json"
TICK = 15
EXTRA = 10                # minutes beyond the requirement
TRIES = 3                 # channels per reward
STALL = 8                 # watched minutes without movement, if Twitch names the progress
PAUSE = 12 * 3600
SHORTEST = 30 * 60        # ... and at least this long, however soon the reward ends
URGENT = 24 * 3600
SEARCH = 5 * 60           # how long the result of a search stays valid
GAMES = 30 * 60           # how often the games you chose are searched for campaigns
POLL = 2 * 60             # how often a guest is checked
PATIENCE = 10 * 60        # how long a guest is kept while something else has the slot
FAILED = 12 * 3600        # how long a channel is not tried again for the same reward
UNUSABLE = 30 * 60        # ... and for any, if it could not be invited
REQUESTS = 5              # searches and checks per round at most
RECHECK = 2 * 60          # when to look into the inventory again if Twitch did not answer, or to claim again
DONE = 86400              # how long a finished campaign is ignored, in case Twitch still lists it
FORGET = 30 * 86400
SUGGEST = 3600            # how often Twitch is asked which games have campaigns
SUGGEST_AGAIN = 15 * 60   # ... and after an error
VISITS = 100              # for this many rewards it is remembered where they were watched

QUERY = """query DropHunter($n: String!) {
  game(name: $n) {
    id slug displayName
    streams(first: 30, options: {sort: VIEWER_COUNT, systemFilters: [DROPS_ENABLED]}) {
      edges { node { viewersCount broadcaster {
        login broadcastSettings { language }
        channel { viewerDropCampaigns { id name timeBasedDrops { requiredMinutesWatched requiredSubs } } }
      } } }
    }
  }
}"""

# The most watched games, with two channels each that have drops switched on
GAMES_QUERY = """query DropGames {
  games(first: 100) {
    edges { node {
      displayName
      streams(first: 2, options: {sort: VIEWER_COUNT, systemFilters: [DROPS_ENABLED]}) {
        edges { node { broadcaster { channel { viewerDropCampaigns {
          id game { id name displayName } timeBasedDrops { requiredMinutesWatched requiredSubs }
        } } } } }
      }
    } }
  }
}"""

NOTHING = {"state": "searching", "channel": None, "minutes": None, "until": None}

logger = logging.getLogger("TwitchChannelPointsMiner.drop_hunter")


def fold(name):
    return (name or "").strip().casefold()


def spellings(category):
    """The list in a summary is written by people: the last entry may drag a sentence along or be "B and C".

    Returns groups of names. The first group in which Twitch knows a game is the right one.
    """
    groups = [[category], [category.split(". ")[0]], category.split(" and ")]
    groups = [[n.strip(" .") for n in g if n.strip(" .")] for g in groups]
    return [g for i, g in enumerate(groups) if g and g not in groups[:i]]


def parse_search(answer):
    """{game, streams: [{login, language, viewers, campaigns}]}, game None if Twitch does not know it, None without an answer."""
    data = (answer or {}).get("data")
    if not isinstance(data, dict) or data.get("game") is None and (answer or {}).get("errors"):
        return None
    game = data.get("game")
    if game is None:
        return {"game": None, "streams": []}
    streams = []
    for edge in (game.get("streams") or {}).get("edges") or []:
        node = (edge or {}).get("node") or {}
        caster = node.get("broadcaster") or {}
        if not caster.get("login"):
            continue
        campaigns = {c["id"] for c in (caster.get("channel") or {}).get("viewerDropCampaigns") or [] if c and c.get("id") and watchable(c)}
        listed = {c["id"] for c in (caster.get("channel") or {}).get("viewerDropCampaigns") or [] if c and c.get("id")}
        # A reward and the campaign a channel shows can have different ids but share the name
        names = {fold(c.get("name")) for c in (caster.get("channel") or {}).get("viewerDropCampaigns") or [] if c and c.get("name")}
        streams.append({"login": caster["login"].lower(), "language": fold((caster.get("broadcastSettings") or {}).get("language")),
                        "viewers": node.get("viewersCount") or 0, "campaigns": campaigns, "listed": listed, "names": names})
    return {"game": game.get("displayName"), "streams": streams}


def watchable(campaign):
    return any((d.get("requiredMinutesWatched") or 0) > 0 and not d.get("requiredSubs") for d in campaign.get("timeBasedDrops") or [])


def parse_games(answer):
    """Games that have a campaign with watch-time drops right now, the most watched first. None without an answer."""
    games = ((answer or {}).get("data") or {}).get("games")
    if not isinstance(games, dict):
        return None
    names = []
    for edge in games.get("edges") or []:
        game = (edge or {}).get("node") or {}
        for stream in (game.get("streams") or {}).get("edges") or []:
            channel = (((stream or {}).get("node") or {}).get("broadcaster") or {}).get("channel") or {}
            # A channel also lists campaigns of other games
            if game.get("displayName") and any(c and watchable(c) and fold(game["displayName"]) in game_names(c.get("game"))
                                               for c in channel.get("viewerDropCampaigns") or []):
                names.append(game["displayName"])
                break
    return list(dict.fromkeys(names))


class DropHunter:
    def __init__(self, run, status):
        self.run, self.status_file = run, status
        data = mc.read_json(str(FILE), {})
        data = data if isinstance(data, dict) else {}
        limit = time.time() - FORGET
        # campaign -> {minutes, tries, failed: {channel: when}, paused_until, channel, guests, ends_at, still, at}
        self.hunts = {i: h for i, h in (data.get("hunts") or {}).items() if isinstance(h, dict) and h.get("at", 0) > limit}
        for h in self.hunts.values():
            if h.get("resting") is True:  # an earlier version mixed up campaigns with the same name
                h.update(resting=None, paused_until=None)
        self.done = data.get("done") or {}  # campaigns that are finished -> when
        self.visits = data.get("visits") or {}  # campaign -> {at, channels: {name: minutes}}, also after it is completed
        self.started = data.get("started") or {}  # campaigns begun on a followed channel: id -> row like in found, see remember()
        self.suggested = {"state": "unknown", "at": None, "games": []}  # see refresh_suggestions
        self.suggest_after = 0
        self.target = self.streamer = None    # what is hunted right now, and where
        self.last = self.polled = self.granted = self.recheck = 0
        self.known = {}       # guests of this run: name -> Streamer
        self.unusable = {}    # channel -> when it could not be invited
        self.searches = {}    # category -> (when, result of parse_search)
        self.alias = {}       # category as written -> name of the game on Twitch
        self.checks = {}      # channel -> (when, its game or None)
        self.found = {}       # campaigns of the chosen games: id -> row for the panel
        self.game_state = {}  # chosen game -> [when, state]
        self.outcome = {}     # campaign -> why it is not being watched: waiting or searching
        self.requests = 0
        self.saved = None
        status.hunter = self
        drops_filter.hunter = self.allowed
        slots.hunted = self.reward

    # --- For the panel ----------------------------------------------------
    def settings(self):
        return self.run.state.applier.active if self.run.state.applier else mc.DEFAULTS

    @staticmethod
    def active(settings):
        """Without the rule DROPS, or without collecting drops at all, there is no slot for the hunter."""
        return settings["hunt"]["enabled"] and settings["defaults"]["claim_drops"] and "DROPS" in settings["priority"]

    def reward(self, streamer):
        """What this channel is watched for, for the slot in the panel."""
        target = self.target
        if target is None or streamer is not self.streamer:
            return None
        told, quest = self.told(target, streamer), self.quest(target, streamer)
        name = target["reward"] if not quest or target["reward"] in quest["names"] else quest["names"][0] or target["reward"]
        return {"campaign": target["campaign"], "name": name, "required": self.required(target, quest),
                "minutes": int(self.hunt(target["id"])["minutes"]) if told is None else told, "guess": told is None}

    @staticmethod
    def quest(target, streamer):
        """The part of a reward that this channel fills right now, None if Twitch does not tell. See quests.py."""
        return quests.current(target["id"], target["campaign"], target["reward"], game_names(streamer.stream.game))

    @staticmethod
    def required(target, quest):
        return quest and quest["required"] or target["required"]

    @classmethod
    def told(cls, target, streamer):
        """The minutes Twitch counts for a reward. It does not name them for all, then the hunter's own count has to do."""
        quest = cls.quest(target, streamer)
        if quest:
            return quest["minutes"]
        return next((drops_filter.progress(d) for c, drops in drops_filter.running(streamer) if c["id"] == target["id"]
                     for d in drops if d["name"] == target["reward"]), None)

    def status(self, campaign):
        """What the hunter does about a campaign, see "hunt" in /api/drops."""
        settings, now = self.settings(), time.time()
        if campaign in settings["hunt"]["skip"]:
            return {**NOTHING, "state": "skipped"}
        if not self.active(settings):
            return {**NOTHING, "state": "off"}
        entry, target, streamer = self.hunts.get(campaign) or {}, self.target, self.streamer
        minutes = int(entry["minutes"]) if entry.get("minutes") else None
        minutes = (self.started.get(campaign) or {}).get("minutes") or minutes  # what Twitch counted last goes first
        if target and streamer and target["id"] == campaign:
            watched = any(s["name"] == streamer.username for s in self.run.state.data.get("slots", []))
            told = self.told(target, streamer)
            return {"state": "watching" if watched else "waiting", "channel": streamer.username, "minutes": int(entry.get("minutes", 0)) if told is None else told, "until": None}
        if (entry.get("paused_until") or 0) > now:
            return {**NOTHING, "state": "resting" if entry.get("resting") == "quest" else "paused", "until": entry["paused_until"]}
        offer = next((o for o in self.status_file.offers if o["id"] == campaign), None)
        if offer and not offer["channels"] and not offer.get("categories"):
            return {**NOTHING, "state": "impossible"}
        return {**NOTHING, "state": self.outcome.get(campaign, "waiting"), "minutes": minutes}

    def entry(self, campaign):
        """What is remembered about a campaign, without starting to hunt it."""
        return self.hunts.get(campaign)

    def campaigns(self):
        """Campaigns of the chosen games and those already begun, as long as no followed channel offers them anyway."""
        wished = {fold(g) for g in self.settings()["hunt"]["games"]}
        rows = {**self.started, **{i: c for i, c in list(self.found.items()) if c["wish"] in wished}}
        gone = {c["id"] for s in self.followed() for c, _ in drops_filter.running(s)} | self.finished()
        return [c for i, c in rows.items() if i not in gone and (c["ends_at"] or 10**12) > time.time()]

    def remember(self):
        """Notes which drops have begun, so that they are finished even if nobody you follow offers them any more."""
        rewards = {o["id"] for o in self.status_file.offers} | self.status_file.completed()  # these are hunted anyway
        started = {i: c for i, c in self.started.items() if i not in rewards | self.finished()
                   and not drops_filter.claimed(i) and (c["ends_at"] or 10**12) > time.time()}
        watched = [self.streamer] if self.streamer is not None and self.streamer.guest else []
        for s in [*self.followed(), *watched]:
            for campaign, drops in drops_filter.running(s):
                key, game = campaign["id"], (campaign.get("game") or {}).get("displayName")
                begun = key in started or any(drops_filter.progress(d) for d in drops)
                if begun and game and fold(game) not in drops_filter.EVERYWHERE and key not in rewards | self.finished():
                    minutes = drops_filter.progress(drops[0])
                    before = started.get(key) or {}
                    if minutes is None and before.get("reward") == drops[0]["name"]:
                        minutes = before["minutes"]  # Twitch only names it while the drop is being watched
                    started[key] = {**drops_filter.row(campaign, drops), "wish": None, "game": game, "categories": [game],
                                    "channels": [], "text": "", "minutes": minutes}
        self.started = started

    def games(self):
        return [{"name": g, "state": self.game_state.get(fold(g), [0, "unknown"])[1]} for g in self.settings()["hunt"]["games"]]

    def suggestions(self):
        """Games with campaigns, None if nobody wants to know."""
        return self.suggested if self.settings()["hunt"]["suggest"] else None

    def watched(self, campaign):
        """Where a reward was watched: [{channel, minutes}], the longest first."""
        channels = (self.visits.get(campaign) or {}).get("channels") or {}
        rows = [{"channel": n, "minutes": int(m)} for n, m in channels.items() if m >= 1]
        return sorted(rows, key=lambda r: -r["minutes"])

    def guests(self):
        """Counters of all guests of this run, for the ledger."""
        return [{"name": n, "points": max(0, s.channel_points), "gained": sum(h["amount"] for h in list(s.history.values())),
                 "history": {k: dict(v) for k, v in list(s.history.items())}} for n, s in list(self.known.items()) if s.history]

    def wanted(self):
        """Guests whose reward is still to be had. As soon as it is earned or gone, they leave the list in the panel."""
        over = self.status_file.completed() | self.status_file.paid() | self.finished() | set(self.settings()["hunt"]["skip"])
        return sorted({n for i, h in list(self.hunts.items()) if i not in over and (h.get("ends_at") or 10**12) > time.time()
                       for n in h.get("guests") or []})

    # --- Bookkeeping ------------------------------------------------------
    def hunt(self, campaign):
        entry = self.hunts.setdefault(campaign, {"minutes": 0, "tries": 0, "failed": {}, "paused_until": None, "channel": None})
        entry["at"] = time.time()
        return entry

    def finished(self):
        self.done = {i: t for i, t in self.done.items() if time.time() - t < DONE}
        return set(self.done)

    def save(self):
        """Once per watched minute and after every change that matters."""
        now = time.time()
        for h in self.hunts.values():
            h["failed"] = {n: t for n, t in h["failed"].items() if now - t < FAILED}
        gist = [[i, int(h["minutes"]), h["tries"], h["channel"], h["paused_until"], sorted(h["failed"]), h.get("guests"), h.get("still")] for i, h in self.hunts.items()]
        gist = [gist, sorted(self.done), self.started]
        if gist != self.saved:
            mc.write_json(str(FILE), {"hunts": self.hunts, "done": self.done, "visits": self.visits, "started": self.started})
            self.saved = gist

    def followed(self):
        miner = self.run.state.miner
        return [s for s in list(miner.streamers) if not s.guest and not self.run.retired(s.username)] if miner else []

    def targets(self, settings):
        """Everything worth hunting, the most urgent first. Rewards with several items count once."""
        rows = {}
        for o in [*({"kind": "reward", **o} for o in self.status_file.open_offers()), *({"kind": "campaign", **c} for c in self.campaigns())]:
            hopeless = not o["channels"] and not o.get("categories")
            if o["id"] and o["id"] not in rows and o["id"] not in settings["hunt"]["skip"] and not hopeless:
                rows[o["id"]] = o
        now = time.time()

        def rank(o):
            left = (o["ends_at"] or 10**12) - now
            urgent = (o["required"] - (o.get("minutes") or 0)) * 60 <= left < URGENT
            return not urgent, not urgent and o["kind"] != "reward", o["ends_at"] or 10**12, o["required"]

        return sorted(rows.values(), key=rank)

    # --- Asking Twitch ----------------------------------------------------
    def may_ask(self):
        self.requests += 1
        return self.requests <= REQUESTS

    def lookup(self, twitch, name):
        """Result of parse_search for exactly this name, from memory if it is fresh. None if not known right now."""
        when, result = self.searches.get(fold(name), (0, None))
        if time.time() - when > (SEARCH if result is None or result["game"] else 86400):
            if not self.may_ask():
                return None
            result = parse_search(twitch.post_gql_request({"operationName": "DropHunter", "query": QUERY, "variables": {"n": name}}))
            self.searches[fold(name)] = (time.time(), result)
        return result

    def search(self, twitch, category):
        """Live channels of a category that take part in drops. None if not known right now."""
        for group in spellings(category):
            results = [self.lookup(twitch, name) for name in group]
            if None in results:
                return None
            found = [r for r in results if r["game"]]
            if found:
                self.alias.setdefault(fold(category), set()).update(fold(r["game"]) for r in found)
                return {"game": found[0]["game"], "streams": [s for r in found for s in r["streams"]]}
        return {"game": None, "streams": []}

    def fits(self, game, target):
        """Does the channel stream one of the categories the reward asks for?"""
        wanted = set()
        for category in target.get("categories") or []:
            wanted |= {fold(category)} | self.alias.get(fold(category), set())
        return not wanted or bool(wanted & game_names(game))

    def look(self, twitch, name):
        """The game a channel is streaming right now, None if it is offline."""
        when, game = self.checks.get(name, (0, None))
        if time.time() - when > SEARCH and self.may_ask():
            try:
                info = twitch.get_stream_info(SimpleNamespace(username=name))
                game = info and (info.get("broadcastSettings") or {}).get("game") or info and {}
            except StreamerIsOfflineException:
                game = None
            self.checks[name] = (time.time(), game)
        return game

    def refresh_games(self, twitch, settings):
        """Looks for campaigns of the games you chose, one game per round."""
        for wish in settings["hunt"]["games"]:
            when, _ = self.game_state.get(fold(wish), (0, None))
            if time.time() - when < GAMES:
                continue
            result = self.search(twitch, wish)
            if result is None:
                self.game_state[fold(wish)] = [time.time() - GAMES + SEARCH, self.game_state.get(fold(wish), [0, "unknown"])[1]]
                return
            rows, missing = {}, set().union(*(s["campaigns"] for s in result["streams"])) - self.finished()
            for stream in result["streams"]:
                if not stream["campaigns"] & missing or not self.may_ask():
                    continue
                missing -= stream["campaigns"]
                # The search does not say which game a campaign belongs to, nor what its drops are called
                for c in drops_filter.details(twitch, stream["login"], {"displayName": result["game"]}):
                    if c["id"] in stream["campaigns"]:
                        rows[c["id"]] = {**c, "wish": fold(wish), "game": result["game"], "categories": [result["game"]], "channels": [], "text": ""}
            self.found = {**{i: c for i, c in self.found.items() if c["wish"] != fold(wish)}, **rows}
            self.game_state[fold(wish)] = [time.time(), "open" if rows else "nothing" if result["game"] else "not_found"]
            return

    def refresh_suggestions(self, twitch, settings):
        """Asks which games have campaigns, only if that is switched on. The last list stays if Twitch does not answer."""
        now = time.time()
        if not settings["hunt"]["suggest"] or now < self.suggest_after:
            return
        answer = twitch.post_gql_request({"operationName": "DropGames", "query": GAMES_QUERY, "variables": {}})
        games = parse_games(answer)
        if games is None:
            self.suggest_after = now + SUGGEST_AGAIN
            if self.suggested["state"] != "failed":  # once, not every time
                logger.warning(f"Drop hunter: Twitch does not say which games have drops ({str((answer or {}).get('errors'))[:200]})")
            self.suggested = {**self.suggested, "state": "failed"}
        else:
            self.suggest_after = now + SUGGEST
            self.suggested = {"state": "ok", "at": round(now), "games": games}

    # --- Choosing a channel -----------------------------------------------
    def pending_streaks(self):
        return sum(1 for s in self.followed() if s.is_online and slots.streak_open(s))

    def free(self, miner):
        """Would the rule DROPS have a slot left for the hunter?"""
        rules = list(miner.priority)
        if Priority.DROPS not in rules or drops_filter.candidates():
            return False
        if Priority.STREAK in rules and self.pending_streaks() >= slots.COUNT:
            return False
        return len(slots.selection(list(miner.streamers), rules[:rules.index(Priority.DROPS)])) < slots.COUNT

    def allowed(self, streamer):
        """Asked by the drops filter: may this channel have the slot? Must not take any lock."""
        if self.target is None or streamer is not self.streamer or not streamer.is_online or hls_playback.blocked(streamer):
            return False
        miner = self.run.state.miner
        return miner is None or Priority.STREAK not in miner.priority or self.pending_streaks() < slots.COUNT

    def excluded(self, name, entry, settings):
        now = time.time()
        return (name in settings["blacklist"] or self.run.retired(name) or now - entry["failed"].get(name, 0) < FAILED
                or now - self.unusable.get(name, 0) < UNUSABLE)

    def find(self, miner, target, settings):
        """The best channel for a reward: a followed Streamer, the name of a guest, or None."""
        entry, own = self.hunt(target["id"]), {s.username: s for s in self.followed()}
        usable = {n: s for n, s in own.items() if s.is_online and not hls_playback.blocked(s) and not self.excluded(n, entry, settings)}
        if target["channels"]:  # bound to these channels
            self.outcome[target["id"]] = "waiting"
            for name in sorted(target["channels"], key=lambda n: n != entry["channel"]):
                if name in usable and self.fits(usable[name].stream.game, target):
                    return usable[name]
                if name not in own and not self.excluded(name, entry, settings):
                    game = self.look(miner.twitch, name)
                    if game is not None and self.fits(game, target):
                        return name
            return None

        self.outcome[target["id"]] = "searching"
        options, languages = [], settings["hunt"]["languages"]
        liked = {code: len(languages) - i for i, code in enumerate(languages)}

        def offer(channel, name, takes_part, followed, language, viewers):
            rank = (name == entry["channel"], takes_part, followed, liked.get(language, 0), viewers)
            if takes_part or target["kind"] == "reward":
                options.append((rank, name, channel))

        for name, s in usable.items():
            if game_names(s.stream.game) and self.fits(s.stream.game, target):
                offer(s, name, target["id"] in drops_filter.listed(name), True, "", s.stream.viewers_count or 0)
        for category in target["categories"]:
            for stream in (self.search(miner.twitch, category) or {"streams": []})["streams"]:
                name = stream["login"]
                if name not in own and not self.excluded(name, entry, settings):
                    offer(name, name, target["id"] in stream["listed"] or fold(target["campaign"]) in stream["names"], False, stream["language"], stream["viewers"])
        return max(options, key=lambda o: o[:2])[2] if options else None

    def invite(self, miner, name, target):
        """Turns a channel into a guest that can be watched. None if that does not work."""
        twitch, guest = miner.twitch, self.known.get(name)
        try:
            if guest is None:
                values = {**self.settings()["defaults"], "make_predictions": False, "follow_raid": False, "claim_moments": False,
                          "claim_drops": True, "watch_streak": False, "community_goals": False, "chat": "NEVER"}
                guest = Streamer(name, settings=self.run.streamer_settings(values))
                guest.guest, guest.channel_points = True, -1
                guest.channel_id = twitch.get_channel_id(name)
            try:
                twitch.load_channel_points_context(guest)
            except StreamerDoesNotExistException:
                pass  # a channel without points is just as good for a drop
            stream = guest.stream.broadcast_id
            if twitch.update_stream(guest, force=True) is not True or not self.fits(guest.stream.game, target):
                return None
            if guest.stream.broadcast_id != stream:
                guest.stream.init_watch_streak()
            twitch.get_spade_url(guest)
            if guest.stream.spade_url is None:
                return None
        except StreamerIsOfflineException:
            return None
        except Exception as error:  # one odd channel must not stop the hunt
            logger.debug(f"{name} cannot be a guest: {error!r}")
            return None
        guest.stream.watch_streak_missing = False
        guest.is_online, guest.online_at = True, 0  # 0: may be watched right away
        self.known[name] = guest
        self.place(miner, guest)
        return guest

    def place(self, miner, guest):
        """There is one place for guests in the miner's list. The list must never get shorter."""
        start = guest.channel_points if guest.channel_points >= 0 else None
        with self.run.state.lock:
            at = next((i for i, s in enumerate(miner.streamers) if s.guest), None)
            if at is None:
                miner.original_streamers.append(start)
                miner.streamers.append(guest)
            else:
                miner.streamers[at], miner.original_streamers[at] = guest, start

    def begin(self, target, streamer):
        self.target, self.streamer = target, streamer
        self.last, self.polled, self.granted = streamer.stream.minute_watched, time.time(), time.time()
        self.moved = [None, self.hunt(target["id"])["minutes"], False]
        self.claims, self.looked = 0, False  # attempts to claim a full drop; was the inventory looked at since it stands still?
        entry = self.hunt(target["id"])
        entry.update(channel=streamer.username, ends_at=target["ends_at"])
        if streamer.guest:
            entry["guests"] = sorted({*(entry.get("guests") or []), streamer.username})
        logger.info(f"Drop hunter: watching {streamer.username} for {self.title(target)}", extra={"emoji": ":package:"})

    @staticmethod
    def title(target):
        return target["reward"] + (f" ({target['campaign']})" if target["campaign"] != target["reward"] else "")

    def stop(self, why=None):
        """Leaves the channel. why: a line for the log."""
        target, streamer = self.target, self.streamer
        self.target = self.streamer = None
        if streamer is not None and streamer.guest:
            streamer.is_online = False
        if why:
            logger.info(f"Drop hunter: {why}", extra={"emoji": ":package:"})
        return target

    def release(self, name):
        """The channel is now followed: from here on it is no guest any more. Returns the old guest."""
        miner, guest = self.run.state.miner, self.known.pop(name, None)
        if guest is None:
            return None
        if self.streamer is guest:
            self.stop()
        if any(s is guest for s in miner.streamers):
            empty = Streamer("")
            empty.guest = True
            self.place(miner, empty)
        return guest

    # --- Watching ---------------------------------------------------------
    def check(self, miner, targets, settings):
        """Is it still worth it to stay on this channel?"""
        streamer, name = self.streamer, self.streamer.username
        target = next((t for t in targets if t["id"] == self.target["id"]), None)
        if target is None:  # completed, expired, skipped or switched off
            if self.target["id"] in self.status_file.completed():
                self.hunts.pop(self.target["id"], None)
            self.stop()
            return
        self.target, entry = target, self.hunt(target["id"])

        now, watched = time.time(), streamer.stream.minute_watched
        more = watched - self.last if watched >= self.last else watched
        entry["minutes"] += more
        self.last = watched
        self.visit(target["id"], name, more)
        told, required = self.told(target, streamer), self.required(target, self.quest(target, streamer))
        mark = None if told is None else [told, quests.total(target["id"], target["campaign"], target["reward"])]
        if mark != self.moved[0]:  # [progress, own minutes at that time, did it move on this channel?]
            self.moved, self.looked = [mark, entry["minutes"], self.moved[0] is not None and mark is not None], False
        finished, again = quests.finished(target["id"], target["campaign"], target["reward"])
        if any(s["name"] == name for s in self.run.state.data.get("slots", [])):
            self.granted = now
        if streamer.guest and now - self.polled > POLL:
            self.polled = now
            try:
                miner.twitch.update_stream(streamer, force=True)
            except StreamerIsOfflineException:
                streamer.is_online = False

        if name in settings["blacklist"] or not streamer.guest and self.run.retired(name):
            self.stop()
        elif finished:
            self.rest(entry, again)
            self.stop(f"{self.title(target)} is watched in full for now")
        elif not streamer.is_online:
            self.stop(f"{name} is offline, looking for another channel")
        elif not self.fits(streamer.stream.game, target):
            self.stop(f"{name} now streams something else, looking for another channel")
        elif hls_playback.blocked(streamer):
            entry["failed"][name] = now
            self.stop(f"Twitch refuses the playback of {name}, looking for another channel")
        elif told is not None and told < required and entry["minutes"] - self.moved[1] >= STALL:
            if target["kind"] == "campaign" and not self.looked:  # Twitch may stop counting just before the end because it is full
                self.looked = True
                self.moved[1] += RECHECK / 60
                self.claim(miner)
            elif self.moved[2]:
                entry["failed"][name] = now
                self.stop(f"Twitch stopped counting on {name} at {told} minutes, looking for another channel")
            else:
                self.stands_still(target, entry, name, told)
                self.failed(target, entry, name)
        elif target["kind"] == "campaign":
            self.check_campaign(miner, target, entry, streamer)
        elif entry["minutes"] >= required + EXTRA and (told is None or told >= required):
            if now < self.recheck:
                return
            if not self.status_file.load_inventory(miner.twitch):
                self.recheck = now + RECHECK
            elif target["id"] in self.status_file.completed():
                self.hunts.pop(target["id"], None)
                self.stop()
            else:
                if told is None:
                    self.stands_still(target, entry, name, told)
                self.failed(target, entry, name)
        elif streamer.guest and now - self.granted > PATIENCE:
            self.stop()  # something else has the slot, come back later

    def visit(self, campaign, name, minutes):
        """Remembers where a reward was watched, for the list of earned ones in the panel."""
        visit = self.visits.setdefault(campaign, {"channels": {}})
        visit["at"] = time.time()
        visit["channels"][name] = visit["channels"].get(name, 0) + minutes
        for old in sorted(self.visits, key=lambda i: self.visits[i]["at"])[:-VISITS]:
            del self.visits[old]

    def claim(self, miner):
        """Claims what is full. The miner itself only does that every 15 minutes."""
        try:
            miner.twitch.claim_all_drops_from_inventory()
        except Exception as error:  # the miner tries again by itself
            logger.debug(f"Claiming did not work: {error!r}")
        self.polled = 0  # look again right away

    def check_campaign(self, miner, target, entry, streamer):
        """Drops of a chosen game: the drops filter knows whether there is still something to be had."""
        name, now = streamer.username, time.time()
        full = drops_filter.full(name, target["id"])
        if not full:
            self.claims = 0
        elif self.claims < TRIES and now >= self.recheck:
            self.claims, self.recheck = self.claims + 1, now + RECHECK
            self.claim(miner)
            return
        current = next((c for c, _ in drops_filter.running(streamer) if c["id"] == target["id"]), None)
        if current is not None or drops_filter.unknown(name):
            return
        if full:
            if now >= self.recheck:  # nothing left to watch, the miner goes on trying to claim it
                self.finish(target)
                self.stop(f"{self.title(target)} is watched in full, but Twitch does not let it be claimed yet")
            return
        claimed, takes_part = drops_filter.claimed(target["id"]), target["id"] in drops_filter.listed(name)
        if takes_part and not claimed:  # nothing happens there any more
            self.pause(target, entry)
        elif claimed or entry["minutes"] >= target["longest"]:  # Twitch mostly no longer lists what is complete
            self.finish(target)
            self.stop()
        else:
            entry["failed"][name] = time.time()
            self.stop(f"{name} does not take part any more, looking for another channel")

    def finish(self, target):
        self.done[target["id"]] = time.time()
        for known in (self.found, self.started, self.hunts):
            known.pop(target["id"], None)

    @staticmethod
    def stands_still(target, entry, name, told):
        """Remembers that Twitch counted nothing here, for the reasons in the panel. See drop_check.py."""
        group = quests.shown(target["id"], target["campaign"], target["reward"])
        mark = {"group": group and group["id"], "grants": group["grants"] if group else 0, "minutes": told or 0}
        old = entry.get("still") or {}
        channels = old.get("channels", []) if all(old.get(k) == v for k, v in mark.items()) else []
        entry["still"] = {**mark, "channels": sorted({*channels, name})}

    def failed(self, target, entry, name):
        entry["failed"][name] = time.time()
        entry["tries"] += 1
        minutes, entry["minutes"] = int(entry["minutes"]), 0
        if entry["tries"] >= TRIES:
            self.pause(target, entry)
        else:
            self.stop(f"{self.title(target)} not completed after {minutes} minutes on {name}, trying another channel")

    @staticmethod
    def rest(entry, again):
        entry.update(tries=0, minutes=0, channel=None, paused_until=again or time.time() + PAUSE, resting="quest")

    def resting(self, target):
        """Rewards that are full rest without trying a channel first, and go on as soon as Twitch opens them again."""
        entry = self.hunt(target["id"])
        full, again = quests.finished(target["id"], target["campaign"], target["reward"])
        paused = (entry["paused_until"] or 0) > time.time()
        if full and not paused:
            self.rest(entry, again)
        elif paused and entry.get("resting") and not full and quests.groups(target["id"], target["campaign"], target["reward"]):
            entry.update(paused_until=None, resting=None)
        return (entry["paused_until"] or 0) > time.time()

    def pause(self, target, entry):
        # Some rewards only open after another one is earned. Until then Twitch does not list them, and the pause
        # ends once it does, see resting()
        listed = quests.groups(target["id"], target["campaign"], target["reward"])
        pause = min(PAUSE, max(SHORTEST, ((target["ends_at"] or 10**12) - time.time()) / 2))
        if pause < PAUSE:  # there is no time to wait until the channels may be tried again
            entry["failed"] = {}
        entry.update(tries=0, minutes=0, channel=None, paused_until=time.time() + pause, resting=None if listed else "unlisted")
        self.stop(f"{self.title(target)} did not work out, pausing for " + (f"{pause / 3600:.0f} hours" if pause >= 2 * 3600 else f"{pause / 60:.0f} minutes"))

    def tick(self, miner):
        """One round. Everything that has to do with Twitch happens in this one thread."""
        settings, self.requests = self.settings(), 0
        if not self.active(settings):
            self.stop()
            return
        self.remember()
        self.refresh_games(miner.twitch, settings)
        self.refresh_suggestions(miner.twitch, settings)
        targets = self.targets(settings)
        if self.target is not None:
            self.check(miner, targets, settings)
        if self.target is None:
            open_targets = [t for t in targets if t["id"] not in self.done and not self.resting(t)]  # it may just have been finished
            if not self.free(miner):
                self.outcome.update({t["id"]: "waiting" for t in open_targets})
            else:
                self.choose(miner, open_targets, settings)
        self.save()

    def choose(self, miner, targets, settings):
        for target in targets:
            if self.target is not None:  # one is enough, the others wait for their turn
                self.outcome[target["id"]] = "waiting"
                continue
            channel = self.find(miner, target, settings)
            if isinstance(channel, str):
                name, channel = channel, self.invite(miner, channel, target)
                if channel is None:
                    self.unusable[name] = time.time()
                elif target["kind"] == "campaign" and not any(c["id"] == target["id"] for c, _ in drops_filter.running(channel)):
                    if drops_filter.full(channel.username, target["id"]):  # nothing to watch, only to claim
                        self.hunt(target["id"])["paused_until"] = time.time() + SHORTEST
                        self.claim(miner)
                        try:
                            miner.twitch.update_stream(channel, force=True)  # tells whether it is claimed now
                        except StreamerIsOfflineException:
                            pass
                    else:
                        self.hunt(target["id"])["failed"][name] = time.time()
                    channel.is_online = channel = None
            if channel is not None:
                self.begin(target, channel)

    def loop(self):
        while True:
            time.sleep(TICK)
            miner = self.run.state.miner
            try:
                if (miner is None or not miner.running or not self.run.ready(miner)
                        or getattr(miner.twitch, "login_problem", None)):
                    continue
                self.tick(miner)
            except Exception as error:
                logger.error(f"Drop hunter: {error!r}", exc_info=True)


# --- Hooks into the miner -------------------------------------------------
_set_offline = Streamer.set_offline


def set_offline(self):
    if self.guest:  # quietly: nobody asked to be told about guests
        self.is_online, self.offline_at = False, time.time()
    else:
        _set_offline(self)


Streamer.set_offline = set_offline


def start(run, status):
    hunter = run.state.hunter = DropHunter(run, status)
    run.release_guest = hunter.release
    threading.Thread(target=hunter.loop, name="Drop hunter", daemon=True).start()
    return hunter
