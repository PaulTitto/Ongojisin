"""SQLite persistence (swap for Azure Database for PostgreSQL in production)."""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timedelta, timezone

from .config import DATA_DIR

_DB = DATA_DIR / "ongojisin.db"
_lock = threading.Lock()
_conn = sqlite3.connect(_DB, check_same_thread=False)
_conn.row_factory = sqlite3.Row
_conn.execute(
    """CREATE TABLE IF NOT EXISTS posts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source TEXT NOT NULL,
        external_id TEXT NOT NULL,
        keyword TEXT,
        author TEXT,
        text TEXT NOT NULL,
        url TEXT,
        created_at TEXT,
        ingested_at TEXT NOT NULL,
        sentiment TEXT NOT NULL,
        score REAL NOT NULL,
        emotions TEXT NOT NULL,
        topics TEXT NOT NULL,
        provider TEXT,
        UNIQUE(source, external_id)
    )"""
)
_conn.execute("CREATE INDEX IF NOT EXISTS idx_posts_ingested ON posts(ingested_at)")
_conn.commit()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def existing_ids(source: str, ids: list[str]) -> set[str]:
    if not ids:
        return set()
    with _lock:
        q = f"SELECT external_id FROM posts WHERE source=? AND external_id IN ({','.join('?' * len(ids))})"
        return {r[0] for r in _conn.execute(q, [source, *ids])}


def insert_post(raw, analysis) -> bool:
    with _lock:
        try:
            _conn.execute(
                """INSERT INTO posts (source, external_id, keyword, author, text, url, created_at,
                   ingested_at, sentiment, score, emotions, topics, provider)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    raw.source, raw.external_id, raw.keyword, raw.author, raw.text, raw.url, raw.created_at,
                    now_iso(), analysis.sentiment, analysis.score,
                    json.dumps(analysis.emotions), json.dumps(analysis.topics), analysis.provider,
                ),
            )
            _conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False


def _row(r: sqlite3.Row) -> dict:
    d = dict(r)
    d["emotions"] = json.loads(d["emotions"])
    d["topics"] = json.loads(d["topics"])
    return d


def list_posts(limit: int = 50, source: str | None = None, sentiment: str | None = None) -> list[dict]:
    where, args = [], []
    if source:
        where.append("source=?"); args.append(source)
    if sentiment:
        where.append("sentiment=?"); args.append(sentiment)
    sql = "SELECT * FROM posts" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY id DESC LIMIT ?"
    with _lock:
        return [_row(r) for r in _conn.execute(sql, [*args, limit])]


def posts_between(start: datetime, end: datetime | None = None) -> list[dict]:
    end = end or datetime.now(timezone.utc) + timedelta(minutes=1)
    with _lock:
        rows = _conn.execute(
            "SELECT * FROM posts WHERE ingested_at >= ? AND ingested_at < ? ORDER BY ingested_at",
            (start.isoformat(), end.isoformat()),
        )
        return [_row(r) for r in rows]


def clear() -> None:
    with _lock:
        _conn.execute("DELETE FROM posts")
        _conn.commit()
