"""SQLite store for nudge logging and history."""
import sqlite3
from typing import Optional
import config


def _conn() -> sqlite3.Connection:
    return sqlite3.connect(config.DB_PATH)


def init_db() -> None:
    with _conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS nudges (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     TEXT NOT NULL,
                contact     TEXT,
                company     TEXT,
                nudge_type  TEXT NOT NULL,
                message     TEXT NOT NULL,
                sent_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                acked       INTEGER DEFAULT 0
            )
        """)
        conn.commit()


def log_nudge(
    user_id: str,
    contact: str,
    company: str,
    nudge_type: str,
    message: str,
) -> int:
    """Insert a nudge record and return its id."""
    with _conn() as conn:
        cur = conn.execute(
            "INSERT INTO nudges (user_id, contact, company, nudge_type, message) VALUES (?,?,?,?,?)",
            (user_id, contact, company, nudge_type, message),
        )
        conn.commit()
        return cur.lastrowid


def get_history(user_id: str, limit: int = 20) -> list[tuple]:
    with _conn() as conn:
        cur = conn.execute(
            """SELECT id, contact, company, nudge_type, message, sent_at, acked
               FROM nudges WHERE user_id = ?
               ORDER BY sent_at DESC LIMIT ?""",
            (user_id, limit),
        )
        return cur.fetchall()


def acknowledge(nudge_id: int) -> None:
    with _conn() as conn:
        conn.execute("UPDATE nudges SET acked = 1 WHERE id = ?", (nudge_id,))
        conn.commit()
