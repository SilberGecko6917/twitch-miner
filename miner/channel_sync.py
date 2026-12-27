# -*- coding: utf-8 -*-
"""
Channel sync: keeps the channel list up to date while the miner is running, without a restart.

- Every CHECK_EVERY seconds the follow list is loaded from Twitch.
- Changes to the channel list in the panel take effect after a few seconds.

Several threads of the miner access the channel list by position and without a lock. So it never gets
shorter here: new channels are added, removed ones are only retired (they count as offline and trigger
nothing any more) and disappear for good with the next restart.

Started in run.py.
"""
import logging
import random
import threading
import time

import drops_filter
import miner_config as mc
from TwitchChannelPointsMiner.classes.Chat import ChatPresence, ThreadChat
from TwitchChannelPointsMiner.classes.entities.PubsubTopic import PubsubTopic
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer
from TwitchChannelPointsMiner.classes.Exceptions import StreamerDoesNotExistException
from TwitchChannelPointsMiner.classes.Settings import FollowersOrder
from TwitchChannelPointsMiner.classes.Twitch import Twitch

CHECK_EVERY = 60 * 60
AFTER_ERROR = 5 * 60

logger = logging.getLogger("TwitchChannelPointsMiner.channel_sync")

_retired = set()  # names of the retired channels


def _mute(cls, method):
    """Makes a method do nothing for retired channels."""
    original = getattr(cls, method)

    def checked(self, *args, **kwargs):
        target = self if isinstance(self, Streamer) else args[0]
        if getattr(target, "streamer", target).username in _retired:
            return None
        return original(self, *args, **kwargs)

    setattr(cls, method, checked)


