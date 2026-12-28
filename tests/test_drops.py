"""Offline test: drops filter (game, patience) and drops status (drops.json, log lines)."""
import logging
import time
from datetime import datetime, timezone
from types import SimpleNamespace

import run
import images
import drops_filter as df
import drops_status
import miner_config as mc
import quests
from TwitchChannelPointsMiner.classes.Chat import ChatPresence
from TwitchChannelPointsMiner.classes.Settings import Settings
from TwitchChannelPointsMiner.classes.Twitch import Twitch
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer, StreamerSettings
from TwitchChannelPointsMiner.logger import LoggerSettings

Settings.logger, Settings.enable_analytics = LoggerSettings(), False
CLOCK = [time.time()]
df.time = drops_status.time = quests.time = SimpleNamespace(time=lambda: CLOCK[0], sleep=time.sleep)
messages = []


class Catcher(logging.Handler):
    def emit(self, record):
        messages.append((record.levelname, str(getattr(record, "event", None)), record.getMessage()))


logging.getLogger().addHandler(Catcher())
logging.getLogger().setLevel(logging.INFO)
logging.lastResort = None


def ok(text):
    print("OK", text)


def drop(minutes, progress=0, claimed=False, ready=True, subs=0, end="2099-01-01T00:00:00Z", number=None):
    return {"id": f"d{number or minutes}", "name": f"Drop {minutes}", "startAt": "2020-01-01T00:00:00.123456789Z", "endAt": end,
            "requiredMinutesWatched": minutes, "requiredSubs": subs,
            "benefitEdges": [{"benefit": {"name": f"Hat {minutes}", "imageAssetURL": f"https://static-cdn.jtvnw.net/drops/{minutes}.png"}}],
            "self": {"currentMinutesWatched": progress, "isClaimed": claimed, "hasPreconditionsMet": ready}}


def campaign(name, *drops, game=("7", "Mistwood")):
    return {"id": name, "name": name, "game": game and {"id": game[0], "displayName": game[1]}, "timeBasedDrops": list(drops)}


def channel(name, game=("7", "Mistwood")):
    values = StreamerSettings()
    values.default()
    values.chat = ChatPresence.NEVER
    s = Streamer(name, settings=values)
    s.is_online, s.online_at = True, 1
    s.stream.game = {"id": game[0], "name": game[1], "displayName": game[1]} if game else {}
    return s


answers, questions = {}, []


class Net:
    """Answers the requests of the filter and the inventory."""
    refuse, down, inventory, offers, session, quests = 0, False, None, None, None, None

    def post_gql_request(self, data):
        questions.append(data)
        if self.down:
            return {}
        if data["operationName"] == "Inventory":
            return {"data": {"currentUser": {"inventory": self.inventory}}}
        if data["operationName"] == "DropCurrentSessionContext":
            return self.session
        if data["operationName"] == "ViewerRewardDropInventory":
            return self.quests
        if data["operationName"] == "ViewerDropsDashboard":
            return {"data": {"currentUser": {"dropCampaigns": None}, "rewardCampaignsAvailableToUser": self.offers}}
        if len([f for f in questions if f["operationName"] == "DropsFilter"]) <= self.refuse:
            return {"errors": [{"message": 'Cannot query field "imageAssetURL" on type "DropBenefit".'}]}
        return {"data": {"channel": {"viewerDropCampaigns": answers.get(data["variables"]["login"])}}}


net = Net()
ask = getattr(Twitch, "_Twitch__get_campaign_ids_from_streamer")


def check(s, minutes=0):
    """Like in the miner: a request every few minutes, watching in between."""
    CLOCK[0] += minutes * 60
    s.stream.minute_watched += minutes
    s.stream.campaigns_ids = ask(net, s)
    return s.stream.campaigns_ids


# --- Game -----------------------------------------------------------------
s = channel("a")
answers["a"] = [campaign("matches", drop(60)), campaign("foreign", drop(60), game=("8", "Chain Reactor")),
                  campaign("everywhere", drop(60), game=("509663", "Special Events")), campaign("without", drop(60), game=None)]
