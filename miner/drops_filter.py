# -*- coding: utf-8 -*-
"""
Drops filter: only drops that you get by simply watching may take a slot.

The miner itself gives priority to every channel with any drop campaign. Here a campaign only counts if it
- belongs to the game the channel is streaming right now (or is valid everywhere, like "Special Events"),
- asks for watch time (no campaigns where you have to buy or gift subscriptions),
- has not been claimed yet and
- can still lead somewhere. Campaigns and inventory mostly show a progress of 0 for this login, even right before
  the end. Only the running session (see drops_status.py) names the real one, and only while watching. So
  the filter only gives up once the longest open requirement plus RESERVE minutes were watched and nothing has
  happened. Only where progress is visible and stands still, WITHOUT_PROGRESS minutes are enough.
  The counter survives restarts (runtime/drops_patience.json), otherwise an impossible campaign would hold the
  slot anew every time.
Besides, only ONE channel at a time gets priority for drops, so that the second slot stays free for points.
If no followed channel has a drop, the drop hunter may use the slot (see drop_hunter.py).

Imported in run.py. Nothing else is needed.
"""
import logging
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import hls_playback
import miner_config as mc
import quests
from TwitchChannelPointsMiner.classes.entities.Stream import Stream
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer
from TwitchChannelPointsMiner.classes.Twitch import Twitch

WITHOUT_PROGRESS = 60  # minutes, if the progress is visible
RESERVE = 30           # minutes beyond the requirement, if it is not
OUTDATED = 30 * 60     # seconds without an answer from Twitch, after that the last one no longer counts
WARN = 6 * 3600        # seconds between two warnings that Twitch refuses the request
SAVE = 60              # seconds between two saves of the counter
FORGET = 30 * 86400
FILE = Path(__file__).resolve().parent / "config" / "runtime" / "drops_patience.json"
EVERYWHERE = {"special events"}  # categories whose campaigns are valid on every participating channel

logger = logging.getLogger("TwitchChannelPointsMiner.drops_filter")

_QUERY = """query DropsFilter($login: String!) {
  channel(name: $login) {
    viewerDropCampaigns {
      id name%s
      game { id displayName }
      timeBasedDrops {
        id name startAt endAt requiredMinutesWatched requiredSubs%s
        self { currentMinutesWatched isClaimed hasPreconditionsMet }
      }
    }
  }
}"""
# With the link to the game account and images first. If Twitch refuses that, it goes on without: watching is more important.
_BENEFITS = " benefitEdges { benefit { name imageAssetURL%s } }"
QUERIES = [_QUERY % (" accountLinkURL self { isAccountConnected }", _BENEFITS % " distributionType"), _QUERY % ("", _BENEFITS % ""), _QUERY % ("", "")]

_lock = threading.RLock()
_order = {}             # channel -> position in the list
_with_drops = {}        # channel -> streamer with a drop within reach
_last_minutes = {}      # channel -> minutes watched when we last looked
_patience = {}          # campaign -> [minutes, open drops, watched since the last change, last counted]
_reported = {}          # campaign -> last state in the log
_contents = {}          # campaign -> names of its drops and rewards
_campaigns = {}         # channel -> campaigns within reach, as Twitch sends them
_told = {}              # channel -> all its campaigns, as Twitch sent them last
_listed = {}            # channel -> ids of all campaigns it takes part in
_claimed = set()        # campaigns of which every watch-time drop is claimed
_answered = {}          # channel -> when Twitch last answered
_inventory = {}         # drop -> minutes according to the inventory (drops_status.py)
_session = {}           # drop -> (minutes, goal) Twitch counts while it is being watched (drops_status.py)
_query = 0              # which of the QUERIES Twitch accepts
_warned = _saved = 0
hunter = None           # set by drop_hunter.py: streamer -> may it have the slot?


def _load():
    data, limit = mc.read_json(str(FILE), {}), time.time() - FORGET
    if isinstance(data, dict):
        for campaign, m in data.items():
            if isinstance(m, list) and len(m) == 4 and all(isinstance(v, (int, float)) for v in m) and m[3] > limit:
                _patience[campaign] = m


_load()


def save(now=False):
    """Writes the counter to disk, once per minute at most."""
    global _saved
    with _lock:
        if not _patience or not now and time.time() - _saved < SAVE:
            return
        _saved = time.time()
        try:
            FILE.parent.mkdir(parents=True, exist_ok=True)
            mc.write_json(str(FILE), _patience)
        except OSError as error:
            logger.error(f"Drops filter: counter not saved ({error!r})")


