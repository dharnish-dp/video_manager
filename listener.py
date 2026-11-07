"""Watch the Telegram group for Approve / Reject presses and turn them into queue entries.

Approve -> download only that video, save its details, queue it. Reject -> record it, download nothing.
Only user ids in TELEGRAM_ALLOWED_USER_IDS may decide (anyone in the group can see the buttons). A video_id already in the
database is never accepted again, which is also the duplicate-posting guard.
"""
from pathlib import Path

import settings
import store
import telegram as tg


def handle(cfg, conn, update, whoami=False, api=tg):
    """Process one Telegram update. `api` is the telegram module (a fake in tests). Never raises for a bad press."""
    cb = update.get("callback_query")
    if not cb:
        return
    env = cfg["env"]
    token = env["TELEGRAM_BOT_TOKEN"]
    user = cb["from"]["id"]
    who = cb["from"].get("username") or cb["from"].get("first_name", "")
    data = cb.get("data", "")
    msg = cb.get("message") or {}
    chat_id = (msg.get("chat") or {}).get("id")
    message_id = msg.get("message_id")

    if whoami:
        print(f"  button pressed by id={user} ({who})")
        api.answer(token, cb["id"], f"Your Telegram user id is {user}", alert=True)
        return
    configured_chat = str(env.get("TELEGRAM_CHAT_ID", "")).strip()
    if configured_chat.lstrip("-").isdigit() and str(chat_id) != configured_chat:
        print(f"  ignored a press in another chat ({chat_id})")
        return
    if data == "noop":
        api.answer(token, cb["id"], "Already decided.")
        return
    action, _, video_id = data.partition(":")
    if action not in ("approve", "reject") or not api.UUID_RE.match(video_id):
        api.answer(token, cb["id"], "Unknown button.")
        return
    if user not in settings.allowed_users(cfg):
        print(f"  refused {action} from id={user} ({who}): not in TELEGRAM_ALLOWED_USER_IDS")
        api.answer(token, cb["id"], "You are not allowed to approve videos.", alert=True)
        return

    existing = store.get_video(conn, video_id)
    if existing:
        api.answer(token, cb["id"], f"Already {existing['status']}.")
        api.set_buttons(token, chat_id, message_id, "✅ Approved" if existing["status"] != "rejected" else "❌ Rejected")
        return
    details = api.details_from_caption(msg.get("caption"))
    if not details or details["video_id"] != video_id:
        api.answer(token, cb["id"], "This message does not carry the video details I expect.", alert=True)
        return
    video = msg.get("video") or {}

    if action == "reject":
        store.add_video(conn, details, "rejected", None, chat_id, message_id, video.get("file_id"), user)
        api.answer(token, cb["id"], "Rejected. Nothing downloaded.")
        api.set_buttons(token, chat_id, message_id, "❌ Rejected")
        print(f"  {video_id} rejected by {user}")
        return

    if not video.get("file_id"):
        api.answer(token, cb["id"], "There is no video in this message.", alert=True)
        return
    dest = Path(cfg["downloads_dir"]) / f"{video_id}.mp4"
    try:
        api.download(token, video["file_id"], dest)
    except tg.TelegramError as exc:
        # Nothing is recorded and the buttons stay, so pressing Approve again retries.
        print(f"  download failed for {video_id}: {exc}")
        api.answer(token, cb["id"], f"Could not download the video ({str(exc)[-120:]}). Press Approve to retry.", alert=True)
        return
    if not store.add_video(conn, details, "queued", str(dest), chat_id, message_id, video["file_id"], user):
        dest.unlink(missing_ok=True)      # lost a race with another press; keep the first decision
    api.answer(token, cb["id"], "Approved. Queued for posting.")
    api.set_buttons(token, chat_id, message_id, "✅ Approved - queued")
    print(f"  {video_id} approved by {user}, downloaded {dest.stat().st_size / 1e6 if dest.exists() else 0:.1f} MB")


def poll_once(cfg, conn, whoami=False, wait=25, api=tg):
    token = cfg["env"]["TELEGRAM_BOT_TOKEN"]
    offset = int(store.kv_get(conn, "update_offset", 0))
    updates = api.get_updates(token, offset, wait)
    for u in updates:
        try:
            handle(cfg, conn, u, whoami, api)
        except Exception as exc:    # one bad update must not stop the listener or be retried forever
            print(f"  update {u.get('update_id')} failed: {type(exc).__name__}: {exc}")
        store.kv_set(conn, "update_offset", u["update_id"] + 1)
    return len(updates)
