"""Telegram Bot API for the video manager: read button presses, answer them, download the approved video.

The bot is the SAME one Service 1 sends with. Limits of the standard Bot API: getFile works only for files up to 20 MB.
"""
import re
from pathlib import Path

import requests

API = "https://api.telegram.org/bot{token}/{method}"
FILE_API = "https://api.telegram.org/file/bot{token}/{path}"
LABELS = {"VIDEO ID", "TITLE", "CAPTION", "HASHTAGS", "SOURCE", "CREDITS"}
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


class TelegramError(Exception):
    pass


def call(token, method, data=None, timeout=30):
    try:
        reply = requests.post(API.format(token=token, method=method), json=data or {}, timeout=timeout)
        body = reply.json()
    except (requests.RequestException, ValueError) as exc:
        raise TelegramError(f"{method}: {type(exc).__name__}: {str(exc)[:150]}") from exc
    if not body.get("ok"):
        raise TelegramError(f"{method}: {body.get('error_code')}: {body.get('description')}")
    return body["result"]


def get_updates(token, offset, wait=25):
    """Long poll: returns as soon as a button is pressed, or empty after `wait` seconds."""
    return call(token, "getUpdates", {"offset": offset, "timeout": wait, "allowed_updates": ["callback_query"]}, timeout=wait + 10)


def answer(token, callback_id, text, alert=False):
    try:
        call(token, "answerCallbackQuery", {"callback_query_id": callback_id, "text": text[:200], "show_alert": alert})
    except TelegramError as exc:    # an old/expired press cannot be answered; it must not stop the listener
        print(f"  (could not answer the press: {exc})")


def set_buttons(token, chat_id, message_id, label):
    """Replace Approve/Reject with one inert button so a decision cannot be pressed twice."""
    try:
        call(token, "editMessageReplyMarkup", {"chat_id": chat_id, "message_id": message_id, "reply_markup": {
            "inline_keyboard": [[{"text": label, "callback_data": "noop"}]]}})
    except TelegramError as exc:
        print(f"  (could not update the buttons: {exc})")


def send_text(token, chat_id, text, reply_to=None):
    data = {"chat_id": chat_id, "text": text[:4000], "disable_web_page_preview": True}
    if reply_to:
        data["reply_to_message_id"] = reply_to
        data["allow_sending_without_reply"] = True
    try:
        call(token, "sendMessage", data)
    except TelegramError as exc:
        print(f"  (could not send the notice: {exc})")


def download(token, file_id, dest):
    """Download one file to `dest`. Raises TelegramError (e.g. 'file is too big' above 20 MB)."""
    info = call(token, "getFile", {"file_id": file_id})
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    try:
        with requests.get(FILE_API.format(token=token, path=info["file_path"]), stream=True, timeout=120) as r:
            r.raise_for_status()
            with open(tmp, "wb") as fh:
                for chunk in r.iter_content(1 << 20):
                    fh.write(chunk)
    except requests.RequestException as exc:
        tmp.unlink(missing_ok=True)
        raise TelegramError(f"download: {type(exc).__name__}: {str(exc)[:150]}") from exc
    tmp.replace(dest)
    return dest


def parse_caption(plain):
    """Read the labelled caption Service 1 writes (VIDEO ID / TITLE / CAPTION / HASHTAGS / SOURCE / CREDITS)."""
    out, current = {}, None
    for line in plain.split("\n"):
        label, sep, value = line.partition(": ")
        if sep and label in LABELS:
            current = label
            out[current] = value
        elif current:
            out[current] += "\n" + line
    return out


def details_from_caption(plain):
    """The posting details as a dict, or None if the message is not one of Service 1's videos."""
    f = parse_caption(plain or "")
    vid = f.get("VIDEO ID", "").strip()
    if not UUID_RE.match(vid) or not f.get("TITLE") or not f.get("CAPTION"):
        return None
    tags = [t for t in f.get("HASHTAGS", "").split() if t.startswith("#")]
    return {"video_id": vid, "title": f["TITLE"].strip(), "caption": f["CAPTION"].strip(), "hashtags": tags,
            "source_url": f.get("SOURCE", "").strip(), "credits": f.get("CREDITS", "").strip()}
