"""Video manager (Service 2): approved Telegram videos -> queue -> YouTube, Instagram, Facebook.

  python manager.py check               verify Telegram and show which platforms have credentials (posts nothing)
  python manager.py whoami              press any button in the group; prints and shows your Telegram user id
  python manager.py listen              only watch for Approve/Reject (download + queue)
  python manager.py post [--dry-run]    run one posting slot now (ignores the clock); --dry-run uploads nothing
  python manager.py run [--dry-run]     listen AND post at the daily time (the normal long-running mode)
  python manager.py status              queue and per-platform results
  --config PATH                         another channel's config (e.g. TradeWithDP); its own .env, database and downloads
"""
import argparse
import sys
import threading
import time

import listener
import settings
import store
import telegram as tg
import scheduler
from poster import posters


def need_telegram(cfg):
    if not cfg["env"].get("TELEGRAM_BOT_TOKEN"):
        sys.exit(f"TELEGRAM_BOT_TOKEN is not set (shell or {cfg['env_file']}).")


def cmd_check(cfg):
    need_telegram(cfg)
    token, chat = cfg["env"]["TELEGRAM_BOT_TOKEN"], cfg["env"].get("TELEGRAM_CHAT_ID", "")
    me = tg.call(token, "getMe")
    print(f"[ok] bot @{me['username']}")
    if chat:
        info = tg.call(token, "getChat", {"chat_id": chat})
        print(f"[ok] chat: {info.get('title') or chat} ({info.get('type')})")
    else:
        print("[--] TELEGRAM_CHAT_ID not set (only needed to ignore presses from other chats)")
    hook = tg.call(token, "getWebhookInfo")
    print(f"[{'FAIL' if hook.get('url') else 'ok'}] webhook: " + (hook.get("url") or "none (polling works)"))
    users = settings.allowed_users(cfg)
    print(f"[{'ok' if users else 'FAIL'}] allowed approvers: {sorted(users) or 'none, run `whoami` and put your id in TELEGRAM_ALLOWED_USER_IDS'}")
    sched = cfg["schedule"]
    times = ", ".join(f"{h:02d}:{m:02d}" for h, m in scheduler.slot_times(cfg))
    print(f"[ok] schedule: {times} {sched.get('timezone') or '(server clock)'}, {sched['videos_per_slot']} video(s) per slot, now {scheduler._clock(cfg):%H:%M}")
    env = cfg["env"]
    needs = {"youtube": ["YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"],
             "facebook": ["FACEBOOK_PAGE_ID", "FACEBOOK_PAGE_TOKEN"], "instagram": ["INSTAGRAM_USER_ID", "INSTAGRAM_TOKEN"]}
    for name, keys in needs.items():
        if not cfg["platforms"].get(name):
            print(f"[--] {name}: disabled in config")
            continue
        missing = [k for k in keys if not env.get(k)]
        print(f"[{'FAIL' if missing else 'ok'}] {name}: " + ("missing " + ", ".join(missing) if missing else "credentials present (not tested live)"))


def cmd_listen(cfg, whoami=False):
    need_telegram(cfg)
    conn = store.connect(cfg["db_path"])
    print(f"Listening for {'user ids' if whoami else 'Approve/Reject presses'} ... (Ctrl-C to stop)")
    while True:
        try:
            listener.poll_once(cfg, conn, whoami)
        except tg.TelegramError as exc:
            print(f"  telegram error: {exc} (retrying in 10 s)")
            time.sleep(10)


def scheduler_loop(cfg, dry_run):
    conn = store.connect(cfg["db_path"])     # SQLite connections are per thread
    platforms = posters(cfg, dry_run)
    while True:
        try:
            slot = scheduler.due_slot(cfg, conn)
            if slot:
                scheduler.mark_slot_started(conn, slot)
                print(f"Posting slot {slot} ...")
                scheduler.run_slot(cfg, conn, platforms, cfg.get("notify", True) and not dry_run)
        except Exception as exc:
            print(f"  scheduler error: {type(exc).__name__}: {exc}")
        time.sleep(cfg["schedule"]["poll_seconds"])


def cmd_post(cfg, dry_run):
    conn = store.connect(cfg["db_path"])
    results = scheduler.run_slot(cfg, conn, posters(cfg, dry_run), cfg.get("notify", True) and not dry_run)
    for vid, status in results:
        print(f"  {vid}: {status}")


def cmd_status(cfg):
    conn = store.connect(cfg["db_path"])
    waiting = conn.execute("SELECT COUNT(*) FROM videos WHERE status IN ('queued', 'partial')").fetchone()[0]
    nxt = scheduler.next_slot(cfg)
    print(f"  waiting to post: {waiting}   next slot: {nxt:%a %d %b %H:%M}" + (f" ({cfg['schedule']['timezone']})" if cfg["schedule"].get("timezone") else ""))
    for status, n in conn.execute("SELECT status, COUNT(*) FROM videos GROUP BY status"):
        print(f"  {status:9} {n}")
    for v in conn.execute("SELECT * FROM videos ORDER BY decided_at DESC LIMIT 20"):
        platforms = ", ".join(f"{p['platform']}={p['status']}" for p in store.platform_state(conn, v["video_id"]).values())
        print(f"  {v['video_id'][:8]} {v['status']:9} {v['title'][:45]:45} {platforms}")


def main():
    for stream in (sys.stdout, sys.stderr):      # a Windows console may not encode every title or error text; never crash on print
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config")
    ap.add_argument("command", choices=["check", "whoami", "listen", "post", "run", "status"])
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    cfg = settings.load(args.config)
    print(f"[{cfg['brand']}]")
    if args.command == "check":
        cmd_check(cfg)
    elif args.command == "whoami":
        cmd_listen(cfg, whoami=True)
    elif args.command == "listen":
        cmd_listen(cfg)
    elif args.command == "post":
        cmd_post(cfg, args.dry_run)
    elif args.command == "status":
        cmd_status(cfg)
    elif args.command == "run":
        threading.Thread(target=scheduler_loop, args=(cfg, args.dry_run), daemon=True).start()
        cmd_listen(cfg)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nstopped")
