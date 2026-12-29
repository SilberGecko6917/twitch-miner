"""Offline test: the drop hunter. A small invented Twitch with channels, categories and rewards."""
import logging
import time
from types import SimpleNamespace

import run
import drop_hunter
import drops_filter as df
import drops_status
import hls_playback
import images
import miner_config as mc
import quests
import slots
from ledger import Ledger
from TwitchChannelPointsMiner.classes.Chat import ChatPresence
from TwitchChannelPointsMiner.classes.Settings import Priority, Settings
from TwitchChannelPointsMiner.classes.Twitch import Twitch
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer, StreamerSettings
from TwitchChannelPointsMiner.logger import LoggerSettings

Settings.logger, Settings.enable_analytics = LoggerSettings(), False
CLOCK = [time.time()]
clock = SimpleNamespace(time=lambda: CLOCK[0], sleep=lambda s: None)
for module in (df, drops_status, drop_hunter, slots, hls_playback, run, quests):
    module.time = clock
images.drop_image = lambda url: None
messages = []


class Catcher(logging.Handler):
    def emit(self, record):
        messages.append((record.levelname, record.getMessage()))


logging.getLogger().addHandler(Catcher())
logging.getLogger().setLevel(logging.INFO)
logging.lastResort = None
FUTURE = "2099-01-01T00:00:00Z"


def ok(text):
    print("OK", text)


# --- The invented Twitch --------------------------------------------------
class World:
    def __init__(self):
        # channel -> {game, language, viewers, campaigns}; not in here: offline
        self.live, self.asked, self.campaigns, self.rewards, self.completed = {}, [], {}, [], []
        self.games, self.down = {"Chess", "Sims", "Mistwood", "Chain Reactor", "Dr. Mario"}, False
        self.quests = {}  # request -> answer

    def reward(self, key, minutes=20, categories=(), channels=(), game=None, **more):
        where = " or ".join(f"/{c}" for c in channels) if channels else "a participating channel"
        text = f"Watch {minutes} minutes on {where}" + (f" in the following Categories: {', '.join(categories)}" if categories else "")
        return {"id": key, "name": f"Campaign {key}", "startsAt": "2020-01-01T00:00:00Z", "endsAt": FUTURE, "summary": text, "game": game and {"displayName": game},
                "unlockRequirements": {"subsGoal": 0, "minuteWatchedGoal": minutes}, "rewards": [{"id": f"i-{key}", "name": f"Prize {key}"}], **more}

    def campaign(self, key):
        c = self.campaigns[key]
        return {"id": key, "name": f"Campaign {key}", "game": {"id": c["game"], "displayName": c["game"]}, "timeBasedDrops": [
            {"id": f"d-{key}-{m}", "name": f"Drop {key} {m}", "startAt": "2020-01-01T00:00:00Z", "endAt": c.get("ends", FUTURE), "requiredMinutesWatched": m,
             "requiredSubs": c.get("subs", 0), "self": {"currentMinutesWatched": c.get("at", 0), "isClaimed": c.get("claimed", False), "hasPreconditionsMet": True}} for m in c["minutes"]]}

    def post(self, data):
        kind, v = data["operationName"], data.get("variables") or {}
        name = v.get("login") or v.get("channel") or v.get("channelLogin")
        self.asked.append((kind, name or v.get("n")))
        channel = self.live.get(name)
        if self.down:
            return {}
        if kind == "GetIDFromLogin":
            return {"data": {"user": {"id": f"id-{name}"}}}
        if kind == "ChannelPointsContext":
            return {"data": {"community": {"channel": {"self": {"communityPoints": {"balance": 500, "activeMultipliers": [], "availableClaim": None}}}}}}
        if kind == "VideoPlayerStreamInfoOverlayChannel":
            game = channel and {"id": channel["game"], "name": channel["game"], "displayName": channel["game"]}
            return {"data": {"user": {"stream": channel and {"id": f"s-{name}", "tags": [], "viewersCount": channel["viewers"]},
                                      "broadcastSettings": {"title": "T", "game": game}}}}
        if kind == "DropsFilter":
            return {"data": {"channel": {"viewerDropCampaigns": [self.campaign(c) for c in (channel or {}).get("campaigns", []) if c in self.campaigns]}}}
        if kind == "Inventory":
            return {"data": {"currentUser": {"inventory": {"gameEventDrops": [], "completedRewardCampaigns": [r for r in self.rewards if r["id"] in self.completed]}}}}
        if kind == "ViewerDropsDashboard":
            return {"data": {"currentUser": {}, "rewardCampaignsAvailableToUser": self.rewards}}
        if kind in ("ViewerRewardDropInventory", "DropChannelCampaignsProgress"):
            return self.quests.get(kind, {})
        if kind == "DropCurrentSessionContext":
            return {}
        if kind == "DropGames":
            return {"data": {"games": {"edges": [{"node": {"displayName": g, "streams": {"edges": [{"node": {"broadcaster": {"channel": {"viewerDropCampaigns": [
                {"id": i, "game": {"id": self.campaigns[i]["game"], "displayName": self.campaigns[i]["game"]}, "timeBasedDrops": [
                    {"requiredMinutesWatched": m, "requiredSubs": self.campaigns[i].get("subs", 0)} for m in self.campaigns[i]["minutes"]]}
                for i in c.get("campaigns", [])]}}}} for c in self.live.values() if c["game"] == g]}}} for g in sorted(self.games)]}}}
        if kind == "DropHunter":
            if v["n"] not in self.games:
                return {"data": {"game": None}}
            found = sorted(((n, c) for n, c in self.live.items() if c["game"] == v["n"]), key=lambda x: -x[1]["viewers"])
            return {"data": {"game": {"id": v["n"], "slug": "x", "displayName": v["n"], "streams": {"edges": [{"node": {"viewersCount": c["viewers"], "broadcaster": {
                "login": n, "broadcastSettings": {"language": c.get("language", "FR")}, "channel": {"viewerDropCampaigns": [
                    {"id": i, "name": i, "timeBasedDrops": [{"requiredMinutesWatched": m, "requiredSubs": self.campaigns.get(i, {}).get("subs", 0)} for m in self.campaigns.get(i, {}).get("minutes", [30])]}
                    for i in c.get("campaigns", [])]}}}} for n, c in found]}}}}
        raise AssertionError(kind)


