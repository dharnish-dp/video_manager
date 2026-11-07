"""Facebook Page Reels via the Graph API (3 steps: start, upload bytes, finish). UNTESTED against the live API.

Needs a Page access token with pages_manage_posts. The video must be vertical, 3-90 s.
"""
from pathlib import Path

import requests

from poster import PostError, PostUncertain


def post(cfg, file_path, details):
    env = cfg["env"]
    page, token = env.get("FACEBOOK_PAGE_ID"), env.get("FACEBOOK_PAGE_TOKEN")
    if not page or not token:
        raise PostError("Facebook not configured, missing FACEBOOK_PAGE_ID or FACEBOOK_PAGE_TOKEN")
    base = f"https://graph.facebook.com/{cfg['facebook']['graph_version']}/{page}/video_reels"
    size = Path(file_path).stat().st_size
    try:
        start = requests.post(base, data={"upload_phase": "start", "access_token": token}, timeout=30)
        start.raise_for_status()
        video_id, upload_url = start.json()["video_id"], start.json()["upload_url"]
    except (requests.RequestException, KeyError, ValueError) as exc:
        raise PostError(f"Facebook could not start the upload: {str(exc)[:200]}") from exc
    try:
        with open(file_path, "rb") as fh:
            up = requests.post(upload_url, data=fh, headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size)}, timeout=600)
        if not up.ok:
            raise PostError(f"Facebook rejected the upload: {up.status_code} {up.text[:200]}")
        fin = requests.post(base, data={"upload_phase": "finish", "video_id": video_id, "video_state": "PUBLISHED",
                                        "description": details["facebook"]["description"], "access_token": token}, timeout=60)
    except requests.RequestException as exc:
        raise PostUncertain(f"Facebook upload interrupted: {str(exc)[:200]}") from exc
    if not fin.ok:
        raise PostError(f"Facebook did not publish: {fin.status_code} {fin.text[:200]}")
    return str(video_id)
