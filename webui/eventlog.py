"""Reads the miner's log (events.jsonl) and remembers what it has already read.

The miner appends lines and now and then shortens the file by replacing it.
So only what was added since the last time is read.
"""
import json
import os
import threading
from bisect import bisect_right

KEEP = 8000  # a bit more than the miner ever leaves in the file


class EventLog:
    def __init__(self, file):
        self.file = file
        self.lock = threading.Lock()
        self._forget()

    def _forget(self):
        self.inode, self.offset, self.head = None, 0, b""
        self.rows, self.ids = [], []

    def _refresh(self):
        try:
            f = open(self.file, "rb")
        except FileNotFoundError:
            return self._forget()
        with f:
            info = os.fstat(f.fileno())
            head = f.read(64)
            if (info.st_ino != self.inode or info.st_size < self.offset
                    or head[:len(self.head)] != self.head):
                self._forget()
                self.inode = info.st_ino
            self.head = head
            if info.st_size == self.offset:
                return
            f.seek(self.offset)
            data = f.read()
        end = data.rfind(b"\n") + 1  # the last line may still be in the making
        self.offset += end
        for line in data[:end].splitlines():
            try:
                row = json.loads(line)
                number, _, _ = row["id"], row["t"], row["msg"]
            except (ValueError, KeyError, TypeError):
                continue
            if self.ids and number <= self.ids[-1]:  # the log started over
                self.rows, self.ids = [], []
            self.rows.append(row)
            self.ids.append(number)
        del self.rows[:-KEEP], self.ids[:-KEEP]

    def after(self, number=0, limit=None):
        """Entries with a higher number, oldest first."""
        with self.lock:
            self._refresh()
            rows = self.rows[bisect_right(self.ids, number):]
        return rows[-limit:] if limit else rows

    def last_id(self):
        with self.lock:
            self._refresh()
            return self.ids[-1] if self.ids else 0
