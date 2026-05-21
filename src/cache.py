import hashlib
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

_DB_DIR = Path(".cache")
_DB_PATH = _DB_DIR / "llm.db"


def _ensure_db() -> sqlite3.Connection:
    _DB_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(_DB_PATH)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS cache "
        "(key TEXT PRIMARY KEY, value TEXT NOT NULL, created_at TEXT)"
    )
    conn.commit()
    return conn


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def get(key: str) -> dict | None:
    conn = _ensure_db()
    try:
        row = conn.execute(
            "SELECT value FROM cache WHERE key = ?", (key,)
        ).fetchone()
        if row is None:
            return None
        return json.loads(row[0])
    finally:
        conn.close()


def set(key: str, value: dict) -> None:
    conn = _ensure_db()
    try:
        conn.execute(
            "INSERT OR REPLACE INTO cache (key, value, created_at) VALUES (?, ?, ?)",
            (key, json.dumps(value), datetime.now(UTC).isoformat()),
        )
        conn.commit()
    finally:
        conn.close()
