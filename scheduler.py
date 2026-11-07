"""The posting queue: at the daily slot, post the oldest approved videos to every enabled platform, then clean up.

Rules that prevent double posts:
 - each (video, platform) is tried only while its row is not `posted`, `posting` or `uncertain`
 - a platform that failed is retried at the next slot, up to MAX_ATTEMPTS times
 - the downloaded file is deleted once no platform can still be retried; the database record stays
"""
import json
import time
from datetime import datetime
from pathlib import Path

import store
import telegram as tg
from poster import PostError, PostUncertain
from poster import details as detail_builder

MAX_ATTEMPTS = 3


def _icon(status):
    return {"posted": "✅", "failed": "❌", "uncertain": "⚠️"}.get(status, "•")


def post_video(cfg, conn, video, platforms, notify=True):
    """Try every platform that still needs it. Returns the video's new status."""
    vid = video["video_id"]
    path = video["file_path"]
    if not path or not Path(path).exists():
        store.set_video(conn, vid, "failed")
        print(f"  {vid}: file missing, cannot post")
        return "failed"
    details = detail_builder.build(json.loads(video["details_json"]))
    state = store.platform_state(conn, vid)
    for name, poster in platforms.items():
        cur = state.get(name)
        if cur and (cur["status"] in ("posted", "posting", "uncertain") or (cur["status"] == "failed" and cur["attempts"] >= MAX_ATTEMPTS)):
            continue
        store.set_platform(conn, vid, name, "posting")
        print(f"  {vid[:8]} -> {name} ...")
        try:
            post_id = poster.post(cfg, path, details)
            store.set_platform(conn, vid, name, "posted", post_id=post_id)
        except PostUncertain as exc:
            store.set_platform(conn, vid, name, "uncertain", error=exc)
        except PostError as exc:
            store.set_platform(conn, vid, name, "failed", error=exc)
        except Exception as exc:     # a bug in one poster must not stop the others or the slot
            store.set_platform(conn, vid, name, "failed", error=f"{type(exc).__name__}: {exc}")

    state = store.platform_state(conn, vid)

    def finished(name):      # nothing more to try on this platform
        row = state.get(name)
        return bool(row) and (row["status"] in ("posted", "uncertain") or (row["status"] == "failed" and row["attempts"] >= MAX_ATTEMPTS))

    retryable = [n for n in platforms if not finished(n)]
    if retryable:
        status = "partial"
        store.set_video(conn, vid, status)
    else:
        went_out = any(state[n]["status"] in ("posted", "uncertain") for n in platforms)
        status = "posted" if went_out else "failed"
        Path(path).unlink(missing_ok=True)       # nothing left to retry: the file is no longer needed
        store.set_video(conn, vid, status, file_path="", posted=went_out)
    if notify:
        lines = [f"{_icon(state[n]['status'])} {n}: {state[n]['status']}" + (f" ({state[n]['error'][:80]})" if state[n]["error"] else "")
                 for n in platforms if n in state]
        token = cfg["env"].get("TELEGRAM_BOT_TOKEN")
        if token:
            tg.send_text(token, video["telegram_chat_id"], f"{video['title']}\n" + "\n".join(lines) +
                         ("\nWill retry failed platforms at the next slot." if retryable else ""), reply_to=video["telegram_message_id"])
    return status


def run_slot(cfg, conn, platforms, notify=True, sleep=time.sleep):
    """Post up to videos_per_slot queued videos, spaced gap_minutes apart. Returns [(video_id, status)]."""
    sched = cfg["schedule"]
    batch = store.queued(conn, sched["videos_per_slot"])
    if not batch:
        print("  nothing queued, no posts this slot")
        return []
    results = []
    for i, video in enumerate(batch):
        if i:
            sleep(sched["gap_minutes"] * 60)
        results.append((video["video_id"], post_video(cfg, conn, video, platforms, notify)))
    return results


def slot_due(cfg, conn, now=None):
    """True once the daily post_time has passed and today's slot has not run yet (so a late start still runs it, once)."""
    now = now or datetime.now()
    hh, mm = (int(x) for x in cfg["schedule"]["post_time"].split(":"))
    if now < now.replace(hour=hh, minute=mm, second=0, microsecond=0):
        return False
    return store.kv_get(conn, "last_slot_date") != now.date().isoformat()


def mark_slot_started(conn, now=None):
    store.kv_set(conn, "last_slot_date", (now or datetime.now()).date().isoformat())
