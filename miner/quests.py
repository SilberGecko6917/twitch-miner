# -*- coding: utf-8 -*-
"""
Quests: what Twitch counts for rewards such as "watch 20 minutes in one of these categories".

Twitch keeps their progress apart from ordinary drops, per group of a reward campaign. The inventory query of the
miner leaves it out, so the numbers come from the two requests twitch.tv itself uses: the rewards in progress of the
account (as on twitch.tv/drops/inventory), and those of a single channel for a reward that has only just begun.
A group can repeat, for example daily. Its minutes then belong to the current window only.

Loaded by drops_status.py, used by drops_filter.py and drop_hunter.py. If Twitch refuses, nothing is known here
and both go on as they do without it.
"""
import logging
import re
import time
from datetime import datetime

FRESH = 7 * 60   # seconds an answer counts, longer than the pause between two when nothing is watched
WARN = 6 * 3600  # seconds between two warnings that Twitch refuses a request
KNOWN = {"id", "name", "self", "rewards", "progressCriteria", "categories", "repeatableConfig", "requirements", "status", "currentMinutesWatched",
         "currentWindow", "grantCount", "nextEligibleAt", "earnedReward", "imageURL", "__typename"}  # not repeated in the trace
EARNED = {"CLAIMABLE", "CLAIMED", "FULFILLED"}


def _request(name, digest):
    return {"operationName": name, "variables": {}, "extensions": {"persistedQuery": {"version": 1, "sha256Hash": digest}}}


ACCOUNT = _request("ViewerRewardDropInventory", "27e5625f916e910002e293a16fca17a9082848bd48d49c0f8aa34cdfd76ea5e5")
CHANNEL = _request("DropChannelCampaignsProgress", "3d9ce923899cbab5d7a8481da4e9918b1982a987bac68ac4347b5cf925a1d523")

logger = logging.getLogger("TwitchChannelPointsMiner.quests")

_answers = {}  # "account" or "channel" -> (when, groups)
_warned = {}   # request -> when
_refused = set()  # requests Twitch refused the last time


def _count(value):
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0


