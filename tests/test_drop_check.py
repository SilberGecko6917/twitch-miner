"""Offline test: the drop check. Can a drop still be earned, and what is in the way?"""
from types import SimpleNamespace

import run  # noqa: F401  sets up the miner
import drop_check
import drops_filter as df
import drops_status
import quests

NOW = 1_800_000_000
DAY = 86400
clock = SimpleNamespace(time=lambda: NOW)
drop_check.time = quests.time = clock


def ok(text):
    print("OK", text)


def at(seconds):
    from datetime import datetime, timezone
    return datetime.fromtimestamp(NOW + seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def twitch(names=("Prinplup",), minutes=0, times=3, required=20, **own):
    """What Twitch says about the only reward in progress."""
    repeat = {"repeatableTimes": times, "resetIntervalSeconds": DAY, "shouldCompleteAllRepeatsToEarn": True} if times > 1 else None
    quests._answers["account"] = NOW, quests.parse([{"id": "c", "name": "Holiday", "rewardGroups": [
        {"id": "g", "rewards": [{"name": n} for n in names], "progressCriteria": {"requirements": {"minutesWatched": required}, "repeatableConfig": repeat},
         "self": {"status": "IN_PROGRESS", "currentMinutesWatched": minutes, **own}}]}])


def check(ends=30 * DAY, minutes=None, entry=None, paid=False, required=20, **more):
    return drop_check.check({"id": "c", "campaign": "Holiday", "reward": "Empoleon", "required": required, "ends_at": ends and NOW + ends, **more}, minutes, entry, paid)


def keys(result):
    return [r["key"] for r in result["reasons"]]


# --- Without a word from Twitch -------------------------------------------
quests._answers.clear()
c = check()
assert c["state"] == "ok" and c["minutes"] is None and c["fits"] == "yes" and c["start_by"] == NOW + 30 * DAY - 1200 and c["days"] is None, c
assert check(ends=None)["fits"] is None and check(ends=None)["start_by"] is None
assert check(ends=3600)["fits"] == "tight"
c = check(ends=600)
assert c["state"] == "late" and keys(c) == ["late"] and c["start_by"] is None
assert check(ends=600, minutes=15)["fits"] == "tight", "only the missing minutes count"
assert keys(check(paid=True)) == ["subscription"] and check(paid=True)["state"] == "you"
c = check(account="https://example.com/link")
assert c["reasons"] == [{"key": "account", "url": "https://example.com/link"}] and c["state"] == "you"
ok("time left, subscription and game account without any progress from Twitch")

# --- Rewards over several days --------------------------------------------
twitch()
c = check()
assert (c["day"], c["days"], c["minutes"], c["counts"], c["state"]) == (0, 3, 0, "Prinplup", "ok"), c
assert check(ends=2 * DAY + 1300)["fits"] == "tight" and check(ends=2 * DAY + 1100)["fits"] == "no", "three days in a row are needed"
twitch(minutes=5, currentWindow={"expiresAt": at(3600)}, grantCount=1)
assert check(ends=3600 + 1300)["fits"] == "tight" and check(ends=3600 + 1100)["fits"] == "no", "the next day begins when the window ends"
twitch(minutes=20, currentWindow={"expiresAt": at(7200)}, grantCount=2)
c = check(ends=7200 + 1300)
assert c["again"] == NOW + 7200 and c["day"] == 2 and c["fits"] == "tight" and c["state"] == "ok" and check(ends=7200 + 1100)["state"] == "late", c
twitch(times=1, minutes=54, required=600)
c = check(required=600, ends=546 * 60 + 10)
assert c["days"] is None and c["minutes"] == 54 and c["fits"] == "tight" and check(ends=546 * 60 - 10)["fits"] == "no"
ok("days that are done, the wait for the next one and the time that is left add up")

# --- Twitch counts nothing ------------------------------------------------
still = {"still": {"group": "g", "grants": 0, "minutes": 0, "channels": ["a", "b"]}}
twitch()
assert keys(check()) == [] and check(choose=True)["reasons"] == [{"key": "choose", "name": "Prinplup", "channels": 0}]
c = check(entry=still)
assert c["reasons"] == [{"key": "choose", "name": "Prinplup", "channels": 2}] and c["state"] == "you"
twitch(minutes=3)
assert keys(check(entry=still, choose=True)) == [], "it moves again"
twitch(grantCount=1)
assert keys(check(entry=still)) == []
twitch(times=1)
c = check(entry=still, choose=True)
assert c["reasons"] == [{"key": "nothing", "channels": 2}] and c["state"] == "unsure"
twitch(hasPreconditionsMet=False)
assert keys(check(entry=still)) == ["first"]
quests._answers.clear()
assert keys(check(entry={"still": {"group": None, "grants": 0, "minutes": 0, "channels": ["a"]}})) == ["nothing"] and keys(check(entry=still)) == []
ok("nothing counted: a badge that has to be selected, another reward first, or an unknown reason, until it moves")

# --- Game account, evolving badges and the answer of Twitch ---------------
def campaign(connected, kind="DIRECT_ENTITLEMENT", url="https://example.com/link"):
    return {"accountLinkURL": url, "self": connected if connected is None else {"isAccountConnected": connected},
            "timeBasedDrops": [{"benefitEdges": [{"benefit": {"name": "Hat", "distributionType": kind}}]}]}


assert df.account(campaign(False)) == "https://example.com/link" and df.account(campaign(False, kind=None)) == "https://example.com/link"
assert not any(df.account(c) for c in (campaign(True), campaign(None), campaign(False, "BADGE"), campaign(False, "EMOTE"), campaign(False, url="javascript:alert(1)"), {}))
text = {"id": "x", "summary": "Badge evolutions must be completed by January", "unlockRequirements": {"minuteWatchedGoal": 20}, "rewards": [{"name": "Empoleon"}]}
assert drops_status.offers([text])[0]["choose"] and not drops_status.offers([{**text, "summary": "Watch 20 minutes"}])[0]["choose"]
answer = {"errors": [{"message": "no"}]}
net = SimpleNamespace(post_gql_request=lambda request: answer)
quests.load_account(net)
assert quests.answered() == {"at": None, "refused": True}
answer = {"data": {"currentUser": {"inventory": {"viewerRewardDropCampaignsInProgress": []}}}}
quests.load_account(net)
assert quests.answered() == {"at": NOW, "refused": False}
answer = {}
quests.load_account(net)
assert quests.answered() == {"at": NOW, "refused": False}, "an outage is no refusal"
ok("missing link to a game account, badges need none; when Twitch answered and whether it refuses")
print("ALL OK")
