# -*- coding: utf-8 -*-
"""
Streak rescue: makes up for missed streams, so that a watch streak does not end.

Twitch keeps a streak if you watch 5 seconds of a clip or 5 minutes of the video of the missed stream within
24 hours (https://help.twitch.tv/s/article/recover-watch-streaks). This does not add to the streak and earns no points.
streak_counts.py knows which streams were missed. Only Twitch's own answer counts as a success: the stream has to
disappear from its list.

Clips come first, they are quick. A video takes a few minutes and waits while a drop is being watched, so that it
cannot take the drop's minutes. A live channel is left to the normal watching unless time is running out.

Follows the setting "Keep watch streaks" (watch_streak). The requests and events are known from
https://github.com/FueledByRedBull/Twitch-Miner-Rust (GPL-3.0). Started in run.py.
"""
import logging
import secrets
import threading
import time
from base64 import b64encode
from json import dumps

import requests

import slots
import streak_counts
from TwitchChannelPointsMiner.classes.Settings import Settings

PAUSE = 60               # seconds between two rounds, one channel per round
RETRY = 3600             # a clip or a video may still turn up
ATTEMPTS = 3             # playing something that Twitch does not count: this often per stream
URGENT = 2 * 3600        # so close to the end nothing is waited for any more
PAGES = 3                # of clips, 20 each
CLIPS = 3                # different clips per attempt
CLIP_SECONDS = 5
VIDEO_MINUTES = 7        # Twitch asks for 5
CHECKS = (3, 10)         # seconds until Twitch has counted
SPADE = "https://spade.twitch.tv/track"  # where the events go if the channel was not live yet
CLIPS_QUERY = ("ClipsCards__User", "1cd671bfa12cec480499c087319f26d21925e9695d1f80225aae6a4354f23088")
VIDEOS_QUERY = ("FilterableVideoTower_Videos", "67004f7881e65c297936f32c75246470629557a393788fb5a69d6d9a25a8fd5f")

logger = logging.getLogger("TwitchChannelPointsMiner.streak_rescue")


class NoAnswer(Exception):
    """Twitch gave no usable answer. That says nothing about the channel."""


def drop_running():
    return any(s.get("drop") or s["reason"] == "drops" for s in slots.slots())


def belongs(node, stream):
    return bool(node) and (node.get("broadcastIdentifier") or {}).get("id") in stream