Twitch.post_gql_request = lambda self, data: world.post(data)
Twitch.get_spade_url = lambda self, s: setattr(s.stream, "spade_url", "https://spade")
slots._watch = lambda self, s: s.username not in refused


class Login:
    def get_user_id(self):
        return "99"

    def get_auth_token(self):
        return "x"


def followed(name, game="Chess", online=True):
    values = StreamerSettings()
    values.default()
    values.chat = ChatPresence.NEVER
    s = Streamer(name, settings=values)
    s.channel_id, s.is_online, s.online_at, s.channel_points = f"id-{name}", online, 1, 100
    s.stream.game, s.stream.broadcast_id = {"id": game, "name": game, "displayName": game}, f"s-{name}"
    s.stream.watch_streak_missing, s.stream.viewers_count = False, 5
    return s


def scene(streamers=(), rules=("STREAK", "DROPS", "ORDER"), keep=False, **hunt):
    """A miner with these followed channels, and everything else from scratch."""
    global miner, status, hunter, refused
    settings, errors = mc.validate({"username": "me", "priority": list(rules), "hunt": hunt, "streamers": [{"username": s.username} for s in streamers]})
    assert not errors, errors
    if not keep:
        for path in (drop_hunter.FILE, run.RUNTIME / "drops.json"):
            path.unlink(missing_ok=True)
    df._campaigns.clear(), df._answered.clear(), df._listed.clear(), df._told.clear(), df._with_drops.clear(), df._patience.clear(), hls_playback._trouble.clear()
    slots._entries.clear(), slots._watched.clear(), messages.clear()
    refused, twitch = set(), Twitch("me", "UA")
    twitch.twitch_login = Login()
    miner = SimpleNamespace(streamers=list(streamers), original_streamers=[100] * len(streamers), priority=[Priority[r] for r in rules],
                            twitch=twitch, running=True, ws_pool=None, username="me")
    run.state.miner, run.state.applier = miner, SimpleNamespace(active=settings)
    slots.connect(miner)
    status = drops_status.DropsStatus(run)
    status.load_offers(twitch)
    hunter = run.state.hunter = drop_hunter.DropHunter(run, status)
    run.release_guest = hunter.release


def change(**hunt):
    run.state.applier.active["hunt"].update(hunt)


def play(minutes, each=None):
    """What miner, hunter and Twitch do within these minutes. Returns {channel: minutes watched}."""
    seen, hls = {}, hls_playback.HLSPlayback(miner.twitch)
    for _ in range(int(minutes * 4)):  # 15 seconds
        CLOCK[0] += 15
        chosen = slots.selection(miner.streamers, miner.priority)
        for i in chosen:
            s = miner.streamers[i]
            assert s.is_online and (not s.guest or chosen[i] == "drops"), chosen
            if hls.watch(s):
                s.stream.minute_watched += .25
                seen[s.username] = seen.get(s.username, 0) + .25
            elif s.username in refused:
                hls_playback._trouble[s.username] = {"stream": s.stream.broadcast_id, "since": 0, "last": 0, "until": CLOCK[0] + 900}
        run.state.write()
        hunter.tick(miner)
        assert sum(1 for s in miner.streamers if s.guest) <= 1 and len(miner.streamers) == len(miner.original_streamers)
        if each:
            each(seen)
    return seen


def settled(minutes):
    """Like play, but leaves out the moment until a change has got through."""
    play(.5)
    return play(minutes)


def hunt(key):
    status.write(miner)
    return next(a["hunt"] for a in mc.read_json(str(status.file))["available"] if a["id"] == key)


# --- A reward none of my channels offers ----------------------------------
world = World()
world.rewards = [world.reward("ball", 20, categories=["Chess", "Sims"])]
world.live = {"big_fr": {"game": "Chess", "viewers": 9000}, "small_de": {"game": "Sims", "viewers": 10, "language": "DE"},
              "mid_en": {"game": "Chess", "viewers": 500, "language": "EN"}, "lists_it": {"game": "Chess", "viewers": 3, "campaigns": ["ball"]},
              "elsewhere": {"game": "Mistwood", "viewers": 99999, "language": "DE"}}
