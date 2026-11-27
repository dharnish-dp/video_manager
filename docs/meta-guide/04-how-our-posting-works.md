# 4. How our posting works

![Our setup](images/02-our-setup.png)

## The path of one video
1. **Service 1** (`tech-shorts`) makes a video and sends it to the Telegram group with Approve / Reject buttons.
2. You press **Approve** (only user ids in `TELEGRAM_ALLOWED_USER_IDS` count). `listener.py` downloads that file, saves its details in SQLite (`video_manager.db`) and queues it.
3. At each slot (`schedule.post_times`: 11:00, 17:00, 22:00 Asia/Kolkata) `scheduler.py` takes the single oldest queued video and calls each enabled poster in `poster/`. Three slots, one video each, so 3 posts a day.
4. `poster/instagram.py` talks to the Graph API (picture below), stores the returned media id and sends a short result message to the Telegram group.

## What our Meta setup consists of
| Object | Value (non-secret) | Purpose |
|--------|--------------------|---------|
| Facebook profile | "Dharnish DP" | Your login. Admin of the portfolio and the app. Not used by the poster. |
| Business portfolio | "Ideawithdp" | Owns the assets below |
| Instagram account | `tech.with.dp`, id `17841462927795456`, Professional | Where Reels are published |
| Meta app | `withdp`, Business type, **Development** mode | The code's identity |
| System user + token | type `SYSTEM_USER`, never expires | Proves permission. Stored in `.env` as `INSTAGRAM_TOKEN` |

`.env` keys used by Instagram: `INSTAGRAM_USER_ID`, `INSTAGRAM_TOKEN`. (`FACEBOOK_APP_ID` / `FACEBOOK_APP_SECRET` were only needed for setup; remove the secret.)

## The four API calls
![Posting sequence](images/03-instagram-posting-sequence.png)

1. `POST /{ig-id}/media` with `media_type=REELS`, `upload_type=resumable`, `caption`. Returns a container id and an upload address.
2. `POST` the video bytes to that address with `Authorization: OAuth <token>`.
3. Poll `GET /{container}?fields=status_code` every 5 seconds, up to 5 minutes, until `FINISHED`.
4. `POST /{ig-id}/media_publish` with `creation_id`. Returns the Reel's media id.

## Failure rules (they protect you from double posts)
- `PostError`: Instagram definitely refused (bad token, processing error, missing config). Safe to retry. Retried at the next slot, maximum 3 attempts.
- `PostUncertain`: a timeout after the upload started. We cannot know whether it went live, so it is **never retried**. Check the account manually.
- When nothing is left to retry, the downloaded file is deleted. The database record stays.

## Our first live run
- Date: 27 Nov 2026, 12:09 UTC.
- Video `800061e3` ("iPhone Duo: 100,000 Apps, Still Glitchy") became media id `18038412962668613`.
- Verified through the API: `media_product_type=REELS`, `media_type=VIDEO`, permalink `https://www.instagram.com/reel/DgPpTXmTQqC/`.

## Things to know before the next run
- **`post --dry-run` is not harmless on a real database.** It uses fake posters but still marks the video as posted and deletes its file. Only use it on a copy of the database, or when you intend to discard the queue. (Candidate fix: make dry-run skip database writes and file deletion.)
- **Platform switches**: `config.yaml` currently has `youtube: false` and `facebook: false`, so only Instagram is attempted.
- **Facebook** will need a real Page and a Page token (`FACEBOOK_PAGE_ID`, `FACEBOOK_PAGE_TOKEN`). YouTube needs a Google Cloud OAuth setup. See the README at the project root.
- **Public from day one**: nothing in our flow marks Instagram Reels as drafts. Approve only videos you are happy to see live.
