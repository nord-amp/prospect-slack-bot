"""Database store — nudges, prospects, and prospect actions.

Uses PostgreSQL when DATABASE_URL is set (production), SQLite otherwise (local dev).
"""
import json
import sqlite3
from typing import Optional
import config

_use_pg = bool(getattr(config, "DATABASE_URL", ""))


def _conn():
    if _use_pg:
        import psycopg2
        import psycopg2.extras
        conn = psycopg2.connect(config.DATABASE_URL)
        conn.autocommit = False
        return conn

    conn = sqlite3.connect(config.DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.row_factory = sqlite3.Row
    return conn


def _dict_row(cursor, row):
    """Convert a row to a dict (for PostgreSQL compatibility)."""
    if hasattr(row, "keys"):  # sqlite3.Row
        return dict(row)
    cols = [d[0] for d in cursor.description]
    return dict(zip(cols, row))


def init_db() -> None:
    with _conn() as conn:
        # Original nudges table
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

        # Prospects surfaced to users
        conn.execute("""
            CREATE TABLE IF NOT EXISTS prospects (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id         TEXT NOT NULL,
                contact_name    TEXT NOT NULL,
                title           TEXT DEFAULT '',
                company         TEXT DEFAULT '',
                email           TEXT DEFAULT '',
                linkedin_url    TEXT DEFAULT '',
                city            TEXT DEFAULT '',
                state           TEXT DEFAULT '',
                country         TEXT DEFAULT '',
                geo             TEXT DEFAULT '',
                intent_signals  TEXT DEFAULT '',
                suggested_angle TEXT DEFAULT '',
                status          TEXT NOT NULL DEFAULT 'pending'
                                CHECK(status IN ('pending','accepted','skipped','ignored')),
                source          TEXT DEFAULT '',
                raw_data        TEXT DEFAULT '',
                message_ts      TEXT DEFAULT '',
                channel_id      TEXT DEFAULT '',
                surfaced_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                acted_at        TIMESTAMP
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_prospects_user_status ON prospects(user_id, status)")

        # Full audit trail of every button click
        conn.execute("""
            CREATE TABLE IF NOT EXISTS prospect_actions (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                prospect_id     INTEGER NOT NULL REFERENCES prospects(id),
                user_id         TEXT NOT NULL,
                action_type     TEXT NOT NULL
                                CHECK(action_type IN ('draft_email','draft_linkedin','draft_inmail','accept','skip','ignore')),
                channel         TEXT DEFAULT '',
                draft_content   TEXT,
                created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_actions_prospect ON prospect_actions(prospect_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_actions_user ON prospect_actions(user_id, created_at)")

        conn.commit()


# ── Nudges (legacy) ─────────────────────────────────────────────────────────

def log_nudge(user_id: str, contact: str, company: str, nudge_type: str, message: str) -> int:
    with _conn() as conn:
        cur = conn.execute(
            "INSERT INTO nudges (user_id, contact, company, nudge_type, message) VALUES (?,?,?,?,?)",
            (user_id, contact, company, nudge_type, message),
        )
        conn.commit()
        return cur.lastrowid


def get_history(user_id: str, limit: int = 20) -> list[sqlite3.Row]:
    with _conn() as conn:
        cur = conn.execute(
            "SELECT id, contact, company, nudge_type, message, sent_at, acked FROM nudges WHERE user_id = ? ORDER BY sent_at DESC LIMIT ?",
            (user_id, limit),
        )
        return cur.fetchall()


def acknowledge(nudge_id: int) -> None:
    with _conn() as conn:
        conn.execute("UPDATE nudges SET acked = 1 WHERE id = ?", (nudge_id,))
        conn.commit()


# ── Prospects ───────────────────────────────────────────────────────────────

def insert_prospect(
    user_id: str,
    contact_name: str,
    title: str = "",
    company: str = "",
    email: str = "",
    linkedin_url: str = "",
    city: str = "",
    state: str = "",
    country: str = "",
    geo: str = "",
    intent_signals: str = "",
    suggested_angle: str = "",
    source: str = "",
    raw_data: Optional[dict] = None,
) -> int:
    with _conn() as conn:
        cur = conn.execute(
            """INSERT INTO prospects
               (user_id, contact_name, title, company, email, linkedin_url,
                city, state, country, geo,
                intent_signals, suggested_angle, source, raw_data)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (user_id, contact_name, title, company, email, linkedin_url,
             city, state, country, geo,
             intent_signals, suggested_angle, source, json.dumps(raw_data or {})),
        )
        conn.commit()
        return cur.lastrowid


def set_prospect_message(prospect_id: int, message_ts: str, channel_id: str) -> None:
    """Store the Slack message reference so we can update the card later."""
    with _conn() as conn:
        conn.execute(
            "UPDATE prospects SET message_ts = ?, channel_id = ? WHERE id = ?",
            (message_ts, channel_id, prospect_id),
        )
        conn.commit()


def update_prospect_status(prospect_id: int, status: str) -> None:
    with _conn() as conn:
        conn.execute(
            "UPDATE prospects SET status = ?, acted_at = CURRENT_TIMESTAMP WHERE id = ?",
            (status, prospect_id),
        )
        conn.commit()


def get_prospect(prospect_id: int) -> Optional[dict]:
    with _conn() as conn:
        row = conn.execute("SELECT * FROM prospects WHERE id = ?", (prospect_id,)).fetchone()
        return dict(row) if row else None


def get_pending_prospects(user_id: str, limit: int = 5) -> list[dict]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT * FROM prospects WHERE user_id = ? AND status = 'pending' ORDER BY surfaced_at DESC LIMIT ?",
            (user_id, limit),
        )
        return [dict(r) for r in rows.fetchall()]


def get_prospects_by_message(message_ts: str, channel_id: str) -> list[dict]:
    """Get all prospects tied to a single Slack message (for card rebuilds)."""
    with _conn() as conn:
        rows = conn.execute(
            "SELECT * FROM prospects WHERE message_ts = ? AND channel_id = ?",
            (message_ts, channel_id),
        )
        return [dict(r) for r in rows.fetchall()]


def prospect_exists(user_id: str, contact_name: str, company: str) -> bool:
    """Check if we already surfaced this prospect (pending) to avoid dupes."""
    with _conn() as conn:
        row = conn.execute(
            "SELECT 1 FROM prospects WHERE user_id = ? AND contact_name = ? AND company = ? AND status = 'pending'",
            (user_id, contact_name, company),
        ).fetchone()
        return row is not None


# ── Prospect Actions ────────────────────────────────────────────────────────

def log_action(
    prospect_id: int,
    user_id: str,
    action_type: str,
    channel: str = "",
    draft_content: Optional[str] = None,
) -> int:
    with _conn() as conn:
        cur = conn.execute(
            "INSERT INTO prospect_actions (prospect_id, user_id, action_type, channel, draft_content) VALUES (?,?,?,?,?)",
            (prospect_id, user_id, action_type, channel, draft_content),
        )
        conn.commit()
        return cur.lastrowid


def get_user_action_history(user_id: str, limit: int = 20) -> list[dict]:
    with _conn() as conn:
        rows = conn.execute(
            """SELECT pa.*, p.contact_name, p.company
               FROM prospect_actions pa
               JOIN prospects p ON pa.prospect_id = p.id
               WHERE pa.user_id = ?
               ORDER BY pa.created_at DESC LIMIT ?""",
            (user_id, limit),
        )
        return [dict(r) for r in rows.fetchall()]


def get_user_stats(user_id: str, days: int = 7) -> dict:
    with _conn() as conn:
        row = conn.execute(
            """SELECT
                 COUNT(*) AS total_surfaced,
                 SUM(CASE WHEN status='accepted' THEN 1 ELSE 0 END) AS accepted,
                 SUM(CASE WHEN status='skipped' THEN 1 ELSE 0 END) AS skipped,
                 SUM(CASE WHEN status='ignored' THEN 1 ELSE 0 END) AS ignored,
                 SUM(CASE WHEN status='pending' THEN 1 ELSE 0 END) AS pending
               FROM prospects
               WHERE user_id = ? AND surfaced_at >= datetime('now', ?)""",
            (user_id, f"-{days} days"),
        ).fetchone()
        stats = dict(row) if row else {}

        drafts = conn.execute(
            """SELECT
                 SUM(CASE WHEN action_type='draft_email' THEN 1 ELSE 0 END) AS emails,
                 SUM(CASE WHEN action_type='draft_linkedin' THEN 1 ELSE 0 END) AS linkedin,
                 SUM(CASE WHEN action_type='draft_inmail' THEN 1 ELSE 0 END) AS inmail
               FROM prospect_actions
               WHERE user_id = ? AND created_at >= datetime('now', ?)""",
            (user_id, f"-{days} days"),
        ).fetchone()
        stats["drafts"] = dict(drafts) if drafts else {}

        return stats
