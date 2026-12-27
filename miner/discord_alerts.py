# -*- coding: utf-8 -*-
"""
Discord alerts: sends cards (see discord_card.py) instead of the plain log line, with profile picture and stream title.

Replaces Discord.send of the library. The language is the one from the settings of the panel, English for "auto".

Started in run.py.
"""
from textwrap import dedent

import discord_card
import images
import miner_config as mc
import streak_counts
from TwitchChannelPointsMiner.classes.Discord import Discord

_run = None
_cards = discord_card.Cards()


def language():
    applier = _run and _run.state.applier
    return "de" if applier and applier.active["appearance"]["language"] == "de" else "en"


def lookup(name):
    """What the miner knows about a channel beyond the log line."""
    entry = (mc.read_json(str(images.INDEX), {}) or {}).get(name) or {}
    info = {"avatar": entry.get("url") if images.allowed(entry.get("url")) else None}
    miner = _run and _run.state.miner
    streamer = next((s for s in list(miner.streamers) if s.username == name), None) if miner else None
    if streamer is None:
        return info
    info["points"] = streamer.channel_points if streamer.channel_points >= 0 else None
    info["streak"] = (streak_counts.get(name) or {}).get("count")
    if streamer.is_online:
        info.update(title=streamer.stream.title, game=streamer.stream.game_name(), viewers=streamer.stream.viewers_count)
    return info


def send(self, message, event):
    text = dedent(message)
    try:
        card = _cards.card(text, event, language(), lookup)
    except Exception:  # a line that looks different than expected must not cost the message
        card = discord_card.simple(text, event)
    if card and str(event) in self.events:
        # Raises for a deleted webhook. The caller only mentions the kind of error, never the address
        discord_card.deliver(self.webhook_api, card, text).raise_for_status()


Discord.send = send


def start(run):
    global _run
    _run = run
