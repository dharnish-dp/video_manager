"""Diagnostic: can Instagram accept and process these videos?  It NEVER publishes anything.

For each file it does the first three steps of a real post (create the container, upload the bytes, wait for Instagram's
processing result) and stops before `media_publish`. An unpublished container expires on its own after about 24 hours and does
not count toward the daily publishing limit.

    .venv/bin/python tools/probe_instagram.py downloads/*.mp4
    .venv/bin/python tools/probe_instagram.py --config tradewithdp/config.yaml some.mp4
    .venv/bin/python tools/probe_instagram.py --url https://example.com/some.mp4     # the public-URL method
"""
import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import settings  # noqa: E402

WAIT_SECONDS = 300


def describe(path):
    """Codec, size and duration if ffprobe happens to be installed; otherwise just the size."""
    info = f"{Path(path).stat().st_size / 1e6:.1f} MB"
    if shutil.which("ffprobe"):
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                              "stream=codec_name,width,height,r_frame_rate,sample_rate,channels:format=duration",
                              "-of", "compact=p=0", str(path)], capture_output=True, text=True)
        info += " | " + " ; ".join(line for line in out.stdout.splitlines() if line)
    return info


def probe(cfg, path, caption="probe (never published)"):
    env = cfg["env"]
    user, token = env.get("INSTAGRAM_USER_ID"), env.get("INSTAGRAM_TOKEN")
    if not user or not token:
        return "INSTAGRAM_USER_ID / INSTAGRAM_TOKEN missing"
    graph = f"https://graph.facebook.com/{cfg['instagram']['graph_version']}"
    size = Path(path).stat().st_size
    made = requests.post(f"{graph}/{user}/media", data={
        "media_type": "REELS", "upload_type": "resumable", "caption": caption,
        "share_to_feed": "false", "access_token": token}, timeout=30)
    if not made.ok:
        return f"STEP 1 container refused: {made.status_code} {made.text[:400]}"
    container, upload_url = made.json()["id"], made.json()["uri"]
    with open(path, "rb") as fh:
        up = requests.post(upload_url, data=fh, headers={"Authorization": f"OAuth {token}", "offset": "0",
                                                         "file_size": str(size)}, timeout=600)
    if not up.ok:
        return f"STEP 2 UPLOAD REJECTED: {up.status_code} {up.text[:400]}"
    deadline = time.time() + WAIT_SECONDS
    while True:
        st = requests.get(f"{graph}/{container}", params={"fields": "status_code,status", "access_token": token}, timeout=30).json()
        code = st.get("status_code")
        if code == "FINISHED":
            return "OK: Instagram accepted and processed it (not published)"
        if code in ("ERROR", "EXPIRED"):
            return f"STEP 3 PROCESSING FAILED: {st.get('status', code)}"
        if time.time() > deadline:
            return f"STEP 3 still processing after {WAIT_SECONDS}s (last: {code})"
        time.sleep(5)


def probe_url(cfg, url, caption="probe (never published)"):
    """The other upload method: Instagram downloads the video from a public URL itself. Still never publishes."""
    env = cfg["env"]
    user, token = env.get("INSTAGRAM_USER_ID"), env.get("INSTAGRAM_TOKEN")
    graph = f"https://graph.facebook.com/{cfg['instagram']['graph_version']}"
    made = requests.post(f"{graph}/{user}/media", data={
        "media_type": "REELS", "video_url": url, "caption": caption, "share_to_feed": "false", "access_token": token}, timeout=30)
    if not made.ok:
        return f"STEP 1 container refused: {made.status_code} {made.text[:400]}"
    container = made.json()["id"]
    deadline = time.time() + WAIT_SECONDS
    while True:
        st = requests.get(f"{graph}/{container}", params={"fields": "status_code,status", "access_token": token}, timeout=30).json()
        code = st.get("status_code")
        if code == "FINISHED":
            return "OK: Instagram fetched and processed it from the URL (not published)"
        if code in ("ERROR", "EXPIRED"):
            return f"PROCESSING FAILED: {st.get('status', code)}"
        if time.time() > deadline:
            return f"still processing after {WAIT_SECONDS}s (last: {code})"
        time.sleep(5)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config")
    ap.add_argument("--caption", default="probe (never published)", help="caption to send with the container (nothing is published)")
    ap.add_argument("--url", help="test the public-URL method with this https/http link to a video instead of uploading bytes")
    ap.add_argument("files", nargs="*")
    args = ap.parse_args()
    cfg = settings.load(args.config)
    if args.url:
        print(f"URL method: {args.url}\n   result: {probe_url(cfg, args.url, args.caption)}")
        return
    if not args.files:
        ap.error("give one or more video files, or --url")
    for f in args.files:
        print(f"{Path(f).name}\n   file: {describe(f)}")
        try:
            print(f"   result: {probe(cfg, f, args.caption)}")
        except requests.RequestException as exc:
            print(f"   result: network error {type(exc).__name__}: {str(exc)[:200]}")


if __name__ == "__main__":
    main()
