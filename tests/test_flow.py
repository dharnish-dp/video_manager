"""End-to-end test with a fake Telegram and fake posters: no network, no real accounts. Run: .venv/bin/python tests/test_flow.py"""
import sys, tempfile, json
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import listener, scheduler, settings, store
import telegram as tg
from poster import PostError, PostUncertain

tmp = Path(tempfile.mkdtemp())
cfg = settings.load()
cfg.update(db_path=str(tmp / "t.db"), downloads_dir=str(tmp / "dl"))
cfg["env"] = {"TELEGRAM_BOT_TOKEN": "x", "TELEGRAM_CHAT_ID": "-100", "TELEGRAM_ALLOWED_USER_IDS": "42"}
cfg["schedule"]["gap_minutes"] = 0
conn = store.connect(cfg["db_path"])

VID = ["aaaaaaaa-0000-4000-8000-00000000000%d" % i for i in range(1, 5)]
def caption(v): return f"VIDEO ID: {v}\nTITLE: Title {v[-1]}\nCAPTION: A caption.\nHASHTAGS: #AI #Tech\nSOURCE: https://x.test/{v[-1]}\nCREDITS: Pexels"
def press(v, action, user=42, chat=-100, uid=[0]):
    uid[0] += 1
    return {"update_id": uid[0], "callback_query": {"id": str(uid[0]), "from": {"id": user, "username": "u"}, "data": f"{action}:{v}",
            "message": {"message_id": 7, "chat": {"id": chat}, "caption": caption(v), "video": {"file_id": "F" + v[-1]}}}}

class FakeApi:
    UUID_RE, TelegramError = tg.UUID_RE, tg.TelegramError
    details_from_caption = staticmethod(tg.details_from_caption)
    def __init__(s): s.log, s.fail = [], False
    def answer(s, t, cid, text, alert=False): s.log.append(("answer", text))
    def set_buttons(s, t, c, m, label): s.log.append(("buttons", label))
    def download(s, t, fid, dest):
        if s.fail: raise tg.TelegramError("getFile: 400: Bad Request: file is too big")
        Path(dest).parent.mkdir(parents=True, exist_ok=True); Path(dest).write_bytes(b"video"); return dest
api = FakeApi()
H = lambda u: listener.handle(cfg, conn, u, api=api)

H(press(VID[0], "approve")); H(press(VID[1], "reject")); H(press(VID[2], "approve", user=99))   # 99 is not allowed
H(press(VID[0], "approve"))                                                                       # duplicate press
H(press(VID[3], "approve", chat=-555))                                                            # other chat
api.fail = True; H(press(VID[3], "approve")); api.fail = False
rows = {r["video_id"]: r["status"] for r in conn.execute("select video_id,status from videos")}
assert rows == {VID[0]: "queued", VID[1]: "rejected"}, rows
assert (tmp / "dl" / f"{VID[0]}.mp4").exists() and not (tmp / "dl" / f"{VID[1]}.mp4").exists()
assert ("answer", "Already queued.") in api.log and any("not allowed" in x[1] for x in api.log if x[0] == "answer")
assert any("Press Approve to retry" in x[1] for x in api.log if x[0] == "answer")
print("listener ok")

H(press(VID[3], "approve")); H(press(VID[2], "approve"))     # now both download fine
assert store.get_video(conn, VID[3])["status"] == "queued"

class P:
    def __init__(s, outcomes): s.o, s.calls = list(outcomes), 0
    def post(s, cfg, path, details):
        s.calls += 1; r = s.o.pop(0)
        if isinstance(r, Exception): raise r
        return r
yt, fb, ig = P(["yt1", "yt2", "yt3"]), P([PostError("quota"), "fb2", "fb3"]), P([PostUncertain("timeout"), "ig2", "ig3"])
cfg["env"]["TELEGRAM_BOT_TOKEN"] = ""      # no notices in this test
cfg["schedule"]["videos_per_slot"] = 3
res = dict(scheduler.run_slot(cfg, conn, {"youtube": yt, "facebook": fb, "instagram": ig}, notify=False))
print(res)
first, second, third = VID[0], VID[2], VID[3]    # queue order = approval order
assert res[first] == "partial"                    # facebook failed -> retry later; instagram uncertain -> never retried
assert res[second] == "posted" and res[third] == "posted"
assert Path(store.get_video(conn, first)["file_path"]).exists()      # kept for the retry
assert not Path(cfg["downloads_dir"], f"{second}.mp4").exists()      # deleted after full success
st = store.platform_state(conn, first); assert st["instagram"]["status"] == "uncertain" and st["facebook"]["status"] == "failed"

# next slot: only facebook for the first video is retried; nothing is posted twice
yt2, fb2, ig2 = P([]), P(["fb-retry"]), P([])
res = dict(scheduler.run_slot(cfg, conn, {"youtube": yt2, "facebook": fb2, "instagram": ig2}, notify=False))
assert res == {first: "posted"} and (yt2.calls, fb2.calls, ig2.calls) == (0, 1, 0), (res, yt2.calls, fb2.calls, ig2.calls)
assert not Path(cfg["downloads_dir"], f"{first}.mp4").exists()
assert scheduler.run_slot(cfg, conn, {"youtube": yt2}, notify=False) == []      # empty queue: no post
print("scheduler ok")