class StreakRescue:
    def __init__(self, run, counts):
        self.run, self.counts = run, counts
        self.streams = {}  # id of a missed stream -> {until, attempts, told, end}
        self.silent = False  # Twitch's silence is only reported once

    # --- What to do ---
    def _open(self, streamer):
        """The missed streams of a channel that are worth an attempt now."""
        entry, now = streak_counts.missed(streamer.username), time.time()
        if not entry or not entry["count"] or (entry["expires_at"] or 0) <= now:
            return []
        if streamer.is_online and entry["expires_at"] - now > URGENT:
            return []
        return [ids for ids in entry["missed_streams"]
                if (known := self.streams.get(ids[0], {})).get("until", 0) <= now and known.get("attempts", 0) < ATTEMPTS]

    def next(self, miner):
        """The channel whose streak ends first."""
        found = [s for s in list(miner.streamers) if not s.guest and s.channel_id and s.settings.watch_streak is True
                 and not self.run.retired(s.username) and self._open(s)]
        return min(found, key=lambda s: streak_counts.missed(s.username)["expires_at"], default=None)

    def rescue(self, twitch, streamer):
        """Works through the missed streams of one channel."""
        if not self.counts.refresh(twitch, streamer):  # the stored numbers can be hours old
            for ids in self._open(streamer):
                self._state(streamer, ids)["until"] = time.time() + RETRY
            return
        for ids in self._open(streamer):
            state = self._state(streamer, ids)
            state["until"] = time.time() + RETRY
            try:
                kind = self._make_up(twitch, streamer, ids, state)
                self.silent = False
            except (NoAnswer, requests.RequestException) as error:
                logger.debug(f"Streak rescue of {streamer.username}: {type(error).__name__}")
                if not self.silent:
                    self.silent = True
                    logger.warning("Streak rescue: Twitch does not answer, next attempt in an hour")
                return
            if kind:
                logger.info(f"Streak of {streamer.username} saved, the missed stream was made up for with a {kind}")

    def _state(self, streamer, ids):
        now = time.time()
        for old in [i for i, s in self.streams.items() if s["end"] < now]:
            del self.streams[old]
        return self.streams.setdefault(ids[0], {
            "until": 0, "attempts": 0, "told": False, "end": streak_counts.missed(streamer.username)["expires_at"]})

    def _tell(self, state, text):
        if not state["told"]:
            state["told"] = True
            logger.info(text)

    def _make_up(self, twitch, streamer, ids, state):
        """What it worked with, "clip" or "video". None if it did not."""
        name, before = streamer.username, streak_counts.missed(streamer.username)
        clips = self._clips(twitch, name, ids)
        for clip in clips[:CLIPS]:
            self._play_clip(twitch, streamer, clip)
            if self._counted(twitch, streamer, ids, before):
                return "clip"
        video = self._video(twitch, name, ids)
        if video and drop_running() and before["expires_at"] - time.time() > URGENT:
            return None  # an attempt later on, see until
        if video and self._play_video(twitch, streamer, video, ids, before):
            return "video"
        if clips or video:
            state["attempts"] += 1
            if state["attempts"] == ATTEMPTS:
                self._tell(state, f"Streak of {name} at risk: Twitch does not count the clips and videos of the missed stream")
        else:
            self._tell(state, f"Streak of {name} at risk: there is no clip or video of the missed stream so far")
        return None

    def _counted(self, twitch, streamer, ids, before):
        for seconds in CHECKS:
            time.sleep(seconds)
            if self.counts.refresh(twitch, streamer):
                now = streak_counts.missed(streamer.username)
                if not any(set(ids) & set(other) for other in now["missed_streams"]):
                    return now["count"] >= before["count"]  # otherwise the streak has just ended
        return False

    # --- Asking Twitch ---
    @staticmethod
    def _ask(twitch, query, variables, part):
        answer = twitch.post_gql_request({
            "operationName": query[0], "variables": variables,
            "extensions": {"persistedQuery": {"version": 1, "sha256Hash": query[1]}}})
        data = (answer or {}).get("data")
        if not isinstance(data, dict) or "user" not in data:
            raise NoAnswer
        found = (data["user"] or {}).get(part) or {}
        return found.get("edges") or [], (found.get("pageInfo") or {}).get("hasNextPage") is True

    def _clips(self, twitch, name, ids):
        """Clips of the missed stream. The last day can end just before it, then the week helps."""
        for period in ("LAST_DAY", "LAST_WEEK"):
            found, cursor = [], None
            for _ in range(PAGES):
                edges, more = self._ask(twitch, CLIPS_QUERY, {
                    "login": name, "limit": 20, "criteria": {"filter": period}, "cursor": cursor}, "clips")
                found += [e["node"] for e in edges if belongs(e.get("node"), ids)]
                cursor = edges[-1].get("cursor") if edges else None
                if len(found) >= CLIPS or not more or not cursor:
                    break
            if found:
                return found
        return []

    def _video(self, twitch, name, ids):
        edges, _ = self._ask(twitch, VIDEOS_QUERY, {
            "channelOwnerLogin": name, "limit": 7, "broadcastType": "ARCHIVE", "videoSort": "TIME",
            "includePreviewBlur": False}, "videos")
        return next((e["node"] for e in edges if belongs(e.get("node"), ids)), None)

    # --- Watching ---
    @staticmethod
    def _send(twitch, streamer, event, properties):
        payload = dumps([{"event": event, "properties": properties}], separators=(",", ":")).encode()
        response = requests.post(
            streamer.stream.spade_url or SPADE, data={"data": b64encode(payload).decode()},
            headers={"User-Agent": twitch.user_agent}, timeout=20,
            verify=getattr(Settings, "disable_ssl_cert_verification", False) is not True)
        if response.status_code >= 400:
            raise NoAnswer

    def _play_clip(self, twitch, streamer, clip):
        properties = {
            "location": "vod", "url": clip.get("url"), "channel_id": streamer.channel_id, "vod_type": "clip",
            "vod_id": clip.get("id"), "clip_slug": clip.get("slug"), "content_mode": "clip", "live": False,
            "minutes_logged": 0, "play_session_id": secrets.token_hex(16), "player": "site",
            "user_id": twitch.twitch_login.get_user_id(), "vod_timestamp": 0}
        self._send(twitch, streamer, "video-play", properties)
        time.sleep(CLIP_SECONDS)
        self._send(twitch, streamer, "n_second_play", {
            **properties, "platform": "web", "seconds_after_play": CLIP_SECONDS, "vod_timestamp": CLIP_SECONDS - .1})

    def _play_video(self, twitch, streamer, video, ids, before):
        for minute in range(1, VIDEO_MINUTES + 1):
            time.sleep(60)
            self._send(twitch, streamer, "minute-watched", {
                "channel_id": streamer.channel_id, "broadcast_id": None, "player": "site",
                "user_id": twitch.twitch_login.get_user_id(), "live": False, "channel": streamer.username,
                "vod_id": video.get("id"), "content_mode": "vod"})
            if minute >= 5 and self._counted(twitch, streamer, ids, before):
                return True
        return False

    def loop(self):
        while True:
            time.sleep(PAUSE)
            miner = self.run.state.miner
            try:
                if (miner is None or not miner.running or not self.run.ready(miner)
                        or getattr(miner.twitch, "login_problem", None)):
                    continue
                streamer = self.next(miner)
                if streamer is not None:
                    self.rescue(miner.twitch, streamer)
            except Exception as error:  # nice to have, must never disturb the miner
                logger.debug(f"Streak rescue: {error!r}")


def start(run, counts):
    threading.Thread(target=StreakRescue(run, counts).loop, name="Streak rescue", daemon=True).start()
