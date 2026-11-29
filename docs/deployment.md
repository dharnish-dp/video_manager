# Deploying video_manager to a Linux server (Instagram only)

Status when written (27 Nov 2026): Instagram verified live; YouTube and Facebook are switched off in `config.yaml`.
Prices are rough and change, so check the provider's page. This runbook has not been executed on a real server yet; run it once and fix what differs.

## 1. How it works (what happens, when)

One process, `manager.py run`, contains two loops:

| Loop | What it does | How often |
|------|--------------|-----------|
| **Listener** | Long-polls Telegram. On **Approve** it downloads that one video, stores its details in SQLite and queues it. On **Reject** it records it and downloads nothing. | continuously (25 s waits) |
| **Scheduler** | Looks at the clock. When one of today's slot times has passed and that slot has not run, it runs it. | every 30 s (`poll_seconds`) |

**The slots** (config: `timezone: Asia/Kolkata`, `post_times: ["11:00", "17:00", "22:00"]`, `videos_per_slot: 1`):
1. At each slot time it takes the **oldest approved** video that is still waiting. Three slots, one video each: **3 posts a day**.
2. The slot times are in `schedule.timezone`, so it does not matter what timezone the server itself is set to.
3. Each post is four Instagram calls: create container, upload bytes, wait until processed, publish (usually 1 to 5 minutes).
4. A short result message is sent in the Telegram group as a reply to that video (`✅ instagram: posted`).
5. When no platform can still be retried, the downloaded file is deleted. The database row stays.

**Example day**
| Time | Event |
|------|-------|
| 09:00 | You approve videos A, B, C, D, E (all are downloaded now and wait in the queue). |
| 11:00 | Slot 1: A posts. |
| 17:00 | Slot 2: B posts. |
| 20:00 | You approve F, G. |
| 22:00 | Slot 3: C posts. D, E, F, G are still waiting. |
| next day 11:00 | D posts (oldest first). If the queue were empty, nothing would be posted that slot. |

**Rules worth knowing**
- **An empty slot is simply skipped.** A video approved at 11:05 after an empty 11:00 slot goes out at 17:00, the next slot.
- **If the server was off at a slot time**, that slot still posts when the service starts, but only within `catchup_minutes` (120) of the slot time. Later than that it is skipped, so an 11:00 post is never made at 21:00.
- **Several missed slots are never bunched together.** After a long outage only the latest slot can fire, once.
- **10 approvals a day but 3 posts a day means the queue grows by about 7 a day.** Each waiting video is about 16 MB on disk (about 110 MB a day, about 3.4 GB a month), and news-style videos go stale. Approve about 3 a day, or decide how long a video may wait.
- **Failures:** if Instagram clearly refuses, that platform is retried at the next slot, up to 3 attempts. If a timeout happens after the upload started, it is marked `uncertain` and is **never retried** (it might be live; check the account).
- **A crash while posting** turns the in-flight row into `uncertain` on the next start, for the same reason.
- **Only one machine may run it** per bot token (Telegram allows one poller). Stop the Mac copy before starting the server.
- **Telegram's bot download limit is 20 MB.** A larger video cannot be approved; the buttons stay so you can retry.

## 2. Sizing

The process is idle almost all day.

| Resource | Needed | Recommended |
|----------|--------|-------------|
| CPU | tiny | 1 vCPU |
| RAM | about 60-100 MB for Python | **1 GB** (+1 GB swap as a safety net). 512 MB works but leaves no room for updates |
| Disk | OS about 5 GB, project and venv about 150 MB, DB under 10 MB, videos about 16 MB each, kept until posted | **25 GB SSD**. A backlog of 100 queued videos is 1.6 GB |
| Network | about 50 MB/day uploads (3 videos x 16 MB) plus the downloads from Telegram | any plan; about 3-5 GB/month |
| Inbound ports | **none** except SSH. Telegram is long polling and Instagram is outbound HTTPS | |

If Service 1 (video rendering) ever runs on the same box, plan for 2 vCPU / 4 GB instead.

## 3. Which server

- **OS:** Ubuntu 24.04 LTS (supported to 2029, Python 3.12 included). Debian 12 is also fine. No Docker needed; a venv plus systemd is simpler and easier to debug.
- **Provider:** any of DigitalOcean, Vultr, Hetzner, AWS Lightsail, Linode. Roughly $4-6/month. Oracle Cloud Always Free or Google e2-micro are $0 with more hassle.
- **Region ("origin"):** pick the one nearest you for fast SSH (for India: Mumbai or Bangalore regions on DigitalOcean, Vultr or Lightsail). Region does not affect Telegram or Meta APIs.
- **Code origin:** the server pulls from `https://github.com/dharnish-dp/video_manager.git` (branch `main`). If the repo is private, create a **read-only deploy key** or fine-grained token for it; never put your personal GitHub password on the server.
- **Domain / HTTPS / load balancer:** not needed.

## 4. Setup runbook (about 30 minutes)

**4.1 First login and users**
On AWS you log in as `ubuntu` with your key pair; root login and passwords are already off, so there is nothing to create. The exact AWS launch
settings and the whole sequence are in [`deploy/README.md`](../deploy/README.md), and `deploy/setup-server.sh` automates 4.2 and the Python environment.
On another provider that gives you only `root`, create a normal user first (`adduser`, add it to `sudo`, copy `authorized_keys`), set
`PermitRootLogin no` and `PasswordAuthentication no` in `/etc/ssh/sshd_config`, and test a second terminal before closing the first.

