"""Istoricul: instantanee comprimate în SQLite, păstrate 14 zile."""
from __future__ import annotations

import gzip
import json
import sqlite3
import time
from pathlib import Path

KEEP = 14 * 86400


class History:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("CREATE TABLE IF NOT EXISTS snapshot("
                        "layer TEXT, ts INTEGER, body BLOB, PRIMARY KEY(layer, ts)) WITHOUT ROWID")
        self.last: dict[str, float] = {}

    def add(self, layer: str, payload: dict, every: int) -> None:
        now = time.time()
        if not every or now - self.last.get(layer, 0) < every:
            return
        self.last[layer] = now
        body = gzip.compress(json.dumps(payload, ensure_ascii=False).encode(), 6)
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO snapshot VALUES(?,?,?)", (layer, int(now), body))
            self.db.execute("DELETE FROM snapshot WHERE ts < ?", (int(now) - KEEP,))

    def summary(self) -> dict:
        rows = self.db.execute("SELECT layer, COUNT(*), MIN(ts), MAX(ts) FROM snapshot GROUP BY layer")
        return {layer: {"snapshots": n, "from": a, "to": b} for layer, n, a, b in rows}

    def close(self) -> None:
        self.db.close()