mine = [followed("mine1", "Mistwood"), followed("mine2", "Mistwood")]
scene(mine)
seen = play(5)
assert set(seen) == {"lists_it", "mine1", "mine2"} and seen["lists_it"] >= 4 and seen["mine1"] == 5, seen
s = next(x for x in slots.slots() if x["name"] == "lists_it")
assert s["guest"] is True and s["reason"] == "drops" and s["drop"] == {"campaign": "Campaign ball", "name": "Prize ball", "required": 20, "minutes": int(hunter.hunt("ball")["minutes"]), "guess": True}, s
h = hunt("ball")
assert h == {"state": "watching", "channel": "lists_it", "minutes": h["minutes"], "until": None} and 3 <= h["minutes"] <= 5, h
state = mc.read_json(str(run.STATE))
assert [r["name"] for r in state["streamers"]] == ["mine1", "mine2"], "a guest is not in the channel list"
guest = next(s for s in miner.streamers if s.guest)
assert guest.irc_chat is None and not guest.settings.make_predictions and not guest.settings.follow_raid and guest.settings.chat == ChatPresence.NEVER
assert [m for m in messages if "watching lists_it for Prize ball (Campaign ball)" in m[1]] and not [m for m in messages if "Online" in m[1]]
ok("finds a participating channel, prefers one that lists the campaign, watches it as a guest in the slot of the rule DROPS")

del world.live["lists_it"]
seen = play(8)
assert seen.get("small_de", 0) >= 4, seen
assert any("lists_it is offline" in m[1] for m in messages)
world.live["small_de"]["game"] = "Mistwood"
seen = play(8)
assert seen.get("mid_en", 0) >= 3 and hunt("ball")["minutes"] > 10, (seen, hunt("ball"))
ok("offline or another game: moves on, German before English before the rest, the minutes add up")

refused.add("mid_en")
seen = play(8)
assert seen.get("big_fr", 0) >= 3 and "mid_en" not in {s["name"] for s in slots.slots()}, seen
ok("playback refused: moves on")

assert hunter.wanted() == ["big_fr", "lists_it", "mid_en", "small_de"] == mc.read_json(str(run.STATE))["wanted_guests"], hunter.wanted()
assert drop_hunter.DropHunter(run, status).wanted() == hunter.wanted(), "lost in a restart"
status.hunter, df.hunter, slots.hunted = hunter, hunter.allowed, hunter.reward
change(skip=["ball"])
assert hunter.wanted() == []
change(skip=[])
hunter.hunts["ball"]["ends_at"], end = CLOCK[0] - 1, hunter.hunts["ball"]["ends_at"]
assert hunter.wanted() == []
hunter.hunts["ball"]["ends_at"] = end
ok("the panel lists guests as long as their reward is to be had, also after a restart")

world.completed.append("ball")
play(20)
status.load_inventory(miner.twitch), status.write(miner)
earned, = mc.read_json(str(status.file))["earned"]
where = {w["channel"]: w["minutes"] for w in earned["watched"]}
assert set(where) == {"lists_it", "small_de", "mid_en", "big_fr"} and all(1 <= m <= 20 for m in where.values()), where
assert list(where.values()) == sorted(where.values(), reverse=True)
assert drop_hunter.DropHunter(run, status).watched("ball") == earned["watched"], "lost in a restart"
status.hunter, df.hunter, slots.hunted = hunter, hunter.allowed, hunter.reward
ok("an earned reward tells where it was watched, also after a restart")
assert hunter.wanted() == [] == mc.read_json(str(run.STATE))["wanted_guests"]
assert hunter.target is None and "ball" not in hunter.hunts and not any(s.is_online for s in miner.streamers if s.guest)
status.write(miner)
assert mc.read_json(str(status.file))["available"] == [] and {s["name"] for s in slots.slots()} == {"mine1", "mine2"}
ok("completed: looked up in the inventory, the slot goes back to my channels")

# --- Points of guests -----------------------------------------------------
guest = hunter.known["big_fr"]
guest.update_history("WATCH", 10), guest.update_history("CLAIM", 50)
run.state.set(started=CLOCK[0])
book = Ledger(run.CONFIG / "points")
book.update(mc.read_json(str(run.STATE)), "Europe/Berlin")
rows = book.rows(None)[0]
assert rows["big_fr"] == {"watch": [10, 1], "claim": [50, 1]} and book.now["guests"] == ["big_fr"], rows
new = followed("big_fr", online=False)
new.channel_points = 560
old = run.release_guest("big_fr")
new.history = old.history
with run.state.lock:
    miner.streamers.append(new), miner.original_streamers.append(500)
new.update_history("WATCH", 10)
new.channel_points = 570
run.state.write()
book.update(mc.read_json(str(run.STATE)), "Europe/Berlin")
assert book.rows(None)[0]["big_fr"] == {"watch": [20, 2], "claim": [50, 1]} and book.now["guests"] == []
ok("guest points are booked and marked, following the channel later does not count anything twice")

# --- Twitch names the progress --------------------------------------------
world = World()
world.campaigns = {"named": {"game": "Chess", "minutes": [20]}}
world.rewards = [{**world.reward("named", 20, categories=["Chess"]), "rewards": [{**world.reward("named", 20)["rewards"][0], "name": "Drop named 20"}]}]
world.live = {f"n{i}": {"game": "Chess", "viewers": 100 - i, "campaigns": ["named"]} for i in range(4)}
scene()
counted = [0]


