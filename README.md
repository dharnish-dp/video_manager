# video_manager (Service 2)

Takes videos that a human **approved in Telegram** and posts them to YouTube Shorts, Instagram Reels and Facebook Reels.
Service 1 (`tech-shorts`) makes the videos and sends them to the Telegram group; this service only reads that group.
The two share nothing except the Telegram message format and the video ID (a UUID made by Service 1).

## How it works
1. **Listener** (long polling) sees an Approve/Reject press. Only user ids in `TELEGRAM_ALLOWED_USER_IDS` count.
   - Approve: downloads *only that video*, saves ID/title/caption/hashtags/source/credits, queues it, and swaps the buttons for "✅ Approved".
   - Reject: records it and downloads nothing.
   - A `video_id` already in the database is never accepted twice (duplicate guard).
   - If the download fails (e.g. file over Telegram's 20 MB bot limit) nothing is recorded and the buttons stay, so Approve can be pressed again.
2. **Scheduler**: once a day at `schedule.post_time` it posts the oldest `videos_per_slot` queued videos (default 3), `gap_minutes`
   apart; the rest wait for tomorrow. Empty queue = nothing posted. If the machine was off at the slot time, the slot runs once when it starts.
3. **Posting**: each platform has its own status per video. A platform that already succeeded is never touched again. A platform that
   was refused is retried at the next slot (up to 3 attempts). A timeout after the upload started is marked `uncertain` and is **not**
   retried (it might be live; check the account). When nothing is left to retry the downloaded file is deleted; the record stays.
4. A short result message is posted in the group as a reply to the video.

## Setup
```bash
cd /Users/ddp/Desktop/video_manager
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env            # token + chat id are the SAME bot/group Service 1 uses
.venv/bin/python manager.py whoami   # press any button in the group: it shows your Telegram user id
# put that id in TELEGRAM_ALLOWED_USER_IDS in .env
.venv/bin/python manager.py check    # verifies Telegram and which platform credentials are present (posts nothing)
.venv/bin/python manager.py run      # listen + post at the daily time (keep this running on the posting machine)
```
Other commands: `listen` (approvals only), `post --dry-run` (run a slot now, upload nothing), `post` (run a slot now, for real), `status`.
Only one process may poll Telegram per bot token. Tests: `.venv/bin/python tests/test_flow.py` (fake Telegram and posters, no network).

## Platform credentials (UNTESTED code: each needs your accounts)
- **YouTube**: Google Cloud project, YouTube Data API v3, OAuth client, a refresh token for the channel with the `youtube.upload` scope.
  Uploads from an *unaudited* API project are forced private by Google until you pass their audit.
- **Facebook**: a Page id and a long-lived *Page* token (`pages_manage_posts`).
- **Instagram**: a Business/Creator account linked to that Page, its IG user id, and a token with `instagram_content_publish`.
  Meta app review is required for publishing to accounts you do not own as a tester.
Until these exist, use `post --dry-run`. Set a platform to `false` in `config.yaml` to skip it.

## A second channel (e.g. TradeWithDP)
Copy `config.yaml` to `tradewithdp/config.yaml`, change `brand`, give it its own `.env` (its own bot, group and accounts) and
run `python manager.py --config tradewithdp/config.yaml run`. Database and downloads are separate per config. No code changes.

## Message contract with Service 1
Caption lines `VIDEO ID / TITLE / CAPTION / HASHTAGS / SOURCE / CREDITS`; buttons `approve:<uuid>` / `reject:<uuid>`.
If Service 1 changes this format, `telegram.py:details_from_caption` must change with it.