# --- one video per slot, oldest first; an empty bucket posts nothing
def queue(n):
    vid = "bbbbbbbb-0000-4000-8000-00000000000%d" % n
    dest = tmp / "dl" / f"{vid}.mp4"; dest.write_bytes(b"v")
    store.add_video(conn, {"video_id": vid, "title": f"Q{n}", "caption": "c", "hashtags": ["#a"], "source_url": "", "credits": ""},
                    "queued", str(dest), -100, 7, "F", 42)
    return vid
q = [queue(n) for n in (1, 2, 3)]
cfg["schedule"]["videos_per_slot"] = 1
only_ig = P(["i1", "i2", "i3"])
assert dict(scheduler.run_slot(cfg, conn, {"instagram": only_ig}, notify=False)) == {q[0]: "posted"}      # first slot: oldest only
assert dict(scheduler.run_slot(cfg, conn, {"instagram": only_ig}, notify=False)) == {q[1]: "posted"}
assert dict(scheduler.run_slot(cfg, conn, {"instagram": only_ig}, notify=False)) == {q[2]: "posted"}
assert scheduler.run_slot(cfg, conn, {"instagram": only_ig}, notify=False) == [] and only_ig.calls == 3  # empty: nothing posted
print("one per slot ok")

# --- slot timing: 11:00, 17:00, 22:00, each once; a late start never bunches posts
from zoneinfo import ZoneInfo
cfg["schedule"].update(post_times=["11:00", "17:00", "22:00"], catchup_minutes=120, timezone=None)
d = lambda h, m=0, day=7: datetime(2026, 11, day, h, m)
assert scheduler.slot_times(cfg) == [(11, 0), (17, 0), (22, 0)]
assert scheduler.due_slot(cfg, conn, d(10, 59)) is None
key = scheduler.due_slot(cfg, conn, d(11, 1)); assert key == "2026-11-07 11:00", key
scheduler.mark_slot_started(conn, key)
assert scheduler.due_slot(cfg, conn, d(11, 30)) is None and scheduler.due_slot(cfg, conn, d(16, 59)) is None   # already ran
assert scheduler.due_slot(cfg, conn, d(17, 0)) == "2026-11-07 17:00"
scheduler.mark_slot_started(conn, "2026-11-07 17:00")
assert scheduler.due_slot(cfg, conn, d(22, 5)) == "2026-11-07 22:00"
scheduler.mark_slot_started(conn, "2026-11-07 22:00")
assert scheduler.due_slot(cfg, conn, d(23, 59)) is None and scheduler.due_slot(cfg, conn, d(10, 0, day=8)) is None
assert scheduler.due_slot(cfg, conn, d(11, 0, day=8)) == "2026-11-08 11:00"                                  # next day starts again

store.kv_set(conn, "last_slot", "")                  # service started at 22:30 after being off all day: ONE post (22:00), not three
assert scheduler.due_slot(cfg, conn, d(22, 30)) == "2026-11-07 22:00"
scheduler.mark_slot_started(conn, "2026-11-07 22:00")
assert scheduler.due_slot(cfg, conn, d(22, 31)) is None

store.kv_set(conn, "last_slot", "")                  # started at 20:30: the 17:00 slot is 3.5 h old, too late -> skipped
assert scheduler.due_slot(cfg, conn, d(20, 30)) is None and scheduler.due_slot(cfg, conn, d(20, 31)) is None
assert scheduler.due_slot(cfg, conn, d(22, 0)) == "2026-11-07 22:00"                                          # waits for the real slot

store.kv_set(conn, "last_slot", "")                  # started at 18:30: 17:00 is 90 min old, still inside the grace period
assert scheduler.due_slot(cfg, conn, d(18, 30)) == "2026-11-07 17:00"

# --- timezone: slot times are read in Asia/Kolkata whatever the server clock says
cfg["schedule"]["timezone"] = "Asia/Kolkata"
store.kv_set(conn, "last_slot", "")
ist = lambda h, m=0: datetime(2026, 11, 7, h, m, tzinfo=ZoneInfo("Asia/Kolkata"))
assert scheduler._clock(cfg).tzinfo is not None
assert scheduler.due_slot(cfg, conn, ist(10, 59)) is None and scheduler.due_slot(cfg, conn, ist(11, 1)) == "2026-11-07 11:00"
assert scheduler.next_slot(cfg, ist(11, 30)).strftime("%H:%M") == "17:00"
assert scheduler.next_slot(cfg, ist(23, 0)).strftime("%Y-%m-%d %H:%M") == "2026-11-08 11:00"
for bad in (["25:00"], ["9am"]):
    try: settings._check_schedule({"post_times": bad}); raise AssertionError("bad time accepted")
    except SystemExit: pass
try: settings._check_schedule({"post_times": ["11:00"], "timezone": "Mars/Base"}); raise AssertionError("bad timezone accepted")
except SystemExit: pass
print("slot timing ok")

# --- Instagram caption keeps at most 5 hashtags; other platforms keep them all
from poster import details as _details
_d = _details.build({"title": "T", "caption": "Cap", "hashtags": ["#a", "#b", "#c", "#d", "#e", "#f", "#g"], "source_url": "", "credits": ""})
assert _d["instagram"]["caption"].count("#") == 5 and "#f" not in _d["instagram"]["caption"], _d["instagram"]["caption"]
assert "#g" in _d["facebook"]["description"] and "#g" in _d["youtube"]["description"]
print("hashtag cap ok")
