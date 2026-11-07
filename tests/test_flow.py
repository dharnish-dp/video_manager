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

# slot timing
cfg["schedule"]["post_time"] = "18:00"
assert not scheduler.slot_due(cfg, conn, datetime(2026, 11, 7, 17, 59))
assert scheduler.slot_due(cfg, conn, datetime(2026, 11, 7, 18, 1))
scheduler.mark_slot_started(conn, datetime(2026, 11, 7, 18, 1))
assert not scheduler.slot_due(cfg, conn, datetime(2026, 11, 7, 23, 0)) and scheduler.slot_due(cfg, conn, datetime(2026, 11, 8, 18, 0))
print("slot timing ok")
