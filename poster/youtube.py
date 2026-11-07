"""YouTube Shorts via the Data API v3 resumable upload. UNTESTED against the live API (needs your OAuth credentials).

A vertical video under 3 minutes is treated as a Short. NOTE: videos uploaded by an API project that has not passed Google's
audit are locked to private regardless of the privacy set here.
"""
from pathlib import Path

import requests

from poster import PostError, PostUncertain

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"


def _access_token(env):
    missing = [k for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN") if not env.get(k)]
    if missing:
        raise PostError("YouTube not configured, missing " + ", ".join(missing))
    try:
        r = requests.post(TOKEN_URL, data={"client_id": env["YOUTUBE_CLIENT_ID"], "client_secret": env["YOUTUBE_CLIENT_SECRET"],
                                           "refresh_token": env["YOUTUBE_REFRESH_TOKEN"], "grant_type": "refresh_token"}, timeout=30)
        r.raise_for_status()
        return r.json()["access_token"]
    except (requests.RequestException, KeyError, ValueError) as exc:
        raise PostError(f"YouTube sign-in failed: {str(exc)[:200]}") from exc


def post(cfg, file_path, details):
    d = details["youtube"]
    size = Path(file_path).stat().st_size
    headers = {"Authorization": f"Bearer {_access_token(cfg['env'])}", "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)}
    meta = {"snippet": {"title": d["title"], "description": d["description"], "tags": d["tags"], "categoryId": cfg["youtube"]["category_id"]},
            "status": {"privacyStatus": cfg["youtube"]["privacy"], "selfDeclaredMadeForKids": False}}
    try:
        start = requests.post(UPLOAD_URL, json=meta, headers=headers, timeout=60)
        start.raise_for_status()
        location = start.headers["Location"]
    except (requests.RequestException, KeyError) as exc:
        raise PostError(f"YouTube upload could not start: {str(exc)[:200]}") from exc
    try:
        with open(file_path, "rb") as fh:
            done = requests.put(location, data=fh, headers={"Content-Type": "video/mp4", "Content-Length": str(size)}, timeout=600)
    except requests.RequestException as exc:
        raise PostUncertain(f"YouTube upload interrupted: {str(exc)[:200]}") from exc
    if done.status_code >= 500:
        raise PostUncertain(f"YouTube answered {done.status_code} after the upload")
    if not done.ok:
        raise PostError(f"YouTube refused the video: {done.status_code} {done.text[:200]}")
    return done.json()["id"]