def parse_time(text):
    """A time from one of Twitch's answers. Fractions are dropped, Twitch sends 3 or 9 decimal places."""
    return datetime.fromisoformat(re.sub(r"\.\d+", "", text).replace("Z", "+00:00"))


def minutes(drop):
    """Known progress. 0 only means that Twitch does not tell."""
    return max((drop.get("self") or {}).get("currentMinutesWatched") or 0, _inventory.get(drop.get("id"), 0))


def progress(drop):
    """Progress for the panel and for "does it move at all?". None if Twitch names none, 0 is a real 0.
    Whether a drop is still open does not depend on the session: a full drop keeps its slot until it is claimed."""
    quest = quests.group(drop.get("id"))
    if quest and quest["minutes"] is not None:
        return quest["minutes"]
    goal, known = drop["requiredMinutesWatched"], [m for m in [minutes(drop)] if m]
    if drop.get("id") in _session:
        watched, target = _session[drop["id"]]
        # A session with another goal seems to count on across several rewards (seen: 914 for a reward of
        # 20 minutes). Then only the missing minutes mean something
        known.append(watched if not target or target == goal else goal - (target - watched))
    return max((m for m in known if 0 <= m <= goal), default=None)  # anything else is not about this drop


def _obtainable(drop):
    """Is this drop given for watching right now, and not claimed yet?"""
    quest = quests.group(drop.get("id"))
    return (
        (quest is None or quest["open"])
        and (drop.get("requiredMinutesWatched") or 0) > 0
        and not drop.get("requiredSubs")
        and not (drop.get("self") or {}).get("isClaimed")
        and parse_time(drop["startAt"]) <= datetime.now(timezone.utc) < parse_time(drop["endAt"])
    )


def _open(drop):
    """Can this drop be filled further by watching right now?"""
    return (
        _obtainable(drop)
        and (drop.get("self") or {}).get("hasPreconditionsMet") is not False
        and minutes(drop) < drop["requiredMinutesWatched"]
    )


def game_names(game):
    return {(((game or {}).get(k)) or "").strip().casefold() for k in ("displayName", "name")} - {""}


def matches(campaign, game):
    """Is the campaign valid for the game that is being streamed?"""
    wanted = campaign.get("game") or {}
    name = (wanted.get("displayName") or "").strip().casefold()
    if not wanted.get("id") and not name or name in EVERYWHERE:
        return True
    game = game or {}
    if wanted.get("id") and game.get("id"):
        return str(wanted["id"]) == str(game["id"])
    return name in game_names(game)


def _report(campaign, state, text):
    if _reported.get(campaign["id"]) != state:
        _reported[campaign["id"]] = state
        logger.info(f"{text}: {campaign['name']}", extra={"emoji": ":package:"})


def _names(drops):
    """The names under which a drop can show up in the inventory."""
    names = [d.get("name") for d in drops]
    names += [((e or {}).get("benefit") or {}).get("name") for d in drops for e in d.get("benefitEdges") or []]
    return {n.casefold() for n in names if n}


def _stuck(campaign, drops, watched):
    """Counts the watched minutes. Returns the limit if it was reached without a result."""
    now, open_drops = time.time(), [d for d in drops if _obtainable(d)]
    total = sum(progress(d) or 0 for d in drops)
    entry = _patience.setdefault(campaign["id"], [total, len(open_drops), 0, now])
    # Fewer minutes than before are no movement: after a restart only the inventory is still missing
    if entry[0] > sum(d["requiredMinutesWatched"] for d in drops):
        entry[0] = total  # an impossible number from an earlier version
    if total > entry[0] or len(open_drops) != entry[1]:
        entry[:] = [max(total, entry[0]), len(open_drops), 0, now]
    elif watched > 0:
        # The real time at most: two channels with the same campaign do not count twice. Channels that nobody
        # is watching do not touch this clock, otherwise the counter would get slower with each of them
        entry[2] += max(0, min(watched, (now - entry[3]) / 60))
        entry[3] = now
    if any(progress(d) for d in open_drops):
        limit = WITHOUT_PROGRESS
    else:
        limit = max(d["requiredMinutesWatched"] for d in open_drops) + RESERVE
    return limit if entry[2] >= limit else None


