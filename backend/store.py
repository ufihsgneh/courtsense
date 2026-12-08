import json
import os
import sqlite3
import threading
from pathlib import Path

_lock = threading.Lock()
_db = Path(os.environ.get("COURTSENSE_LOG_DB", str(Path(__file__).resolve().parents[1] / "generated" / "interactions-v2.sqlite3")))


def _conn() -> sqlite3.Connection:
    _db.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(_db, timeout=15)
    connection.execute("PRAGMA busy_timeout=15000")
    return connection


def init_db() -> None:
    with _lock, _conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS interaction_log (
                id INTEGER PRIMARY KEY,
                session_id TEXT NOT NULL,
                video_id TEXT NOT NULL,
                interaction_mode TEXT NOT NULL,
                video_time REAL NOT NULL,
                wall_time TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                action TEXT NOT NULL,
                payload TEXT NOT NULL DEFAULT '{}'
            )"""
        )


def add_log(session_id: str, video_id: str, mode: str, video_time: float, action: str, payload: dict) -> None:
    with _lock, _conn() as c:
        c.execute(
            "INSERT INTO interaction_log (session_id, video_id, interaction_mode, video_time, action, payload) VALUES (?, ?, ?, ?, ?, ?)",
            (session_id, video_id, mode, video_time, action, json.dumps(payload, ensure_ascii=False)),
        )


def export_logs() -> list[dict]:
    with _lock, _conn() as c:
        rows = c.execute("SELECT * FROM interaction_log ORDER BY id").fetchall()
    keys = ["id", "session_id", "video_id", "interaction_mode", "video_time", "wall_time", "action", "payload"]
    return [dict(zip(keys, row)) for row in rows]