def slowly(until):
    """Twitch counts every second minute, until it stops."""
    def each(seen):
        counted[0] = min(until, sum(seen.values()) / 2)
        df.set_session("d-named-20", int(counted[0]), 20)
    return each


seen = play(36, slowly(17))
assert set(seen) == {"n0"} and hunter.streamer.username == "n0", (seen, messages)
ok("as long as the progress moves, the hunter stays, even far beyond the required minutes")
seen = play(9, lambda seen: df.set_session("d-named-20", 17, 20))
assert "n1" in seen and any("Twitch stopped counting on n0 at 17 minutes" in m[1] for m in messages), (seen, messages)
seen = play(9, lambda seen: df.set_session("d-named-20", 17, 20))
assert "n2" in seen, (seen, messages)
ok("if the progress stands still for 8 minutes, another channel gets its turn")

# --- A quest: Twitch keeps the progress apart ------------------------------
world = World()
world.rewards = [world.reward("evo", 20, categories=["Chess"])]
world.live = {f"n{i}": {"game": "Chess", "viewers": 100 - i} for i in range(4)}
scene()


def group(key, name, minutes, game="Chess", **own):
    return {"id": key, "name": name, "rewards": [{"name": name}], "self": {"status": "IN_PROGRESS", "currentMinutesWatched": minutes, **own},
            "progressCriteria": {"requirements": {"minutesWatched": 20}, "categories": [{"id": game, "displayName": game}]}}


def twitch_says(*groups, kind="ViewerRewardDropInventory"):
    campaigns = [{"id": "another-id", "name": "Campaign evo", "rewardGroups": list(groups)}]
    world.quests = {kind: {"data": {"channelDropCampaignsProgress": campaigns} if kind.startswith("DropChannel")
                                   else {"currentUser": {"inventory": {"viewerRewardDropCampaignsInProgress": campaigns}}}}}


play(2)
twitch_says(group("g1", "Prize evo", 0), kind="DropChannelCampaignsProgress")
status.load_sessions(miner)
assert hunter.reward(hunter.streamer) == {"campaign": "Campaign evo", "name": "Prize evo", "required": 20, "minutes": 0, "guess": False}
assert ("DropChannelCampaignsProgress", None) in world.asked
twitch_says(group("g1", "Prize evo", 4), group("g2", "Haunter", 9), group("g3", "Elsewhere", 19, "Sims"))
world.asked.clear()
status.load_sessions(miner)
assert hunter.reward(hunter.streamer) == {"campaign": "Campaign evo", "name": "Haunter", "required": 20, "minutes": 9, "guess": False}
assert ("DropChannelCampaignsProgress", None) not in world.asked and hunt("evo")["minutes"] == 9
ok("the panel shows the part of the reward that is being filled, with the minutes of Twitch")


def quests_move(seen):
    done = int(sum(seen.values()) / 2)
    twitch_says(group("g1", "Prize evo", min(20, 4 + done)), group("g2", "Haunter", min(20, 9 + done)))
    status.load_sessions(miner)


seen = play(34, quests_move)
assert set(seen) == {"n0"} and hunter.target is None and hunt("evo")["state"] == "resting", (seen, messages)
assert any("Prize evo (Campaign evo) is watched in full for now" in m[1] for m in messages) and not play(5)
assert hunter.wanted() == ["n0"], "a finished day is not yet the reward"
ok("it stays until every part is full, then the reward rests")
twitch_says(group("g1", "Prize evo", 0))
status.load_sessions(miner), quests.load_account(miner.twitch)
assert hunter.streamer is None and play(2) and hunt("evo")["state"] == "watching"
ok("and goes on as soon as Twitch opens it again")
world.rewards.append({**world.reward("evo2", 20, categories=["Chess"]), "name": "Campaign evo"})
twitch_says(group("g1", "Prize evo", 20))
status.load_offers(miner.twitch), quests.load_account(miner.twitch)
play(3)
assert hunt("evo")["state"] == "resting" and hunt("evo2")["state"] == "watching", (hunt("evo"), hunt("evo2"))
ok("another campaign with the same name is not taken for full")
hunter.hunts["evo"]["resting"] = True
hunter.saved = None
hunter.save()
assert drop_hunter.DropHunter(run, status).hunts["evo"]["paused_until"] is None
world.rewards.pop()
status.load_offers(miner.twitch)
scene()
twitch_says(group("g1", "Prize evo", 5))
quests.load_account(miner.twitch)
seen = play(12, lambda seen: status.load_sessions(miner))
assert len(seen) == 2 and any("not completed after" in m[1] for m in messages), (seen, messages)
ok("a quest that does not move sends the hunter to another channel")
quests._answers.clear()