class ChannelSync:
    def __init__(self, run):
        self.run = run
        self.unknown = set()  # names that do not exist on Twitch (only report them once)
        self.follows = []

    # --- What should be running? ------------------------------------------
    def settings(self):
        new, errors = mc.validate(mc.read_json(str(self.run.SETTINGS), {}) or {})
        return None if errors else new

    def load_follows(self, miner, settings):
        """Loads the follow list. False on an error, the old one stays valid then."""
        if not settings["followers"]:
            return True
        names = miner.twitch.get_followers(order=FollowersOrder[settings["followers_order"]])
        # None is an error. A list that is suddenly empty is suspicious and changes nothing either, as long as
        # there are channels. Whoever does not follow anybody yet simply keeps waiting here
        if names is None or not names and (self.follows or any(self.regular(miner))):
            return False
        self.follows = names
        return True

    @staticmethod
    def regular(miner):
        """All channels that are not retired and not guests of the drop hunter."""
        return [s for s in list(miner.streamers) if not s.guest and s.username not in _retired]

    def wanted(self, settings):
        """Channels in the right order, as when the miner starts."""
        off = set(settings["blacklist"]) | {s["username"] for s in settings["streamers"] if not s["enabled"]}
        names = [s["username"] for s in settings["streamers"]]
        if settings["followers"]:
            names += self.follows
        return [n for n in dict.fromkeys(names) if n not in off]

    # --- Applying changes -------------------------------------------------
    def retire(self, streamer):
        _retired.add(streamer.username)
        if streamer.is_online:
            streamer.is_online, streamer.offline_at = False, time.time()
        streamer.leave_chat()
        logger.info(f"Channel removed: {streamer.username}", extra={"emoji": ":heavy_minus_sign:"})

    def prepare_chat(self, miner, streamer):
        if streamer.settings.chat != ChatPresence.NEVER and streamer.irc_chat is None:
            streamer.irc_chat = ThreadChat(
                miner.username, miner.twitch.twitch_login.get_auth_token(), streamer.username)

    def add(self, miner, name, settings):
        run = self.run
        values = run.effective(settings, name)
        channel_id = miner.twitch.get_channel_id(name)

        renamed = next((s for s in miner.streamers if s.channel_id == channel_id and not s.guest), None)
        if renamed is not None:  # same channel, new name
            old = renamed.username
            renamed.username = name
            renamed.streamer_url = renamed.streamer_url.rsplit("/", 1)[0] + "/" + name
            renamed.irc_chat = None
            with run.state.lock:  # count anew, otherwise the old points end up in the ledger twice
                renamed.history = {}
                points = renamed.channel_points
                miner.original_streamers[miner.streamers.index(renamed)] = points if points >= 0 else None
            _retired.discard(old)
            self.prepare_chat(miner, renamed)
            logger.info(f"Channel renamed: {old} is now {name}")
            return renamed

        streamer = Streamer(name, settings=run.streamer_settings(values))
        streamer.channel_id = channel_id
        self.prepare_chat(miner, streamer)
        streamer.channel_points = -1
        miner.twitch.load_channel_points_context(streamer)
        if streamer.channel_points < 0:  # otherwise the whole balance would count as "earned" later
            raise RuntimeError("points not loaded")

        # Subscribe first, then add: otherwise the applier thinks for a moment that the miner is still loading
        miner.ws_pool.submit(PubsubTopic("video-playback-by-id", streamer=streamer))
        for switch, topic in run.TOPICS.items():
            if values[switch]:
                miner.ws_pool.submit(PubsubTopic(topic, streamer=streamer))
        if values["make_predictions"]:
            user = PubsubTopic("predictions-user-v1", user_id=miner.twitch.twitch_login.get_user_id())
            if str(user) not in run.topics(miner):
                miner.ws_pool.submit(user)

        start, guest = streamer.channel_points, run.release_guest(name)
        if guest is not None:  # it was watched for a drop before: go on counting
            streamer.history = guest.history
            start -= sum(h["amount"] for h in guest.history.values())
        with run.state.lock:  # both lists belong together, the panel reads them together
            miner.original_streamers.append(start)
            miner.streamers.append(streamer)
        logger.info(f"New channel: {name} ({streamer.channel_points} points)",
                    extra={"emoji": ":heavy_plus_sign:"})
        return streamer

    def sort(self, miner, wanted):
        """Puts the channels into the right order, retired ones and guests at the end."""
        ranks = {n: i for i, n in enumerate(wanted)}

        def rank(streamer):
            return len(ranks) if streamer.guest else ranks.get(streamer.username, len(ranks))

        active = [rank(s) for s in miner.streamers if rank(s) < len(ranks)]
        if active != sorted(active):
            with self.run.state.lock:
                pairs = sorted(zip(miner.streamers, miner.original_streamers), key=lambda p: rank(p[0]))
                # Same length, same list object: no thread reaches into the void
                miner.original_streamers[:] = [start for _, start in pairs]
                miner.streamers[:] = [s for s, _ in pairs]
        drops_filter.reorder(ranks)

    def reconcile(self, miner, settings):
        """Returns True if everything was applied."""
        wanted, complete = self.wanted(settings), True
        for streamer in self.regular(miner):
            if streamer.username not in wanted:
                self.retire(streamer)

        present = {s.username: s for s in miner.streamers if not s.guest}
        for name in wanted:
            if not miner.running:
                return False
            streamer = present.get(name)
            if streamer is not None and name not in _retired:
                continue
            try:
                if streamer is not None:
                    _retired.discard(name)
                    self.prepare_chat(miner, streamer)
                    logger.info(f"Channel active again: {name}", extra={"emoji": ":heavy_plus_sign:"})
                else:
                    time.sleep(random.uniform(0.3, 0.7))
                    streamer = self.add(miner, name, settings)
                    self.unknown.discard(name)
                miner.twitch.check_streamer_online(streamer)
            except StreamerDoesNotExistException:
                if name not in self.unknown:
                    self.unknown.add(name)
                    logger.info(f"Channel {name} does not exist or is banned")
            except Exception as error:  # one channel must not hold up the others
                complete = False
                logger.error(f"Channel {name} could not be added: {error!r}")
        self.sort(miner, wanted)
        self.run.start_drops(miner)
        return complete

    # --- Loop -------------------------------------------------------------
    def loop(self):
        run, tried, after, first = self.run, None, 0, True
        while True:
            time.sleep(3)
            miner = run.state.miner
            try:
                if miner is None or not miner.running or (first and not run.ready(miner)):
                    continue
                settings = self.settings()
                if settings is None:
                    continue
                listing = run.channel_list(settings)
                if listing == tried and time.time() < after:
                    continue
                tried, after = listing, time.time() + AFTER_ERROR
                loaded = self.load_follows(miner, settings)
                if not loaded:
                    logger.warning("Follow list could not be loaded, the channels stay as they are")
                    if first:
                        continue
                if self.reconcile(miner, settings) and loaded:
                    count = len(self.wanted(settings))
                    if first:
                        logger.info(
                            f"Channel sync active: {count} channels, follow list is checked every {CHECK_EVERY // 60} minutes"
                            if count else
                            "No channels yet: the miner waits until you follow somebody on Twitch or add a channel in the panel",
                            extra={"emoji": ":arrows_counterclockwise:"})
                    first, after = False, time.time() + (CHECK_EVERY if count else AFTER_ERROR)
            except Exception:
                after = time.time() + AFTER_ERROR
                logger.exception("Channel sync failed, the next attempt follows")


def start(run):
    """run is the loaded module run.py."""
    for name in ("check_streamer_online", "make_predictions", "update_raid", "claim_moment",
                 "contribute_to_community_goals"):
        _mute(Twitch, name)
    _mute(Streamer, "toggle_chat")

    # The panel should not show retired channels any more ...
    rows = run.State._streamers
    run.State._streamers = lambda self: [r for r in rows(self) if r["name"] not in _retired]
    run.retired = _retired.__contains__

    # ... nor ask for a restart after changes to the channel list
    parts = run.restart_part
    run.channel_list = lambda settings: parts(settings)["channels"]
    run.restart_part = lambda settings: {k: v for k, v in parts(settings).items() if k != "channels"}

    threading.Thread(target=ChannelSync(run).loop, name="Channel sync", daemon=True).start()
