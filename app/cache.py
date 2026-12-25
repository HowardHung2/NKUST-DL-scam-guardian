"""SQLite cache for paid API answers: the same input is never paid for twice.

It also logs token usage per call, so the README can report real cost.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time

from app.config import CACHE_PATH


def _db() -> sqlite3.Connection:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(CACHE_PATH)
    con.execute("CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, value TEXT, created REAL)")
    con.execute(
        "CREATE TABLE IF NOT EXISTS usage (ts REAL, model TEXT, kind TEXT, "
        "input_tokens INTEGER, output_tokens INTEGER, latency_ms INTEGER)"
    )
    return con


def make_key(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()


def get(key: str) -> dict | None:
    with _db() as con:
        row = con.execute("SELECT value FROM cache WHERE key = ?", (key,)).fetchone()
    return json.loads(row[0]) if row else None


def put(key: str, value: dict) -> None:
    with _db() as con:
        con.execute(
            "INSERT OR REPLACE INTO cache VALUES (?, ?, ?)",
            (key, json.dumps(value, ensure_ascii=False), time.time()),
        )


def log_usage(model: str, kind: str, input_tokens: int, output_tokens: int, latency_ms: int) -> None:
    with _db() as con:
        con.execute(
            "INSERT INTO usage VALUES (?, ?, ?, ?, ?, ?)",
            (time.time(), model, kind, input_tokens, output_tokens, latency_ms),
        )


def usage_summary() -> list[tuple]:
    with _db() as con:
        return con.execute(
            "SELECT model, kind, COUNT(*), SUM(input_tokens), SUM(output_tokens), AVG(latency_ms) "
            "FROM usage GROUP BY model, kind"
        ).fetchall()