assert check(s) == ["matches", "everywhere", "without"]
ok('only campaigns for the game being streamed, plus "Special Events" and those without a game')
s.stream.game = {"id": "8", "name": "Chain Reactor", "displayName": "Chain Reactor"}
answers["a"] = [campaign("matches", drop(60))]
s.stream.campaigns_ids = ["matches"]
df._campaigns["a"] = answers["a"]
assert s.drops_condition() is False and df.running(s) == []
s.stream.game = {}
assert s.drops_condition() is False
s.stream.game = {"id": "7", "displayName": "Mistwood"}
assert s.drops_condition() is True
ok("if the channel changes the game, the priority is gone right away")
assert df.matches(campaign("x", game=(None, "mistwood ")), {"displayName": "Mistwood"})
assert not df.matches(campaign("x", game=(None, "Mistwood")), {})
assert df.matches(campaign("x", game=(7, "Mistwood")), {"id": "7", "displayName": "Other"})
ok("compared by id, otherwise by name")

# --- Patience -------------------------------------------------------------
s = channel("b")
answers["b"] = [campaign("long", drop(60), drop(240, ready=False), drop(500, subs=1))]
check(s)
for _ in range(26):  # 260 minutes, progress always 0
    assert check(s, 10) == ["long"], s.stream.minute_watched
assert check(s, 10) == [] and check(s, 10) == []  # 270 = longest requirement 240 + 30
assert sum("makes no progress" in m[2] for m in messages) == 1
ok("invisible progress: given up only after the longest requirement plus 30 minutes, reported once")
df.received(["hat 60"])
assert check(s, 10) == ["long"]
ok("if a drop of the campaign arrives, it goes on")

s = channel("c")
answers["c"] = [campaign("stages", drop(60), drop(120))]
for _ in range(14):
    assert check(s, 10) == ["stages"]
answers["c"] = [campaign("stages", drop(60, claimed=True), drop(120))]  # something happened
for _ in range(14):
    assert check(s, 10) == ["stages"]
assert check(s, 20) == []
ok("a claimed drop resets the patience")

s = channel("d")
for progress in (0, 5, 15, 25):
    answers["d"] = [campaign("visible", drop(240, progress=progress))]
    assert check(s, 10) == ["visible"]
for _ in range(5):
    assert check(s, 10) == ["visible"]
assert check(s, 10) == []
answers["d"] = [campaign("visible", drop(240, progress=30))]
assert check(s, 10) == ["visible"]
ok("visible progress counts: over after 60 minutes without movement, back when it moves")

answers["d"] = [campaign("subs", drop(60, subs=2)), campaign("over", drop(60, end="2021-01-01T00:00:00Z")),
                  campaign("done", drop(60, progress=60)), campaign("locked", drop(60, ready=False)), campaign("empty")]
assert check(s) == []
answers["d"] = None
assert check(s) == []
ok("subscription drops, expired, finished and locked campaigns do not count")

# --- Hiccups --------------------------------------------------------------
answers["d"] = [campaign("there", drop(60))]
assert check(s) == ["there"]
net.down = True
assert check(s) == ["there"]
net.down = False
answers["d"] = [{"broken": 1, "timeBasedDrops": [{"requiredMinutesWatched": 5}]}]
assert check(s) == [] and messages[-1][0] == "ERROR"
ok("no answer from Twitch: the last one counts. Unexpected answer: no priority")
questions.clear()
net.refuse = 2
answers["d"] = [campaign("there", drop(60))]
assert check(s) == ["there"] and len(questions) == 3 and "isAccountConnected" not in questions[1]["query"] and "imageAssetURL" in questions[1]["query"]
assert "imageAssetURL" not in questions[2]["query"] and "game { id displayName }" in questions[2]["query"]
assert check(s) == ["there"] and len(questions) == 4
ok("if Twitch refuses the request with images, it goes on without")
net.refuse, df._query = 0, 0

# --- Only one channel gets priority ---------------------------------------
x, y = channel("x"), channel("y")
answers["x"] = answers["y"] = [campaign("shared", drop(60))]
df._with_drops.clear()
check(x), check(y)
x.drops_condition(), y.drops_condition()
assert x.drops_condition() is True and y.drops_condition() is False
ok("only the topmost channel gets priority for drops")

# --- drops.json -----------------------------------------------------------
loaded = {}
images.drop_image = lambda url: loaded.get(url)
y.is_online = True
answers["y"] = [campaign("shared", drop(60)), campaign("only-y", drop(120, progress=22), drop(30), game=("7", "Mistwood"))]
check(y)
run.state.data["slots"] = [{"name": "y"}]
miner = SimpleNamespace(streamers=[x, y], twitch=net)
status = drops_status.DropsStatus(run)
loaded["https://static-cdn.jtvnw.net/drops/30.png"] = "/dropimg/" + "a" * 32
status.write(miner)
d = mc.read_json(str(run.RUNTIME / "drops.json"))
assert d["updated"] is None and d["earned"] == []
assert [(r["campaign"], r["name"], r["required"], r["minutes"], r["channel"]) for r in d["active"]] == [
    ("shared", "Drop 60", 60, None, "y"), ("only-y", "Drop 30", 30, None, "y"), ("only-y", "Drop 120", 120, 22, "y")], d["active"]
