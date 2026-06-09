import os
import sqlite3
from datetime import datetime, timezone


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.abspath(os.path.join(BASE_DIR, "..", "whatsapp_agent.db"))


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS whatsapp_users (
                phone_number TEXT PRIMARY KEY,
                setup_state TEXT DEFAULT 'idle',
                llm_provider TEXT DEFAULT 'gemini',
                gemini_api_key TEXT DEFAULT '',
                openai_api_key TEXT DEFAULT '',
                tavily_api_key TEXT DEFAULT '',
                linkedin_access_token TEXT DEFAULT '',
                linkedin_urn TEXT DEFAULT '',
                linkedin_profile_url TEXT DEFAULT '',
                pending_prompt TEXT DEFAULT '',
                draft_tone TEXT DEFAULT 'Professional',
                draft_include_hashtags TEXT DEFAULT 'Yes',
                draft_web_search INTEGER DEFAULT 1,
                draft_emoji_style TEXT DEFAULT 'Standard',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        existing_columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(whatsapp_users)").fetchall()
        }
        migrations = {
            "pending_prompt": "TEXT DEFAULT ''",
            "draft_tone": "TEXT DEFAULT 'Professional'",
            "draft_include_hashtags": "TEXT DEFAULT 'Yes'",
            "draft_web_search": "INTEGER DEFAULT 1",
            "draft_emoji_style": "TEXT DEFAULT 'Standard'",
            "linkedin_profile_url": "TEXT DEFAULT ''",
        }
        for column, definition in migrations.items():
            if column not in existing_columns:
                conn.execute(
                    f"ALTER TABLE whatsapp_users ADD COLUMN {column} {definition}"
                )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS whatsapp_drafts (
                phone_number TEXT PRIMARY KEY,
                original_prompt TEXT NOT NULL,
                draft_text TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_or_create_user(phone_number: str) -> dict:
    init_db()
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM whatsapp_users WHERE phone_number = ?",
            (phone_number,),
        ).fetchone()
        if row:
            return dict(row)

        timestamp = now_iso()
        conn.execute(
            """
            INSERT INTO whatsapp_users (phone_number, created_at, updated_at)
            VALUES (?, ?, ?)
            """,
            (phone_number, timestamp, timestamp),
        )
        row = conn.execute(
            "SELECT * FROM whatsapp_users WHERE phone_number = ?",
            (phone_number,),
        ).fetchone()
        return dict(row)


def update_user(phone_number: str, **fields):
    if not fields:
        return
    fields["updated_at"] = now_iso()
    assignments = ", ".join(f"{key} = ?" for key in fields)
    values = list(fields.values()) + [phone_number]
    with _connect() as conn:
        conn.execute(
            f"UPDATE whatsapp_users SET {assignments} WHERE phone_number = ?",
            values,
        )


def save_draft(phone_number: str, original_prompt: str, draft_text: str):
    with _connect() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO whatsapp_drafts
                (phone_number, original_prompt, draft_text, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (phone_number, original_prompt, draft_text, now_iso()),
        )


def get_draft(phone_number: str) -> dict | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM whatsapp_drafts WHERE phone_number = ?",
            (phone_number,),
        ).fetchone()
        return dict(row) if row else None


def clear_draft(phone_number: str):
    with _connect() as conn:
        conn.execute(
            "DELETE FROM whatsapp_drafts WHERE phone_number = ?",
            (phone_number,),
        )