def _ask(self, login):
    """Campaigns of a channel. None if Twitch does not answer right now."""
    global _query, _warned
    response = None
    for number in range(_query, len(QUERIES)):
        response = self.post_gql_request(
            {"operationName": "DropsFilter", "query": QUERIES[number], "variables": {"login": login}})
        data = (response or {}).get("data")
        if data:
            if number != _query:
                _query = number
                logger.warning("Drops filter: Twitch no longer knows one of the fields, "
                               + ("the panel cannot tell whether a game account is linked" if number == 1 else "drops have no images now"))
            campaigns = (data.get("channel") or {}).get("viewerDropCampaigns")
            return None if campaigns is None and response.get("errors") else campaigns or []
        if not (response or {}).get("errors"):
            return None  # no connection: the simpler query does not help
    if time.time() - _warned > WARN:
        _warned = time.time()
        logger.warning("Drops filter: Twitch refuses the request for drops, they get no priority for now "
                       f"({str(response['errors'])[:200]})")
    return None


def _known(name):
    """Campaigns of a channel, as long as Twitch confirmed them within the last half hour."""
    if time.time() - _answered.get(name, 0) > OUTDATED:
        return []
    return [c for c in _campaigns.get(name, []) if any(_open(d) for d in c.get("timeBasedDrops") or [])]


def _reachable_campaigns(self, streamer):
    campaigns, name = _ask(self, streamer.username), streamer.username
    with _lock:
        now = streamer.stream.minute_watched
        if campaigns is None:  # keep the last answer, otherwise the slot would move with every hiccup
            return [c["id"] for c in _known(name) if c["id"] in streamer.stream.campaigns_ids]
        _answered[name], _listed[name] = time.time(), {c.get("id") for c in campaigns}
        before = _last_minutes.get(name, 0)
        watched = now - before if now >= before else now
        _last_minutes[name] = now

        good = []
        for campaign in campaigns:
            if not matches(campaign, streamer.stream.game):
                continue  # only counts on this channel while it streams that game
            drops = campaign.get("timeBasedDrops") or []
            _contents[campaign["id"]] = _names(drops)
            watchable = [d for d in drops if (d.get("requiredMinutesWatched") or 0) > 0 and not d.get("requiredSubs")]
            if watchable and all((d.get("self") or {}).get("isClaimed") for d in watchable):
                _claimed.add(campaign["id"])
            if not any(_open(drop) for drop in drops):
                _report(campaign, "off", "Drop campaign without open watch-time drops, ignored")
                continue
            limit = _stuck(campaign, drops, watched)
            if limit:
                _report(campaign, "stuck", f"Drop makes no progress after {limit} minutes, ignored")
                continue
            if not streamer.guest:
                _report(campaign, "on", "Watch-time drop found, gets priority")
            good.append(campaign)
        _campaigns[name], _told[name] = good, campaigns
        save()
        return [campaign["id"] for campaign in good]


def reachable_campaigns(self, streamer):
    try:
        return _reachable_campaigns(self, streamer)
    except Exception as error:  # if in doubt, no priority for drops, the miner goes on as usual
        logger.error(f"Drops filter: {error!r}")
        with _lock:
            _campaigns[streamer.username] = []
        return []


# --- For the panel and the drop hunter ------------------------------------
def running(streamer):
    """Campaigns that count on this channel right now, each with its open drops, the shortest first."""
    with _lock:
        if not streamer.is_online or not streamer.settings.claim_drops:
            return []
        found = []
        for campaign in _known(streamer.username):
            if matches(campaign, streamer.stream.game):
                drops = [d for d in campaign.get("timeBasedDrops") or []
                         if _obtainable(d) and minutes(d) < d["requiredMinutesWatched"]]
                if drops:
                    found.append((campaign, sorted(drops, key=lambda d: d["requiredMinutesWatched"])))
        return found


def listed(name):
    """Ids of all campaigns the channel takes part in, as far as Twitch told."""
    return _listed.get(name, set())


def claimed(campaign):
    """Is every watch-time drop of this campaign claimed?"""
    return campaign in _claimed


def full(name, campaign):
    """Has a drop of this campaign been watched in full, but not claimed yet?"""
    return any(c.get("id") == campaign and any(_obtainable(d) and (progress(d) or 0) >= d["requiredMinutesWatched"] for d in c.get("timeBasedDrops") or [])
               for c in _told.get(name, []))


