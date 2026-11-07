"""Instagram Reels via the Graph API resumable upload (container -> upload bytes -> wait -> publish). UNTESTED against the live API.

Needs an Instagram Business/Creator account linked to a Facebook Page and a token with instagram_content_publish.
"""
import time
from pathlib import Path

import requests

from poster import PostError, PostUncertain

WAIT_SECONDS = 300


def post(cfg, file_path, details):
    env = cfg["env"]
    user, token = env.get("INSTAGRAM_USER_ID"), env.get("INSTAGRAM_TOKEN")
    if not user or not token:
        raise PostError("Instagram not configured, missing INSTAGRAM_USER_ID or INSTAGRAM_TOKEN")
    graph = f"https://graph.facebook.com/{cfg['instagram']['graph_version']}"
    size = Path(file_path).stat().st_size
    try:
        made = requests.post(f"{graph}/{user}/media", data={
            "media_type": "REELS", "upload_type": "resumable", "caption": details["instagram"]["caption"],
            "share_to_feed": str(cfg["instagram"]["share_to_feed"]).lower(), "access_token": token}, timeout=30)
        made.raise_for_status()
        container, upload_url = made.json()["id"], made.json()["uri"]
    except (requests.RequestException, KeyError, ValueError) as exc:
        raise PostError(f"Instagram could not create the upload: {str(exc)[:200]}") from exc
    try:
        with open(file_path, "rb") as fh:
            up = requests.post(upload_url, data=fh, headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size)}, timeout=600)
        if not up.ok:
            raise PostError(f"Instagram rejected the upload: {up.status_code} {up.text[:200]}")
        deadline = time.time() + WAIT_SECONDS
        while True:
            status = requests.get(f"{graph}/{container}", params={"fields": "status_code,status", "access_token": token}, timeout=30).json()
            code = status.get("status_code")
            if code == "FINISHED":
                break
            if code in ("ERROR", "EXPIRED"):
                raise PostError(f"Instagram could not process the video: {status.get('status', code)}")
            if time.time() > deadline:
                raise PostError("Instagram is still processing after 5 minutes; try again at the next slot")
            time.sleep(5)
        pub = requests.post(f"{graph}/{user}/media_publish", data={"creation_id": container, "access_token": token}, timeout=60)
    except requests.RequestException as exc:
        raise PostUncertain(f"Instagram step interrupted: {str(exc)[:200]}") from exc
    if not pub.ok:
        raise PostError(f"Instagram did not publish: {pub.status_code} {pub.text[:200]}")
    return pub.json()["id"]