assert set(d["active"][0]) == {"campaign", "game", "name", "required", "minutes", "channel", "ends_at", "image", "check"}
assert d["active"][1]["image"] == "/dropimg/" + "a" * 32 and d["active"][0]["image"] is None and d["active"][0]["ends_at"] == 4070908800
ok("active: the watched channel per campaign, never 0 minutes")


def find(number, at, name=None):
    return {"id": f"g{number}", "name": name or f"Find {number}", "imageURL": "https://static-cdn.jtvnw.net/x.png", "lastAwardedAt": at,
            "game": {"displayName": "Mistwood"}, "isConnected": True}


reward = {"id": "r1", "name": "Summer Event", "startsAt": "2026-12-10T00:00:00Z", "endsAt": "2027-01-01T00:00:00Z", "status": "COMPLETED",
             "summary": "", "externalURL": "https://example.com", "game": None, "unlockRequirements": {"minuteWatchedGoal": 30, "subsGoal": 0},
             "image": {"image1xURL": "https://static-cdn.jtvnw.net/r.png"},
             "rewards": [{"id": "b1", "name": "Free music", "thumbnailImage": {"image1xURL": "https://static-cdn.jtvnw.net/b.png"},
                          "redemptionURL": "https://example.com/music", "earnableUntil": "2027-01-01T00:00:00Z"}]}
net.inventory = {"gameEventDrops": [find(1, "2026-12-01T10:00:00Z"), find(2, "2026-12-20T10:00:00.5Z")], "completedRewardCampaigns": [reward],
                 "dropCampaignsInProgress": None}
messages.clear()
assert status.load_inventory(net)
status.write(miner)
d = mc.read_json(str(run.RUNTIME / "drops.json"))
assert [(e["name"], e["kind"]) for e in d["earned"]] == [("Find 2", "drop"), ("Free music", "reward"), ("Find 1", "drop")], d["earned"]
assert set(d["earned"][0]) == {"key", "watched", "name", "campaign", "game", "at", "kind", "claimed", "ends_at", "url", "image"}
assert d["suggestions"] is None and all(e["watched"] == [] for e in d["earned"])
assert d["earned"][1]["ends_at"] == 1798761600 and d["earned"][0]["ends_at"] is None
assert d["earned"][0]["claimed"] is True and d["earned"][1]["claimed"] is None
assert d["earned"][0]["at"] == 1797760800 and d["earned"][1]["at"] is None and d["earned"][1]["campaign"] == "Summer Event"
assert d["earned"][1]["url"] == "https://example.com/music" and d["earned"][0]["url"] is None
assert not [m for m in messages if "Drop received" in m[2]] and d["updated"] == CLOCK[0]
ok("earned: newest first, no log line in the first run")

status = drops_status.DropsStatus(run)  # restart
net.inventory = {**net.inventory, "gameEventDrops": net.inventory["gameEventDrops"] + [find(3, "2026-12-26T10:00:00Z", "Hat 60")],
                 "completedRewardCampaigns": [reward, {**reward, "id": "r2", "rewards": [{"id": "b2", "name": "Discount", "redemptionURL": "javascript:alert(1)"}]}]}
messages.clear()
status.load_inventory(net), status.load_inventory(net)
assert sorted(m[2] for m in messages) == ["Drop received: Hat 60 (Mistwood)",
                                           "Reward completed, pick it up on Twitch: Discount (Summer Event)"], messages
assert status.stock[0]["url"] == "https://www.twitch.tv/drops/inventory", "only https addresses get into the panel"
assert all(m[:2] == ("INFO", "DROP_CLAIM") for m in messages)
assert [e["name"] for e in status.stock][0] == "Discount" and abs(status.stock[0]["at"] - CLOCK[0]) <= 1
net.inventory["gameEventDrops"][0] = find(1, "2026-12-26T12:00:00Z")
messages.clear()
status.load_inventory(net)
assert [m[2] for m in messages] == ["Drop received: Find 1 (Mistwood)"]
ok("new finds exactly once after a restart, also the same drop a second time")

