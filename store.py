"""SQLite for the video manager. video_id is the UUID Service 1 (tech-shorts) made, so both sides name a video the same way.

videos.status: queued -> posting -> posted | partial | failed ;  rejected (decided no, never downloaded).
post_results: one row per (video, platform); a platform that already shows `posted` is never attempted again.
  posting   = request in flight; if the process died here the outcome is unknown, so it becomes `uncertain` and is NOT retried
  failed    = the platform definitely refused it; retried at the next slot
"""
import json
import sqlite3
from datetime import datetime

SCHEMA = """
CREATE TABLE IF NOT EXISTS videos (
    video_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    caption TEXT NOT NULL,
    hashtags TEXT NOT NULL,
    source_url TEXT,
    credits TEXT,
    details_json TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('queued', 'posting', 'posted', 'partial', 'failed', 'rejected')),
    file_path TEXT,
    telegram_chat_id TEXT,
    telegram_message_id INTEGER,
    telegram_file_id TEXT,
    decided_by INTEGER,
    decided_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    posted_at TEXT,
    notified INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_videos_status ON videos(status, decided_at);

CREATE TABLE IF NOT EXISTS post_results (
    video_id TEXT NOT NULL REFERENCES videos(video_id),
    platform TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('posting', 'posted', 'failed', 'uncertain')),
    platform_post_id TEXT,
    error TEXT,
    attempts INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (video_id, platform)
);

CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def connect(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    # A crash while a request was in flight leaves `posting` rows. We cannot know if the platform accepted it, so never retry.
    conn.execute("UPDATE post_results SET status = 'uncertain', error = 'process stopped while posting' WHERE status = 'posting'")
    conn.commit()
    return conn


def kv_get(conn, key, default=None):
    row = conn.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def kv_set(conn, key, value):
    conn.execute("INSERT INTO kv (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, str(value)))
    conn.commit()


def get_video(conn, video_id):
    return conn.execute("SELECT * FROM videos WHERE video_id = ?", (video_id,)).fetchone()


def add_video(conn, d, status, file_path, chat_id, message_id, file_id, user_id):
    """Record a decision. Returns False if this video_id is already known (the duplicate guard)."""
    cur = conn.execute(
        "INSERT OR IGNORE INTO videos (video_id, title, caption, hashtags, source_url, credits, details_json, status, file_path, "
        "telegram_chat_id, telegram_message_id, telegram_file_id, decided_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (d["video_id"], d["title"], d["caption"], json.dumps(d["hashtags"]), d.get("source_url"), d.get("credits"),
         json.dumps(d, ensure_ascii=False), status, file_path, str(chat_id), message_id, file_id, user_id),
    )
    conn.commit()
    return cur.rowcount == 1


def queued(conn, limit):
    """Oldest approved videos first, including ones with a platform still to retry."""
    return conn.execute(
        "SELECT * FROM videos WHERE status IN ('queued', 'partial') ORDER BY decided_at, rowid LIMIT ?", (limit,)).fetchall()


def platform_state(conn, video_id):
    return {r["platform"]: r for r in conn.execute("SELECT * FROM post_results WHERE video_id = ?", (video_id,))}


def set_platform(conn, video_id, platform, status, post_id=None, error=None):
    conn.execute(
        "INSERT INTO post_results (video_id, platform, status, platform_post_id, error, attempts, updated_at) "
        "VALUES (?, ?, ?, ?, ?, 1, ?) ON CONFLICT(video_id, platform) DO UPDATE SET status = excluded.status, "
        "platform_post_id = COALESCE(excluded.platform_post_id, platform_post_id), error = excluded.error, "
        "attempts = attempts + 1, updated_at = excluded.updated_at",
        (video_id, platform, status, post_id, error and str(error)[:500], datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()


def set_video(conn, video_id, status, file_path="__keep__", posted=False):
    if file_path == "__keep__":
        conn.execute("UPDATE videos SET status = ?, posted_at = CASE WHEN ? THEN CURRENT_TIMESTAMP ELSE posted_at END WHERE video_id = ?",
                     (status, int(posted), video_id))
    else:
        conn.execute("UPDATE videos SET status = ?, file_path = ?, posted_at = CASE WHEN ? THEN CURRENT_TIMESTAMP ELSE posted_at END "
                     "WHERE video_id = ?", (status, file_path, int(posted), video_id))
    conn.commit()