# --- Not a word about it: three channels, then a break --------------------
world = World()
world.rewards = [world.reward("ghost", 20, categories=["Chess"])]
world.live = {f"c{i}": {"game": "Chess", "viewers": 100 - i} for i in range(9)}
scene()
order = []
play(125, lambda seen: order.extend(n for n in seen if n not in order))
assert order == ["c0", "c1", "c2"] and hunter.target is None, order
h = hunt("ghost")
assert h["state"] == "paused" and abs(h["until"] - CLOCK[0] - 12 * 3600) < 40 * 60, h
assert sum("trying another channel" in m[1] for m in messages) == 2 and sum("did not work out, pausing for 12 hours" in m[1] for m in messages) == 1
assert not play(60)
CLOCK[0] += 12 * 3600
seen = play(5)
assert len(seen) == 1 and hunt("ghost")["state"] == "watching", seen
ok("not completed after the minutes plus 10: two more channels, then a pause of 12 hours, then again")
assert sum(1 for k, _ in world.asked if k == "DropHunter") < 60, "one search every 5 minutes at most"

# --- A reward that only opens after another one ---------------------------
scene()
play(125)
assert hunt("ghost")["state"] == "paused" and hunter.hunts["ghost"]["resting"] == "unlisted"
world.quests = {"ViewerRewardDropInventory": {"data": {"currentUser": {"inventory": {"viewerRewardDropCampaignsInProgress": [
    {"id": "ghost", "name": "Campaign ghost", "rewardGroups": [group("g9", "Next one", 0)]}]}}}}}
quests.load_account(miner.twitch)
assert play(1) and hunt("ghost")["state"] == "watching"
hunter.pause(hunter.target, hunter.hunt("ghost"))
quests.load_account(miner.twitch)
assert not play(3) and hunt("ghost")["state"] == "paused", "a listed reward that does not move keeps its pause"
quests._answers.clear()
world.quests = {}
scene()
play(5)
seen = {hunter.streamer.username: 5}
ok("a pause ends when Twitch lists the reward for the first time")

# --- Restart --------------------------------------------------------------
before, where = hunt("ghost")["minutes"], next(iter(seen))
world.live["bigger"] = {"game": "Chess", "viewers": 10**6, "language": "DE", "campaigns": ["ghost"]}
scene(keep=True)
seen = play(3)
assert set(seen) == {where} and hunt("ghost")["minutes"] >= before + 2, (seen, where)
ok("after a restart it goes on with the same channel and the same minutes")

# --- Order of precedence --------------------------------------------------
world = World()
world.rewards = [world.reward("ball", 20, categories=["Chess"])]
world.live = {"stranger": {"game": "Chess", "viewers": 9000, "language": "DE"}, "dropper": {"game": "Sims", "viewers": 1, "campaigns": ["k"]}}
world.campaigns = {"k": {"game": "Sims", "minutes": [60]}}
mine = [followed("a", "Mistwood"), followed("dropper", "Sims")]
scene(mine)
mine[1].stream._Stream__last_update = 0
miner.twitch.update_stream(mine[1], force=True)
seen = play(3)
assert "stranger" not in seen and seen["dropper"] > 2 and hunt("ball")["state"] == "waiting", (seen, hunt("ball"))
ok("a followed channel with a drop goes first")
for s in mine:
    s.stream.campaigns_ids, s.stream.watch_streak_missing = [], True
df._campaigns.clear(), df._with_drops.clear()
seen = play(3)
assert set(seen) == {"a", "dropper"} and hunt("ball")["state"] == "waiting", seen
mine[0].stream.watch_streak_missing = False
mine[1].stream.minute_watched = 0
seen = play(3)
assert seen.get("stranger", 0) >= 2 and seen["dropper"] >= 2, seen
ok("pending streaks are never pushed aside, one free slot is enough")
scene(mine, rules=("DROPS", "STREAK", "ORDER"))
for s in mine:
    s.stream.watch_streak_missing, s.stream.minute_watched = True, 0
assert set(play(3)) == {"a", "dropper"}, "not even if DROPS comes before STREAK"
scene(mine, rules=("ORDER", "DROPS"))
assert "stranger" not in play(3) and hunt("ball")["state"] == "waiting"
scene(mine, rules=("ORDER",))
assert "stranger" not in play(3) and hunt("ball")["state"] == "off"
ok("the order of the rules decides, without the rule DROPS there is no hunt")

own = followed("own_chess", "Chess")
scene([followed("a", "Mistwood"), followed("b", "Mistwood"), own])
seen = play(4)
assert seen.get("own_chess", 0) >= 3 and "stranger" not in seen and hunt("ball")["channel"] == "own_chess", seen
assert not next(x for x in slots.slots() if x["name"] == "own_chess")["guest"]
ok("a followed channel in the right category is taken before a stranger")

# --- Rewards bound to a channel -------------------------------------------
world = World()
world.rewards = [world.reward("bound", 15, channels=["Star_One", "star_two"], game="Sims")]
world.live = {"star_one": {"game": "Chess", "viewers": 5}, "somebody": {"game": "Sims", "viewers": 9000}}
scene([followed("a", "Mistwood")])
assert set(play(6)) == {"a"} and hunt("bound")["state"] == "waiting"
world.live["star_two"] = {"game": "Sims", "viewers": 5}
seen = play(8)
assert seen.get("star_two", 0) >= 2 and "somebody" not in seen and "star_one" not in seen, seen
ok("a reward bound to a channel is only hunted there, once it is live with the right game")