messages.clear()
before = list(status.stock)
net.inventory = {"gameEventDrops": None, "completedRewardCampaigns": None}
assert status.load_inventory(net) and [e["key"] for e in status.stock] == [e["key"] for e in before]
net.inventory = None
assert not status.load_inventory(net) and status.stock == before
net.down = True
assert not status.load_inventory(net) and not messages
net.down = False
ok("if Twitch sends nothing, the status stays")

net.inventory = {"gameEventDrops": [find(n, "2026-12-01T10:00:00Z") for n in range(100)], "completedRewardCampaigns": [],
                 "dropCampaignsInProgress": [{"id": "shared", "timeBasedDrops": [{"id": "d60", "self": {"currentMinutesWatched": 41}}]}]}
status.load_inventory(net)
status.write(miner)
d = mc.read_json(str(run.RUNTIME / "drops.json"))
assert len(d["earned"]) == 60 and len(d["stock"]) == 100
assert d["active"][0]["minutes"] == 41
ok("60 entries at most, progress from the inventory is taken over")

# --- What Twitch counts while watching ------------------------------------
net.inventory = {"gameEventDrops": None, "completedRewardCampaigns": None, "dropCampaignsInProgress": None}
status.load_inventory(net)
y.channel_id = "4711"


def told(drop, minutes):
    return {"data": {"currentUser": {"dropCurrentSession": {"dropID": drop, "currentMinutesWatched": minutes, "requiredMinutesWatched": 30}}}}


def shown():
    status.load_sessions(miner)
    return {(r["campaign"], r["name"]): r["minutes"] for r in status.active(miner)}[("only-y", "Drop 30")]


assert shown() is None
questions.clear()
net.session = told("d30", 0)
assert shown() == 0
assert [(q["operationName"], q["variables"]) for q in questions] == [("ViewerRewardDropInventory", {}), ("DropCurrentSessionContext", {"channelID": "4711", "channelLogin": ""})]
net.session = told("d30", 7)
assert shown() == 7
for nothing in ({}, {"data": {"currentUser": None}}, {"data": {"currentUser": {"dropCurrentSession": None}}}, told("", 0)):
    net.session = nothing
    assert shown() == 7, nothing
ok("the running session names the real progress, also 0. Only watched channels are asked, without an answer it stays")
trace = (run.RUNTIME / "drop_trace.jsonl").read_text().splitlines()
assert len(trace) == 7 and '"minutes": 7' in trace[2] and "extensions" not in "".join(trace), trace
net.session = {"data": {"currentUser": {"dropCurrentSession": {"dropID": "d30", "currentMinutesWatched": 914, "requiredMinutesWatched": 940}}}}
assert shown() == 4, "counts on across several rewards: 26 minutes are missing"
net.session = told("d30", 914)
assert shown() is None, "more than the goal says nothing"
df._patience["only-y"][0] = 914
assert "only-y" in check(y) and df._patience["only-y"][0] < 914
ok("numbers that count across several rewards are converted, impossible ones ignored, the trace notes them")
net.session = told("d30", 30)
assert shown() == 30 and "only-y" in check(y)
ok("a full drop keeps its slot until it is claimed")
messages.clear()
net.session = {"errors": [{"message": "PersistedQueryNotFound"}]}
assert shown() == 30 and shown() == 30 and [m[0] for m in messages] == ["WARNING"], messages
ok("if Twitch refuses the request, one warning is enough")

# --- Quests: the inventory page has its own request for rewards ------------
def quest(minutes=0, required=20, key="d30", status="IN_PROGRESS", repeat=None, **own):
    return {"id": key, "name": "Group", "rewards": [{"name": "Haunter"}], "self": {"status": status, "currentMinutesWatched": minutes, **own},
            "progressCriteria": {"requirementType": "WATCH", "requirements": {"minutesWatched": required, "subs": 0}, "repeatableConfig": repeat,
                                 "categories": [{"id": "7", "displayName": "Mistwood", "name": "Mistwood"}]}}


def in_progress(*groups):
    net.quests = {"data": {"currentUser": {"inventory": {"viewerRewardDropCampaignsInProgress": [{"id": "q", "name": "Evolutions", "rewardGroups": list(groups)}]}}}}


