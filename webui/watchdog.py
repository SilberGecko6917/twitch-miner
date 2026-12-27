"""Reports when the miner itself is gone.

Everything else is checked by the miner (miner/health.py), but a miner that is not running cannot say so.
The panel runs in a container of its own, so it does that.
"""
import sys

import notify
from messages import Message

SILENT = 5 * 60  # seconds without a sign of life. Updates and restarts are quicker


class Watchdog:
    def __init__(self, started):
        self.started = started  # of the panel. After a reboot the miner needs a moment as well
        self.reported = None  # last sign of life of a miner that was reported as gone

    def check(self, state, settings, now):
        beat = state.get("heartbeat")
        if not beat:  # never ran so far
            return
        silent = now - max(beat, self.started)
        if silent > SILENT and self.reported is None and state.get("status") != "paused":
            self.reported = beat
            minutes = round((now - beat) / 60)
            self.send(f"Health check: Miner has a problem. {Message('health_offline', minutes=minutes)}", "HEALTH_PROBLEM", settings)
        elif self.reported is not None and now - beat < 30:
            minutes = max(1, round((beat - self.reported) / 60))
            self.reported = None
            self.send(f"Health check: Miner works again (problem lasted {minutes} min)", "HEALTH_OK", settings)

    @staticmethod
    def send(text, event, settings):
        print(text, file=sys.stderr, flush=True)
        failed = notify.send_alert(text, event, settings)
        if failed:
            print(f"Alert not sent: {', '.join(failed)}", file=sys.stderr, flush=True)
