from __future__ import annotations
import sqlite3
from contextlib import contextmanager
from app.config import DB_PATH


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


@contextmanager
def db():
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS cameras (
          id INTEGER PRIMARY KEY,
          name TEXT NOT NULL,
          mount TEXT NOT NULL,
          rec_state TEXT NOT NULL DEFAULT '停录'
        );
        CREATE TABLE IF NOT EXISTS media_cards (
          id INTEGER PRIMARY KEY,
          camera_id INTEGER NOT NULL UNIQUE,
          label TEXT NOT NULL,
          slot_count INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS segments (
          id INTEGER PRIMARY KEY,
          camera_id INTEGER NOT NULL,
          slot_no INTEGER NOT NULL,
          seq INTEGER NOT NULL,
          state TEXT NOT NULL,
          frames INTEGER NOT NULL DEFAULT 0,
          index_state TEXT NOT NULL,
          opened_at TEXT,
          sealed_at TEXT
        );
        CREATE TABLE IF NOT EXISTS index_lines (
          id INTEGER PRIMARY KEY,
          segment_id INTEGER NOT NULL,
          state TEXT NOT NULL,
          at TEXT
        );
        CREATE TABLE IF NOT EXISTS power_cuts (
          id INTEGER PRIMARY KEY,
          camera_id INTEGER NOT NULL,
          segment_id INTEGER,
          result TEXT NOT NULL,
          at TEXT NOT NULL,
          acked_at TEXT
        );
        CREATE TABLE IF NOT EXISTS ring_rules (
          id INTEGER PRIMARY KEY,
          frames_per_seg INTEGER NOT NULL,
          full_policy TEXT NOT NULL
        );
        """
    )
    # 旧库补上核销时间列；NULL 表示这条掉电痕还没核销
    cut_cols = {r["name"] for r in conn.execute("PRAGMA table_info(power_cuts)")}
    if "acked_at" not in cut_cols:
        conn.execute("ALTER TABLE power_cuts ADD COLUMN acked_at TEXT")