def unknown(name):
    """Has Twitch not told anything about this channel lately?"""
    return time.time() - _answered.get(name, 0) > OUTDATED


def account(campaign):
    """Where to link the game account if that is still missing, otherwise None. Badges and emotes stay on Twitch and need none."""
    kinds = {((e or {}).get("benefit") or {}).get("distributionType") for d in campaign.get("timeBasedDrops") or [] for e in d.get("benefitEdges") or []}
    url = campaign.get("accountLinkURL")
    missing = (campaign.get("self") or {}).get("isAccountConnected") is False and not (kinds and kinds <= {"BADGE", "EMOTE"})
    return url if missing and isinstance(url, str) and re.match(r"https://[^\s/]", url) else None


def row(campaign, drops):
    """A campaign the way the drop hunter wants it. drops: the open ones, the shortest first."""
    benefit = ((drops[0].get("benefitEdges") or [{}])[0] or {}).get("benefit") or {}
    return {"id": campaign["id"], "campaign": campaign["name"], "reward": drops[0]["name"], "required": drops[0]["requiredMinutesWatched"],
            "longest": drops[-1]["requiredMinutesWatched"], "account": account(campaign),
            "ends_at": round(max(parse_time(d["endAt"]).timestamp() for d in drops)), "picture": benefit.get("imageAssetURL")}


def details(twitch, login, game):
    """Open watch-time campaigns of a channel for a game, for the drop hunter."""
    rows = []
    for c in _ask(twitch, login) or []:
        drops = sorted((d for d in c.get("timeBasedDrops") or [] if _open(d)), key=lambda d: d["requiredMinutesWatched"])
        if drops and matches(c, game):
            rows.append(row(c, drops))
    return rows


def position(name):
    return _order.get(name, 10**6)


def reorder(ranks):
    with _lock:
        _order.clear()
        _order.update(ranks)


def set_progress(progress):
    """Takes over the progress from the inventory (drop id -> minutes), if Twitch names one there."""
    with _lock:
        _inventory.clear()
        _inventory.update(progress)


def set_session(drop, watched, goal=None):
    """Takes over what Twitch counts for the drop that is being watched right now."""
    with _lock:
        _session[drop] = watched, goal


def received(names):
    """Drops have arrived: their campaigns make progress, even if Twitch does not show it."""
    names = {n.casefold() for n in names if n}
    with _lock:
        for campaign, contents in _contents.items():
            if names & contents and campaign in _patience:
                _patience[campaign][2] = 0


# --- Hooks into the miner -------------------------------------------------
def update_minute_watched(self):
    """Like the original, but without counting the time in which another channel had the slot."""
    now, last = time.time(), self._Stream__minute_watched_timestamp
    if last and now - last < 180:
        self.minute_watched += round((now - last) / 60, 5)
    self._Stream__minute_watched_timestamp = now


Stream.update_minute_watched = update_minute_watched

_init_original = Streamer.__init__
_condition_original = Streamer.drops_condition


def _init(self, *args, **kwargs):
    _init_original(self, *args, **kwargs)
    with _lock:
        _order.setdefault(self.username, len(_order))


def _condition(streamer):
    """Like the original, but only with fresh information, the right game, and if the channel does not sit out."""
    if streamer.guest or not _condition_original(streamer) or hls_playback.blocked(streamer):
        return False
    return streamer.username not in _campaigns or any(
        c["id"] in streamer.stream.campaigns_ids and matches(c, streamer.stream.game) for c in _known(streamer.username))


def candidates():
    """Followed channels with a drop within reach."""
    with _lock:
        return [s for s in _with_drops.values() if _condition(s)]


def drops_condition(self):
    """Only the topmost channel of the list with a drop within reach gets priority, otherwise the drop hunter's."""
    with _lock:
        if _condition(self):
            _with_drops[self.username] = self
        else:
            _with_drops.pop(self.username, None)
        found = candidates()
        if found:
            return min(found, key=lambda s: position(s.username)) is self
        return hunter is not None and hunter(self)


_TARGET = "_Twitch__get_campaign_ids_from_streamer"
if hasattr(Twitch, _TARGET):
    setattr(Twitch, _TARGET, reachable_campaigns)
    Streamer.__init__ = _init
    Streamer.drops_condition = drops_condition
else:
    raise ImportError("drops_filter.py no longer fits this version of the miner, please adapt it")
