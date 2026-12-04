"""Tiny SQLite store of everyone who has used the bot (for broadcasts)."""

import os
import sqlite3
import time
from contextlib import closing

DB_PATH = os.getenv("DB_PATH", os.path.join(os.path.dirname(__file__), "bloomora.db"))


def _connect(path: str | None = None) -> sqlite3.Connection:
    return sqlite3.connect(path or DB_PATH)


def init_db(path: str | None = None) -> None:
    with closing(_connect(path)) as db, db:
        db.execute(
            """CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                first_name TEXT,
                username TEXT,
                joined REAL NOT NULL,
                active INTEGER NOT NULL DEFAULT 1
            )"""
        )


def add_user(
    user_id: int,
    first_name: str | None = None,
    username: str | None = None,
    path: str | None = None,
) -> None:
    """Insert a user, or refresh their details and mark them active again."""
    with closing(_connect(path)) as db, db:
        db.execute(
            """INSERT INTO users (user_id, first_name, username, joined)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(user_id) DO UPDATE SET
                 first_name = excluded.first_name,
                 username = excluded.username,
                 active = 1""",
            (user_id, first_name, username, time.time()),
        )


def deactivate_user(user_id: int, path: str | None = None) -> None:
    with closing(_connect(path)) as db, db:
        db.execute("UPDATE users SET active = 0 WHERE user_id = ?", (user_id,))


def active_user_ids(path: str | None = None) -> list[int]:
    with closing(_connect(path)) as db:
        rows = db.execute(
            "SELECT user_id FROM users WHERE active = 1 ORDER BY joined"
        ).fetchall()
    return [row[0] for row in rows]


def counts(path: str | None = None) -> tuple[int, int]:
    """Return (active users, all users ever seen)."""
    with closing(_connect(path)) as db:
        active, total = db.execute(
            "SELECT COALESCE(SUM(active), 0), COUNT(*) FROM users"
        ).fetchone()
    return int(active), int(total)