def _unix(text):
    try:
        return datetime.fromisoformat(re.sub(r"\.\d+", "", text).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def _fold(name):
    return (name or "").strip().casefold()


def _group(campaign, group, now):
    """One group as a row, None if Twitch names no progress or watching does not fill it."""
    own, criteria = group.get("self"), group.get("progressCriteria") or {}
    if not isinstance(own, dict) or not group.get("id"):
        return None
    needs = criteria.get("requirements") or {}
    required = _count(needs.get("minutesWatched")) or None
    if criteria and not required or _count(needs.get("subs")):
        return None
    repeat, window = criteria.get("repeatableConfig") or {}, own.get("currentWindow") or {}
    times, grants = max(1, _count(repeat.get("repeatableTimes"))), _count(own.get("grantCount"))
    whole = times > 1 and repeat.get("shouldCompleteAllRepeatsToEarn") is True  # the reward only comes with the last repeat
    status, ends, again = own.get("status"), _unix(window.get("expiresAt")), _unix(own.get("nextEligibleAt"))
    minutes = 0 if ends and ends <= now else _count(own.get("currentMinutesWatched"))
    if required:
        minutes = min(minutes, required)

    is_open, last = True, grants >= times
    if status == "EXPIRED":
        is_open = False
    elif status in EARNED and not (whole and not last):
        is_open = not last and again is not None and again <= now
        minutes = 0 if is_open else required
    elif last:
        is_open, minutes = False, required
    elif again and again > now:
        is_open = False
    elif required and minutes >= required and again:
        minutes = 0  # these minutes are from the day before, the next one is open
    elif required and minutes >= required:
        # Full, but Twitch has not booked it yet, or the next repeat has to wait for the end of the window
        is_open, again = whole and not ends, ends
        minutes = 0 if is_open else required
    names = [r.get("name") for r in group.get("rewards") or [] if isinstance(r, dict) and r.get("name")]
    return {"campaign": campaign.get("id"), "title": campaign.get("name"), "id": group["id"], "names": names or [group.get("name")],
            "raw": {"minutes": own.get("currentMinutesWatched"), "repeat": repeat, "window": window, "next": own.get("nextEligibleAt"),
                    # Whatever else Twitch says about the group, for example that you have to choose it first
                    "more": {k: v for k, v in group.items() if k not in KNOWN}, "progress": {k: v for k, v in own.items() if k not in KNOWN},
                    "criteria": {k: v for k, v in criteria.items() if k not in KNOWN}},
            "required": required, "minutes": minutes, "open": is_open, "status": status, "grants": grants,
            "times": times, "whole": whole, "reset": _count(repeat.get("resetIntervalSeconds")) or 86400, "ends": ends if ends and ends > now else None,
            "ready": own.get("hasPreconditionsMet") is not False,
            "again": again if again and again > now and not last else None,
            "games": {_fold(c.get(k)) for c in criteria.get("categories") or [] if isinstance(c, dict) for k in ("displayName", "name")} - {""}}


def parse(campaigns):
    now = time.time()
    rows = (_group(c, g, now) for c in campaigns if isinstance(c, dict) for g in c.get("rewardGroups") or [] if isinstance(g, dict))
    return [row for row in rows if row]


def _ask(twitch, request, **variables):
    answer = twitch.post_gql_request({**request, "variables": variables}) or {}
    name = request["operationName"]
    if answer.get("errors"):
        _refused.add(name)
    elif answer.get("data"):
        _refused.discard(name)
    if answer.get("errors") and time.time() - _warned.get(name, 0) > WARN:
        _warned[name] = time.time()
        logger.warning(f"Quests: Twitch refuses {name}, the progress of some rewards is only estimated ({str(answer['errors'])[:200]})")
    return answer.get("data") or {}


def load_account(twitch):
    """The rewards in progress of the account."""
    inventory = (_ask(twitch, ACCOUNT).get("currentUser") or {}).get("inventory") or {}
    campaigns = inventory.get("viewerRewardDropCampaignsInProgress")
    if campaigns is not None:
        _answers["account"] = time.time(), parse(campaigns)


def load_channel(twitch, channel_id):
    """The rewards one channel offers, with the progress of the account. Twitch sends null for an offline channel."""
    campaigns = _ask(twitch, CHANNEL, channelID=str(channel_id)).get("channelDropCampaignsProgress")
    if campaigns is not None:
        _answers["channel"] = time.time(), parse(campaigns)


def rows():
    """All known groups. What the account query says goes before the answer for a single channel.
    A day that is over since the last answer counts as over, without waiting for the next one."""
    found, now = {}, time.time()
    for source in ("channel", "account"):
        when, groups = _answers.get(source, (0, []))
        if now - when <= FRESH:
            found.update((g["id"], g) for g in groups)
    return [{**g, "open": True, "minutes": 0, "again": None} if g["again"] and g["again"] <= now else g for g in found.values()]


def answered():
    """When Twitch last named the progress of the rewards, and whether it refuses to right now."""
    when = _answers.get("account", (0, None))[0]
    return {"at": round(when) or None, "refused": ACCOUNT["operationName"] in _refused}


def group(key):
    return next((g for g in rows() if g["id"] == key), None)


def groups(campaign, title, reward):
    """The groups of a campaign. The listing of rewards may use another id for it, then its name and the reward decide.
    The name alone is not enough: several campaigns with different rewards share one, such as "Pokemon Evolutions"."""
    known = rows()
    same = {g["campaign"] for g in known if _fold(g["title"]) == _fold(title) and _fold(reward) in map(_fold, g["names"])}
    return [g for g in known if g["campaign"] == campaign] or [g for g in known if g["campaign"] in same]


def current(campaign, title, reward, games):
    """The group that is filled by watching one of these games: the one that is furthest, None if there is none."""
    found = [g for g in groups(campaign, title, reward) if g["open"] and (not g["games"] or g["games"] & games)]
    return max(found, key=lambda g: (g["minutes"] / (g["required"] or 10**6), reward in g["names"]), default=None)


def shown(campaign, title, reward):
    """The group the panel shows for a reward: what can be filled goes first, then what is furthest."""
    return max(groups(campaign, title, reward), default=None,
               key=lambda g: (g["open"], g["again"] is not None, reward in g["names"], g["grants"], g["minutes"] / (g["required"] or 10**6) if g["minutes"] else 0))


def finished(campaign, title, reward):
    """Is there nothing left to fill for now? Returns (yes or no, when it goes on or None)."""
    found = groups(campaign, title, reward)
    if not found or any(g["open"] for g in found):
        return False, None
    return True, min((g["again"] for g in found if g["again"]), default=None)


def total(campaign, title, reward):
    """All minutes and repeats of a campaign, to see whether anything moves."""
    return [(g["id"], g["grants"], g["minutes"]) for g in sorted(groups(campaign, title, reward), key=lambda g: str(g["id"]))]
