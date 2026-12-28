# -*- coding: utf-8 -*-
"""
Drop check: for every drop in the panel, whether it can still be earned, what Twitch counts for it, and what keeps it
from moving. Used by drops_status.py, which writes the result as "check" into drops.json.

It only puts together what is known already and asks Twitch nothing itself:
- quests.py: minutes, days and preconditions Twitch reports for a reward
- drops_filter.py: progress of ordinary drops, and whether the game account is linked
- drop_hunter.py: rewards for which Twitch counted nothing although the miner was watching ("still")

"state" is the short answer: "late" (cannot be finished in time), "you" (you have to do something first), "unsure" (Twitch
counted nothing, nobody knows why) or "ok". Every reason has a key, the words for it are in the panel (drops.check.reason).
"""
import time

import quests

DAY = 86400
TIGHT = DAY  # seconds of slack below which a drop counts as tight
YOURS = {"subscription", "account", "choose", "first"}  # reasons only the owner of the account can remove


def span(required, minutes, group, now):
    """(when it can go on, seconds it takes from then on), without any time in which nothing is watched."""
    if not group:
        return now, max(0, required - (minutes or 0)) * 60
    left = max(1, group["times"] - group["grants"]) if group["whole"] else 1  # windows still to fill, this one included
    full, reset = (group["required"] or required) * 60, group["reset"]
    if not group["open"] and group["again"]:
        return group["again"], (left - 1) * reset + full
    if left == 1:
        return now, max(0, full - (group["minutes"] or 0) * 60)
    following = max(0, group["ends"] - now) if group["ends"] else reset  # until the next window opens
    return now, following + (left - 2) * reset + full


def check(row, minutes=None, entry=None, paid=False):
    """row: a drop or reward with campaign, reward, required and ends_at, if known also account and choose.
    entry: what the drop hunter remembers about it."""
    now, reasons, still = time.time(), [], (entry or {}).get("still")
    group = quests.shown(row.get("id"), row["campaign"], row["reward"])
    if group:
        minutes = group["minutes"]
    begin, takes = span(row["required"], minutes, group, now)
    slack = row["ends_at"] - begin - takes if row.get("ends_at") else None
    fits = None if slack is None else "no" if slack < 0 else "tight" if slack < TIGHT else "yes"

    nothing_yet = bool(group and group["open"] and not group["minutes"] and not group["grants"])
    stuck = bool(still) and (still["group"], still["grants"]) == ((group["id"], group["grants"]) if group else (None, 0)) \
        and (minutes or 0) <= still["minutes"] and (group is None or group["open"])
    if fits == "no":
        reasons.append({"key": "late"})
    if paid:
        reasons.append({"key": "subscription"})
    if group and not group["ready"]:
        reasons.append({"key": "first"})
    elif group and group["times"] > 1 and (stuck or nothing_yet and row.get("choose")):
        reasons.append({"key": "choose", "name": group["names"][0], "channels": len(still["channels"]) if stuck else 0})
    elif stuck:
        reasons.append({"key": "nothing", "channels": len(still["channels"])})
    if row.get("account"):
        reasons.append({"key": "account", "url": row["account"]})

    keys = {r["key"] for r in reasons}
    daily = group and group["whole"] and group["times"] > 1 and group["reset"] == DAY
    return {"state": "late" if "late" in keys else "you" if keys & YOURS else "unsure" if keys else "ok", "reasons": reasons,
            "counts": group["names"][0] if group and row["reward"] not in group["names"] else None,  # the name Twitch uses
            "minutes": minutes, "required": group and group["required"] or row["required"],
            "day": group["grants"] if daily else None, "days": group["times"] if daily else None,
            "again": round(group["again"]) if group and group["again"] else None,
            "fits": fits, "start_by": None if slack is None or slack < 0 else round(begin + slack)}
