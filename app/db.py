from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "hbkmi.db"


def get_db_path() -> Path:
    return Path(os.environ.get("HBKMI_DB_PATH", str(DEFAULT_DB_PATH)))


@contextmanager
def get_conn(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    path = db_path or get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    with get_conn(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS teams (
                id INTEGER PRIMARY KEY,
                position INTEGER NOT NULL,
                name TEXT NOT NULL,
                member_ids TEXT NOT NULL,
                hitster_score INTEGER NOT NULL,
                hitster_reason TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS pc_guesses (
                question_id INTEGER NOT NULL,
                team_id INTEGER NOT NULL,
                guess INTEGER,
                PRIMARY KEY (question_id, team_id)
            );

            CREATE TABLE IF NOT EXISTS kahoot_ranks (
                rank INTEGER PRIMARY KEY,
                player_id TEXT NOT NULL UNIQUE
            );

            CREATE TABLE IF NOT EXISTS bonus_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                team_id INTEGER NOT NULL,
                delta INTEGER NOT NULL,
                reason TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        defaults = {
            "hitster_frozen": "0",
            "hitster_order": "[]",
            "kahoot_mode": "balanced",
            "chaise_enabled": "0",
            "chaise_eliminated": "[]",
            "pc_revealed": "{}",
            "pc_camille": "{}",
        }
        for key, val in defaults.items():
            conn.execute("INSERT OR IGNORE INTO meta (key, value) VALUES (?, ?)", (key, val))


def get_meta(conn: sqlite3.Connection, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_meta(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )


def get_meta_json(conn: sqlite3.Connection, key: str, default: Any) -> Any:
    raw = get_meta(conn, key, "")
    if not raw:
        return default
    return json.loads(raw)


def set_meta_json(conn: sqlite3.Connection, key: str, value: Any) -> None:
    set_meta(conn, key, json.dumps(value, ensure_ascii=False))


def reset_all_from_hitster(conn: sqlite3.Connection) -> None:
    """Reset Hitster and wipe all downstream games (teams, points communs, kahoot, chaise, bonus)."""
    set_meta(conn, "hitster_frozen", "0")
    set_meta_json(conn, "hitster_order", [])
    set_meta(conn, "chaise_enabled", "0")
    set_meta_json(conn, "chaise_eliminated", [])
    set_meta_json(conn, "pc_revealed", {})
    set_meta_json(conn, "pc_camille", {})
    conn.execute("DELETE FROM teams")
    conn.execute("DELETE FROM pc_guesses")
    conn.execute("DELETE FROM kahoot_ranks")
    conn.execute("DELETE FROM bonus_entries")


def now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