# --- Settings -------------------------------------------------------------
change(skip=["bound"])
assert set(settled(2)) == {"a"} and hunt("bound")["state"] == "skipped" and hunter.target is None
change(skip=[])
assert play(8).get("star_two")
change(enabled=False)
assert set(settled(2)) == {"a"} and hunt("bound")["state"] == "off"
change(enabled=True)
run.state.applier.active["blacklist"] = ["star_two"]
assert set(settled(8)) == {"a"}
ok("skipping, switching off and ignored channels take effect right away")
world.rewards = [world.reward("riddle", 45), world.reward("typo", 20, categories=["Chezz"]), world.reward("list", 20, categories=["Atlantis", "Dr. Mario and Sims"])]
scene([followed("a", "Mistwood")])
seen = play(4)
assert hunt("riddle")["state"] == "impossible" and hunt("typo")["state"] == "searching" and hunt("list")["state"] == "watching" and seen.get("star_two") or seen.get("somebody"), (seen, hunt("list"))
ok("says what it cannot do, and copes with lists written by people")

# --- Campaigns of chosen games --------------------------------------------
world = World()
world.campaigns = {"g1": {"game": "Sims", "minutes": [30, 60]}, "other": {"game": "Chess", "minutes": [30]}, "paid": {"game": "Sims", "minutes": [30], "subs": 1}}
world.live = {"sim1": {"game": "Sims", "viewers": 50, "campaigns": ["other", "g1", "paid"]}, "sim2": {"game": "Sims", "viewers": 5, "campaigns": ["g1"]}, "chess": {"game": "Chess", "viewers": 5, "campaigns": ["other"]}}
scene([followed("a", "Mistwood")], games=["sims", "Atlantis", "Dr. Mario"])
world.games.add("sims")
for c in world.live.values():
    c["game"] = "sims" if c["game"] == "Sims" else c["game"]
for c in world.campaigns.values():
    c["game"] = "sims" if c["game"] == "Sims" else c["game"]
seen = play(4)
status.write(miner)
data = mc.read_json(str(status.file))
assert seen.get("sim1", 0) >= 2, (seen, messages)
row, = data["available"]
assert row == {**row, "id": "g1", "kind": "campaign", "campaign": "Campaign g1", "reward": "Drop g1 30", "required": 30, "categories": ["sims"], "channels": []}, row
assert row["hunt"]["state"] == "watching" and row["ends_at"] == 4070908800
assert data["games"] == [{"name": "sims", "state": "open"}, {"name": "Atlantis", "state": "not_found"}, {"name": "Dr. Mario", "state": "nothing"}], data["games"]
hunted = lambda: next(x["drop"]["minutes"] for x in slots.slots() if x["name"] == "sim1")
assert hunted() == int(hunter.hunt("g1")["minutes"]) != 1
df.set_session("d-g1-30", 1)
assert hunted() == 1, "what Twitch counts goes before the hunter's own count"
df._session.clear()
play(60)
world.live["sim1"]["campaigns"] = world.live["sim2"]["campaigns"] = ["paid"]  # complete: Twitch no longer lists it
play(6)
assert hunter.target is None and "g1" in hunter.done and hunter.wanted() == []
ok("campaigns of chosen games are found and watched until they are complete, foreign and paid ones are left alone")

world.campaigns = {"g2": {"game": "Sims", "minutes": [30, 60]}}
world.live = {"sim1": {"game": "Sims", "viewers": 50, "campaigns": ["g2"]}}
scene([followed("a", "Mistwood")], games=["Sims"])
assert play(4).get("sim1", 0) >= 2 and hunter.wanted() == ["sim1"]
world.campaigns["g2"]["claimed"] = True  # still listed
play(16)
assert hunter.target is None and "g2" in hunter.done and hunter.wanted() == [], (hunter.hunts, messages[-3:])
assert not any("did not work out" in m[1] for m in messages)
ok("a campaign with every drop claimed is done, even if Twitch still lists it, and its guest leaves the list")

# --- Drops begun on a followed channel ------------------------------------
world = World()
world.campaigns = {"gun": {"game": "Chess", "minutes": [180]}, "fresh": {"game": "Chess", "minutes": [30]}}
world.live = {"mine1": {"game": "Chess", "viewers": 5, "campaigns": ["gun", "fresh"]}, "other": {"game": "Chess", "viewers": 50, "campaigns": ["gun"]},
              "none": {"game": "Chess", "viewers": 500}}
mine = followed("mine1")
mine.stream.campaigns_ids = ["gun", "fresh"]
scene([mine])
df._session.clear()
df.reachable_campaigns(miner.twitch, mine)
hunter.tick(miner)
assert hunter.started == {}, "nothing has been watched yet"
df.set_session("d-gun-180", 67, 180)
seen = play(3)
assert set(seen) == {"mine1"} and set(hunter.started) == {"gun"} and hunter.campaigns() == [], (seen, hunter.started)
world.live["mine1"]["game"] = "Mistwood"
mine.stream.game = {"id": "Mistwood", "name": "Mistwood", "displayName": "Mistwood"}
seen = play(5)
assert seen.get("other", 0) >= 3 and "none" not in seen and hunter.target["id"] == "gun", (seen, messages)
row, = [a for a in [status.write(miner), *mc.read_json(str(status.file))["available"]] if a]
assert row["id"] == "gun" and row["categories"] == ["Chess"] and row["hunt"]["state"] == "watching" and row["hunt"]["minutes"] == 67, row
ok("a drop begun on a followed channel is finished elsewhere when that channel changes its game, others are not")

