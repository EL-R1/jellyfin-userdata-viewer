import os
import sqlite3
from config import load_config


class _DBState:
    def __init__(self):
        self.conn = None


_state = _DBState()


def get_connection():
    if _state.conn is not None:
        return _state.conn

    config = load_config()
    path = config.get("jellyfin_db_path", "")

    if not path or not os.path.exists(path):
        return None

    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    _state.conn = conn
    return conn


def get_users():
    conn = get_connection()
    if not conn:
        return []

    cursor = conn.cursor()
    cursor.execute("SELECT Id, Username, Password FROM Users ORDER BY Username")

    return [dict(row) for row in cursor.fetchall()]