**4.2 Base packages, firewall, time**
```bash
sudo apt update && sudo apt -y upgrade
sudo apt -y install python3-venv python3-pip git sqlite3 ufw unattended-upgrades fail2ban
sudo ufw default deny incoming && sudo ufw default allow outgoing && sudo ufw allow OpenSSH && sudo ufw --force enable
sudo dpkg-reconfigure -plow unattended-upgrades
sudo timedatectl set-timezone Asia/Kolkata        # optional: nicer logs; slot times use config.yaml's timezone anyway
sudo fallocate -l 1G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

**4.3 Application** (as `ubuntu`)
```bash
git clone https://github.com/dharnish-dp/video_manager.git ~/video_manager
cd ~/video_manager
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python tests/test_flow.py            # should print "... ok" lines, no network
```

**4.4 Secrets and data** (from your laptop)
```bash
scp /Users/ddp/Desktop/video_manager/.env ubuntu@SERVER:~/video_manager/.env
scp /Users/ddp/Desktop/video_manager/video_manager.db ubuntu@SERVER:~/video_manager/   # optional: the cleaned DB (keeps history and Telegram position)
ssh ubuntu@SERVER 'chmod 600 ~/video_manager/.env'
```
Remove `FACEBOOK_APP_SECRET` from the server's `.env`; nothing uses it. Stop any copy running on the Mac first.

**4.5 Verify, then start**
```bash
cd ~/video_manager && .venv/bin/python manager.py check     # Telegram ok, Instagram credentials present, others disabled
sudo cp deploy/video-manager.service /etc/systemd/system/   # edit User= and paths if not "ubuntu"
sudo systemctl daemon-reload && sudo systemctl enable --now video-manager
journalctl -u video-manager -f                               # live log; Ctrl-C leaves it running
```
Do **not** use `post --dry-run` against the real database (it marks videos posted and deletes their files).

**4.6 First real test**: approve one video in Telegram, confirm the "Approved - queued" label, then either wait for the next slot (`manager.py status` shows when) or run `.venv/bin/python manager.py post` once.

## 5. Running it professionally

**Service hardening** (add under `[Service]` in the unit file, then `daemon-reload` and restart)
```
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
ProtectHome=read-only
ReadWritePaths=/home/ubuntu/video_manager
```
Verify it still starts after adding them.

**Backups**
- Nightly SQLite backup (cron as `ubuntu`): `0 3 * * * sqlite3 /home/ubuntu/video_manager/video_manager.db ".backup '/home/ubuntu/backups/vm-$(date +\%F).db'" && find /home/ubuntu/backups -mtime +14 -delete`
- Provider snapshots weekly (about 20% of the server price).
- Keep the Instagram token in a password manager too; the server copy is not the only copy.

**Monitoring**
- systemd restarts it on crash (`Restart=always`).
- Add a heartbeat: a free healthchecks.io check pinged by cron every 5 minutes only if `systemctl is-active --quiet video-manager`. You get an email or Telegram message when it stops.
- Disk: `df -h` monthly; `journalctl --vacuum-time=30d` caps logs.

**Updating**
```bash
cd ~/video_manager && git pull && .venv/bin/pip install -r requirements.txt && sudo systemctl restart video-manager
```
Do it **just after a slot has finished**, not within a few minutes of 11:00, 17:00 or 22:00: a restart in the middle of an upload leaves that post `uncertain`.

**Secrets**
- `.env` is `chmod 600`, owned by `ubuntu`, never in git.
- If a token leaks: Business settings, Users, System users, revoke and regenerate, update `.env`, restart.
- Prefer a token with only `instagram_basic` and `instagram_content_publish`.

**Security checks**: SSH keys only, no root login, firewall allows only SSH, automatic security updates on, fail2ban active.

## 6. Known gaps (honest list)

| Gap | Impact | Fix |
|-----|--------|-----|
| `post --dry-run` writes to the DB and deletes files | Can consume the real queue | Make dry-run read-only (small code change) |
| No alert when the service dies | You notice only when nothing posts | Heartbeat check (section 5) or a Telegram startup message |
| 20 MB Telegram download limit | Bigger videos cannot be approved | Run Telegram's local Bot API server, or keep videos under 20 MB |
| Facebook and YouTube posters untested live | Cannot be switched on yet | Needs a real Facebook Page and Google OAuth; test one at a time |
| Single process, single machine | Downtime means missed slots (it catches up once on restart) | Acceptable at this scale |
| `uncertain` posts need a human | A timeout after upload may or may not be live | Check the Instagram profile; there is no automatic reconciliation |

## 7. Cost summary

| Item | Per month |
|------|-----------|
| Server, 1 vCPU / 1 GB / 25 GB | about $4-6 (about ₹350-500) |
| Backups/snapshots (optional) | about $1 |
| Domain, SSL, load balancer | not needed |
| Telegram, Meta Graph API | free |
| **Total** | **about $4-7** |
| Not included | Service 1 costs (video generation, any AI or voice APIs) |