df._session.clear()  # as after a restart
world.live.pop("other")
again = drop_hunter.DropHunter(run, status)
assert set(again.started) == {"gun"} and again.status("gun")["minutes"] == 67, again.started
change(skip=["gun"])
assert again.status("gun")["state"] == "skipped"
change(skip=[])
again.started["gun"]["ends_at"] = CLOCK[0] - 1
assert again.campaigns() == []
again.remember()
assert again.started == {}
ok("it survives a restart with its minutes, can be skipped and is dropped once it has expired")

# --- Full drops, short pauses and what ends soon (issues 40 and 46) --------
def begun(minutes=118, goal=120, ends=FUTURE):
    """A drop begun on a followed channel that is offline now. Two strangers offer it."""
    global world, claims
    world, claims = World(), []
    world.campaigns = {"marbles": {"game": "Chess", "minutes": [goal], "ends": ends}}
    world.live = {n: {"game": "Chess", "viewers": 5, "campaigns": ["marbles"]} for n in ("m1", "m2")}
    df._session.clear(), df._claimed.clear()
    scene()
    hunter.started = {"marbles": {**df.row(world.campaign("marbles"), world.campaign("marbles")["timeBasedDrops"]), "wish": None, "game": "Chess",
                                  "categories": ["Chess"], "channels": [], "text": "", "minutes": minutes}}
    df.set_session(f"d-marbles-{goal}", minutes, goal)


def claiming(works):
    def claim(self):
        claims.append(CLOCK[0])
        if works:
            world.campaigns["marbles"]["claimed"] = True
    Twitch.claim_all_drops_from_inventory = claim


def iso(seconds):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(CLOCK[0] + seconds))


real_claim = Twitch.claim_all_drops_from_inventory
claiming(True)
begun()
play(4)
assert hunter.target["id"] == "marbles" and not claims
world.campaigns["marbles"]["at"] = 120  # the filter no longer calls it open, Twitch still lists it as not claimed
play(5)
assert len(claims) == 1 and hunter.target is None and "marbles" in hunter.done and hunter.campaigns() == [], (claims, messages[-3:])
assert not any("did not work out" in m[1] for m in messages)
ok("a full drop is claimed right away instead of being paused")
begun()
play(12)
assert len(claims) == 1 and "marbles" in hunter.done and not any("Twitch stopped counting" in m[1] or "did not work out" in m[1] for m in messages), (claims, messages)
ok("if Twitch stops counting at 118 of 120, the inventory is looked at before the channel is given up")
begun()
world.campaigns["marbles"]["at"] = 120
play(3)
assert len(claims) == 1 and hunter.started == {} and hunter.campaigns() == [], (claims, hunter.started)
ok("one that is full before the hunter gets there is claimed as well")
claiming(False)
begun()
play(4)
world.campaigns["marbles"]["at"] = 120
play(12)
assert len(claims) == 3 and hunter.target is None and "marbles" in hunter.done, ([c - claims[0] for c in claims], messages)
ok("a full drop that cannot be claimed does not keep the slot")

begun(ends=iso(5 * 3600))
world.live.pop("m2")
hunter.hunt("marbles").update(tries=2)
play(14)
entry = hunter.hunts["marbles"]
assert hunter.target is None and 2 * 3600 < entry["paused_until"] - CLOCK[0] < 2.5 * 3600 and entry["failed"] == {}, (entry, messages[-3:])
play(150)
assert sum("watching m1" in m[1] for m in messages) >= 2, messages
ok("a pause never lasts beyond the end of a drop, and the same channels may be tried again")
Twitch.claim_all_drops_from_inventory = real_claim

row = lambda key, hours, required=60, **more: {"id": key, "campaign": key, "reward": key, "required": required, "ends_at": hours and CLOCK[0] + hours * 3600, "categories": ["Chess"], "channels": [], **more}
hunter.status_file = SimpleNamespace(open_offers=lambda: [row("reward", 500), row("endless", None)])
hunter.campaigns = lambda: [row("later", 48), row("soon", 5), row("sooner", 3), row("hopeless", 1, 90), row("nearly", 1, 90, minutes=60)]
order = [t["id"] for t in hunter.targets(hunter.settings())]
assert order == ["nearly", "sooner", "soon", "reward", "endless", "hopeless", "later"], order
ok("what ends within a day and can still be finished goes first, everything else keeps its order")

# --- Rewards that take a subscription first -------------------------------
world = World()
text = "Buy a sub to earn a Prize great Progress Prize poke and Prize great to unlock badges Watch 20 minutes over 3 days to open a Prize great"
world.rewards = [{**world.reward("great", 20), "summary": f"In the following Categories: Chess {text}"}, {**world.reward("poke", 20, categories=["Chess"]), "instructions": text}]
world.live = {"c1": {"game": "Chess", "viewers": 50}}
scene()
hunter.hunt("great")["guests"] = ["c1"]
assert status.paid() == {"great"} and [t["id"] for t in hunter.targets(hunter.settings())] == ["poke"] and hunter.wanted() == []
status.write(miner)
poke, great = mc.read_json(str(status.file))["available"]
assert (poke["id"], poke["check"]["state"], great["id"], great["hunt"]["state"], [r["key"] for r in great["check"]["reasons"]]) == ("poke", "ok", "great", "paid", ["subscription"]), great
twitch_says(group("g1", "Prize great", 0))
world.quests["ViewerRewardDropInventory"]["data"]["currentUser"]["inventory"]["viewerRewardDropCampaignsInProgress"][0]["id"] = "great"
quests.load_account(miner.twitch)
assert status.paid() == set(), "bought: Twitch lists its progress"
quests._answers.clear()
ok("a reward that takes a subscription first is left alone until Twitch lists its progress")

