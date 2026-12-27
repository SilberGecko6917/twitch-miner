"""Liest das Protokoll des Miners (events.jsonl) und merkt sich, was schon gelesen ist.

Der Miner hängt Zeilen an und kürzt die Datei ab und zu, indem er sie ersetzt.
Gelesen wird deshalb nur, was seit dem letzten Mal dazugekommen ist.
"""
import json
import os
import threading
from bisect import bisect_right

KEEP = 8000  # etwas mehr, als der Miner je in der Datei lässt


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
        end = data.rfind(b"\n") + 1  # die letzte Zeile wird vielleicht gerade geschrieben
        self.offset += end
        for line in data[:end].splitlines():
            try:
                row = json.loads(line)
                number, _, _ = row["id"], row["t"], row["msg"]
            except (ValueError, KeyError, TypeError):
                continue
            if self.ids and number <= self.ids[-1]:  # Protokoll wurde neu angelegt
                self.rows, self.ids = [], []
            self.rows.append(row)
            self.ids.append(number)
        del self.rows[:-KEEP], self.ids[:-KEEP]

    def after(self, number=0, limit=None):
        """Einträge mit größerer Nummer, die ältesten zuerst."""
        with self.lock:
            self._refresh()
            rows = self.rows[bisect_right(self.ids, number):]
        return rows[-limit:] if limit else rows

    def last_id(self):
        with self.lock:
            self._refresh()
            return self.ids[-1] if self.ids else 0
