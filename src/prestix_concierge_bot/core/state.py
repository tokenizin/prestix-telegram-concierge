"""Prestix Concierge Bot - Local State Management

Stores per-user local preferences in SQLite.
Authoritative session state lives in Prestix.
"""
import sqlite3
import json
import threading
from pathlib import Path
from typing import Any
import structlog

log = structlog.get_logger()


class StateDB:
    """Simple SQLite state store for local preferences."""
    
    _local = threading.local()
    
    def __init__(self, db_path: str = "data/prestix_bot.db"):
        self.db_path = db_path
        self._ensure_db()
    
    def _ensure_db(self):
        """Ensure database and tables exist."""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        
        conn = self._get_conn()
        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_prefs (
                telegram_user_id TEXT PRIMARY KEY,
                prefs_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                telegram_user_id TEXT NOT NULL,
                state_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
        """)
        conn.commit()
    
    def _get_conn(self) -> sqlite3.Connection:
        if not hasattr(self._local, 'conn') or self._local.conn is None:
            self._local.conn = sqlite3.connect(self.db_path)
            self._local.conn.row_factory = sqlite3.Row
        return self._local.conn
    
    def get_user_prefs(self, telegram_user_id: str) -> dict[str, Any]:
        """Get user preferences."""
        conn = self._get_conn()
        row = conn.execute(
            "SELECT prefs_json FROM user_prefs WHERE telegram_user_id = ?",
            (telegram_user_id,),
        ).fetchone()
        
        if row:
            return json.loads(row["prefs_json"])
        return {}
    
    def set_user_prefs(self, telegram_user_id: str, prefs: dict[str, Any]) -> None:
        """Set user preferences."""
        conn = self._get_conn()
        conn.execute("""
            INSERT INTO user_prefs (telegram_user_id, prefs_json, updated_at)
            VALUES (?, ?, datetime('now'))
            ON CONFLICT(telegram_user_id) DO UPDATE SET
                prefs_json = excluded.prefs_json,
                updated_at = datetime('now')
        """, (telegram_user_id, json.dumps(prefs)))
        conn.commit()
    
    def get_session(self, session_id: str) -> dict[str, Any] | None:
        """Get session state."""
        conn = self._get_conn()
        row = conn.execute(
            "SELECT state_json FROM sessions WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        
        if row:
            return json.loads(row["state_json"])
        return None
    
    def set_session(self, session_id: str, telegram_user_id: str, state: dict[str, Any]) -> None:
        """Set session state."""
        conn = self._get_conn()
        conn.execute("""
            INSERT INTO sessions (session_id, telegram_user_id, state_json, updated_at)
            VALUES (?, ?, ?, datetime('now'))
            ON CONFLICT(session_id) DO UPDATE SET
                state_json = excluded.state_json,
                updated_at = datetime('now')
        """, (session_id, telegram_user_id, json.dumps(state)))
        conn.commit()
    
    def delete_session(self, session_id: str) -> None:
        """Delete session state."""
        conn = self._get_conn()
        conn.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))
        conn.commit()


# Global instance
_state_db: StateDB | None = None


def get_state_db() -> StateDB:
    global _state_db
    if _state_db is None:
        _state_db = StateDB()
    return _state_db
