"""Configuration for one channel: a config.yaml plus the .env it points to. Credentials only come from the environment.

Everything brand-specific lives in the config file and its .env, so another channel is a second config, not a code change.
"""
import os
import re
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml
from dotenv import dotenv_values

HERE = Path(__file__).resolve().parent


def load(config_path=None):
    """Return the settings dict. Paths are made absolute relative to the config file; secrets are under cfg['env']."""
    path = Path(config_path or HERE / "config.yaml").resolve()
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))     # explicit: the Windows default is not UTF-8
    base = path.parent
    for key in ("db_path", "downloads_dir", "env_file"):
        cfg[key] = str((base / cfg[key]).resolve())
    file_values = dotenv_values(cfg["env_file"]) if Path(cfg["env_file"]).exists() else {}
    # A variable already set in the shell wins over the file, the same rule as tech-shorts.
    cfg["env"] = {**file_values, **{k: v for k, v in os.environ.items() if k in file_values or k.startswith(("TELEGRAM_", "YOUTUBE_", "FACEBOOK_", "INSTAGRAM_"))}}
    cfg["config_path"] = str(path)
    _check_schedule(cfg["schedule"])
    return cfg


def _check_schedule(sched):
    times = sched.get("post_times") or [sched.get("post_time")]
    for t in times:
        if not isinstance(t, str) or not re.fullmatch(r"([01]?\d|2[0-3]):[0-5]\d", t):
            raise SystemExit(f"config.yaml: schedule time {t!r} must look like \"17:00\" (24-hour HH:MM)")
    if sched.get("timezone"):
        try:
            ZoneInfo(sched["timezone"])
        except Exception:
            raise SystemExit(f"config.yaml: unknown timezone {sched['timezone']!r} (use a name like Asia/Kolkata; on Windows run: pip install tzdata)")


def allowed_users(cfg):
    raw = cfg["env"].get("TELEGRAM_ALLOWED_USER_IDS", "") or ""
    return {int(x) for x in raw.replace(" ", "").split(",") if x.lstrip("-").isdigit()}