def when(minutes):
    return datetime.fromtimestamp(CLOCK[0] + minutes * 60, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def state(*groups):
    (row,) = quests.parse([{"id": "q", "name": "Evolutions", "rewardGroups": list(groups)}])
    return row["minutes"], row["open"]


in_progress(quest(4))
assert shown() == 4, "what Twitch says about the group goes before the session"
net.quests = {}
assert shown() == 4, "without an answer the last number stays"
CLOCK[0] += quests.FRESH + 1
assert shown() == 30, "but not for ever"
messages.clear()
net.quests = {"errors": [{"message": "PersistedQueryNotFound"}]}
assert shown() == 30 and shown() == 30 and [m[0] for m in messages] == ["WARNING"], messages
in_progress(quest(20, status="CLAIMED"))
status.load_sessions(miner)
assert not any(d["id"] == "d30" for _, drops in df.running(y) for d in drops), "an earned group takes no slot"
quests._answers.clear()
ok("the progress of rewards comes from the request of the inventory page, one warning if Twitch refuses it")

daily = {"repeatableTimes": 7}
whole = {**daily, "shouldCompleteAllRepeatsToEarn": True}
for group, expected in [
        (quest(4), (4, True)), (quest(914), (20, False)), (quest(20, status="CLAIMABLE"), (20, False)), (quest(3, status="EXPIRED"), (3, False)),
        (quest(4, repeat=daily, currentWindow={"expiresAt": when(60)}), (4, True)), (quest(4, repeat=daily, currentWindow={"expiresAt": when(-1)}), (0, True)),
        (quest(20, status="CLAIMED", repeat=daily, grantCount=1, nextEligibleAt=when(480)), (20, False)),
        (quest(20, status="CLAIMED", repeat=daily, grantCount=1, nextEligibleAt=when(-1)), (0, True)),
        (quest(20, repeat=whole, grantCount=1, nextEligibleAt=when(480)), (20, False)), (quest(20, repeat=whole, grantCount=1, nextEligibleAt=when(-1)), (0, True)),
        (quest(20, repeat=daily, grantCount=7), (20, False)), (quest(20, status="CLAIMABLE", repeat=whole, grantCount=2), (0, True)),
        (quest(20, status="CLAIMABLE", repeat=whole, grantCount=7), (20, False))]:
    assert state(group) == expected, (group, state(group), expected)
assert not quests.parse([None, {"id": "q"}, {"id": "q", "rewardGroups": [None, {**quest(), "self": None}, quest(required=0)]}])
in_progress(quest(20, repeat=whole, grantCount=2, currentWindow={"expiresAt": when(1)}))
quests.load_account(net)
assert quests.finished("q", "", "")[0]
CLOCK[0] += 61
assert not quests.finished("q", "", "")[0] and quests.rows()[0]["minutes"] == 0, "the new day counts without a new answer"
quests._answers.clear()
(row,) = quests.parse([{"id": "q", "name": "Evolutions", "rewardGroups": [{**quest(), "lane": {"id": "water"}}]}])
assert row["raw"]["more"] == {"lane": {"id": "water"}} and "self" not in row["raw"]["more"] and row["raw"]["criteria"] == {"requirementType": "WATCH"}, row["raw"]
ok("groups that repeat, are full, earned or over are told apart")
# --- Rewards still to be earned -------------------------------------------
for text, expected in {
        "While supplies last! Watch 15 minutes of /moon_pickle streaming Chain Reactor to earn the Frost Pretzel reward!": ["moon_pickle"],
        "Watch /Channel_One or /channel_two, then /channel_one.": ["channel_one", "channel_two"],
        "24/7 stream and/or event, see https://example.com/page and example.com/drops/inventory": [],
        "Get it at /drops now. Nothing with /a or / alone": [], "": [], None: []}.items():
    assert drops_status.channels_in(text) == expected, (text, drops_status.channels_in(text))
ok("channels from the text, without addresses and paths")


def offer(number, minutes=15, subs=0, start="2020-01-01T00:00:00Z", until="2099-01-01T00:00:00Z", text="", **more):
    return {"id": number, "name": f"Campaign {number}", "startsAt": start, "endsAt": until, "status": "UNKNOWN", "summary": text, "instructions": "",
            "externalURL": "https://example.com", "isSitewide": False, "game": None, "image": {"image1xURL": "https://static-cdn.jtvnw.net/a.png"},
            "unlockRequirements": {"subsGoal": subs, "minuteWatchedGoal": minutes},
            "rewards": [{"name": f"Prize {number}", "earnableUntil": until, "redemptionURL": "https://example.com", "thumbnailImage": None}], **more}


run.state.data["streamers"] = [{"name": "moon_pickle"}]
net.inventory = {"gameEventDrops": None, "completedRewardCampaigns": [reward], "dropCampaignsInProgress": None}
net.offers = [offer("free", until="2090-01-01T00:00:00Z", text="Watch any channel " + "long " * 100), offer("follow", text="Watch /Moon_Pickle now", game={"displayName": "Chain Reactor"}),
                offer("foreign", text="Watch /who_is_this"), offer("sub", subs=1), offer("without", minutes=0), offer("later", start="2098-01-01T00:00:00Z"),
                offer("over", until="2021-01-01T00:00:00Z"), offer("r1")]
status.load_inventory(net), status.load_offers(net), status.write(miner)
a = mc.read_json(str(run.RUNTIME / "drops.json"))["available"]
assert [z["reward"] for z in a] == ["Prize follow", "Prize free", "Prize foreign"], a
assert set(a[0]) == {"id", "kind", "campaign", "reward", "game", "categories", "required", "ends_at", "channels", "text", "image", "followed", "check"}
assert a[0] == {**a[0], "id": "follow", "kind": "reward", "categories": ["Chain Reactor"], "campaign": "Campaign follow", "game": "Chain Reactor", "required": 15, "channels": ["moon_pickle"], "followed": True, "image": None}
assert not a[1]["followed"] and a[1]["channels"] == [] and 280 < len(a[1]["text"]) <= 300 and a[2]["channels"] == ["who_is_this"] and not a[2]["followed"]
ok("available: only running watch-time rewards, without subscriptions and completed ones, own channels first")
net.offers, before = None, list(status.offers)
status.load_offers(net)
net.down = True
status.load_offers(net)
assert status.offers == before and drops_status.DropsStatus(run).offers == before
ok("available stays during an outage and after a restart")

# --- Categories in the text of site-wide rewards --------------------------
for text, expected in {
        "Watch 20 minutes on a participating channel in the following Categories: Pokémon GO, Just Chatting, Warhammer 40,000: Darktide.":
        ["Pokémon GO", "Just Chatting", "Warhammer 40,000: Darktide"],
        "In these categories: A Game; Dr. Mario, and Super Smash Bros. Ultimate\nRewards while supplies last": ["A Game", "Dr. Mario", "Super Smash Bros. Ultimate"],
        "Summary\n\nParticipating categories include: Pokémon FireRed/LeafGreen, Just Chatting": ["Pokémon FireRed/LeafGreen", "Just Chatting"],
        "Category: Chess": ["Chess"], "Watch any channel": [], "": [], None: []}.items():
    assert drops_status.categories_in(text) == expected, (text, drops_status.categories_in(text))
net.down, net.offers = False, [offer("wide", text="Watch 20 minutes in the following Categories: A, B"), offer("own", text="x", game={"displayName": "Mistwood"}),
                               offer("none", text="somewhere")]
status.load_offers(net)
assert {o["id"]: o["categories"] for o in status.offers} == {"wide": ["A", "B"], "own": ["Mistwood"], "none": []}
ok("categories from the game or from the list in the text")

# --- A file from an older version -----------------------------------------
old = {"updated": 5, "active": [], "available": [], "earned": [], "angebot": [{"id": "r9", "bild": "p", "campaign": "C", "reward": "R", "game": "G", "required": 5, "ends_at": None, "channels": [], "text": ""}],
       "bestand": [{"key": "belohnung:r1:b1", "name": "Free music", "campaign": "Summer Event", "game": None, "at": 77, "kind": "belohnung", "claimed": None, "url": "u", "bild": "p", "aktion": "r1", "sort": 77},
                   {"key": "drop:g1", "name": "Find 1", "campaign": None, "game": "Mistwood", "at": 1764583200, "kind": "drop", "claimed": True, "url": None, "bild": None, "sort": 5}]}
mc.write_json(str(run.RUNTIME / "drops.json"), old)
status = drops_status.DropsStatus(run)
assert status.completed() == {"r1"} and status.known == {"reward:r1:b1": 77, "drop:g1": 1764583200} and status.offers[0]["categories"] == ["G"]
messages.clear()
net.inventory = {"gameEventDrops": [{**find(1, "2025-12-01T10:00:00Z")}], "completedRewardCampaigns": [reward]}
status.load_inventory(net), status.write(miner)
assert not messages and [e["at"] for e in status.stock if e["kind"] == "reward"] == [77], (messages, status.stock)
ok("the file of an older version is read, nothing is reported again")
print("ALL OK")