# --- Twitch counts nothing: the panel says so -----------------------------
world = World()
world.rewards = [world.reward("evo", 20, categories=["Chess"])]
world.live = {f"c{i}": {"game": "Chess", "viewers": 50 - i} for i in range(4)}
scene()
days = {"repeatableTimes": 3, "resetIntervalSeconds": 86400, "shouldCompleteAllRepeatsToEarn": True}
evo = group("g1", "Prinplup", 0)
evo["progressCriteria"]["repeatableConfig"] = days
twitch_says(evo)
for q in world.quests.values():
    q["data"]["currentUser"]["inventory"]["viewerRewardDropCampaignsInProgress"][0]["id"] = "evo"


def watch(minutes):
    for _ in range(minutes):
        play(1)
        status.load_sessions(miner)
        quests.load_account(miner.twitch)
    status.write(miner)
    return mc.read_json(str(status.file))["available"][0]


row = watch(12)
assert row["check"]["reasons"] == [{"key": "choose", "name": "Prinplup", "channels": 1}], row
row = watch(25)
assert row["hunt"]["state"] == "paused" and row["check"]["reasons"][0]["channels"] == 3 and row["check"]["state"] == "you", row
assert drop_hunter.DropHunter(run, status).entry("evo")["still"]["channels"] == ["c0", "c1", "c2"], "survives a restart"
status.hunter = hunter
evo["self"]["currentMinutesWatched"] = 2
quests.load_account(miner.twitch)
status.write(miner)
assert mc.read_json(str(status.file))["available"][0]["check"]["reasons"] == []
quests._answers.clear()
ok("if Twitch counts nothing on several channels, the panel says so until it moves")

# --- Preferred languages --------------------------------------------------
world = World()
world.rewards = [world.reward("ball", 20, categories=["Chess"])]
world.live = {n: {"game": "Chess", "viewers": v, "language": n.upper()} for n, v in (("de", 5), ("en", 50), ("fr", 10), ("pl", 900))}
for languages, first in ((["de", "en"], "de"), (["en", "de"], "en"), (["ja", "fr", "en"], "fr"), ([], "pl")):
    scene(languages=languages)
    assert set(play(3)) == {first}, (languages, first)
ok("the preferred languages decide in their order, without any the most watched channel")

# --- Suggested games ------------------------------------------------------
world = World()
world.campaigns = {"g1": {"game": "Sims", "minutes": [30]}, "paid": {"game": "Chess", "minutes": [30], "subs": 1}}
world.live = {"sim": {"game": "Sims", "viewers": 5, "campaigns": ["g1"]}, "chess": {"game": "Chess", "viewers": 9, "campaigns": ["paid", "g1"]}}
asked = lambda: sum(1 for k, _ in world.asked if k == "DropGames")
scene([followed("a", "Mistwood")])
play(3)
assert asked() == 0 and hunter.suggestions() is None, "switched off nobody asks"
change(suggest=True)
assert set(play(50)) == {"a"} and asked() == 1, "a suggestion alone is not hunted"
assert hunter.suggestions() == {"state": "ok", "at": hunter.suggested["at"], "games": ["Sims"]}, hunter.suggested
status.write(miner)
assert mc.read_json(str(status.file))["suggestions"]["games"] == ["Sims"]
world.down = True
play(60)
assert hunter.suggestions()["state"] == "failed" and hunter.suggestions()["games"] == ["Sims"] and asked() <= 5
assert sum("which games have drops" in m[1] for m in messages) == 1
world.down = False
play(20)
assert hunter.suggestions()["state"] == "ok"
for odd in (None, {}, {"data": None}, {"errors": ["x"]}, {"data": {"games": None}}):
    assert drop_hunter.parse_games(odd) is None
assert drop_hunter.parse_games({"data": {"games": {"edges": [None, {"node": None}, {"node": {"displayName": "X", "streams": None}}, {"node": {"displayName": "X", "streams": {"edges": [None, {"node": {"broadcaster": None}}]}}}]}}}) == []
ok("suggested games: only when switched on, once an hour, without paid campaigns and those of other games, the list survives an outage")

# --- Trouble --------------------------------------------------------------
world = World()
world.rewards = [world.reward("ball", 20, categories=["Chess"])]
world.live = {"stranger": {"game": "Chess", "viewers": 9000}}
scene()
play(10)
world.down = True
seen = play(25)
assert seen.get("stranger", 0) > 20 and hunter.target is not None and hunter.hunts["ball"]["tries"] == 0, "no answer is not a failure"
assert sum(1 for k, _ in world.asked[-200:] if k == "Inventory") < 15
world.down = False
world.completed.append("ball")
play(5)
assert hunter.target is None and "ball" not in hunter.hunts
ok("an outage at Twitch changes nothing, the reward is looked up again later")
print("ALL OK")
