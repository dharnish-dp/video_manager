# Deploying to a server (AWS EC2, Ubuntu 24.04)

These are the exact steps used for the first deployment (27 Nov 2026). Result: Telegram approvals and Instagram posting run on the
server, three posts a day (11:00, 17:00, 22:00 IST), no inbound ports except SSH, about 20 MB of RAM.

Files in this folder:
- `setup-server.sh`: the base server setup (packages, timezone, swap, firewall, security updates, Python environment, tests).
- `video-manager.service`: the systemd unit that keeps `manager.py run` running, restarts it on a crash and starts it on boot.

## 1. Launch the server (AWS console, region Asia Pacific (Mumbai) ap-south-1)
| Setting | Value | Why |
|---|---|---|
| Name | `video-manager-prod` | |
| AMI | Ubuntu Server 24.04 LTS, 64-bit (x86) | Python 3.12, supported to 2029 |
| Instance type | `t3.micro` (1 vCPU, 1 GiB) | the service uses about 20 MB RAM; free-tier eligible on some accounts |
| Key pair | new, ED25519, `.pem`, name `video-manager` | the only way to log in. Downloaded once: keep it safe |
| Public IP | auto-assign: enable | needed for SSH |
| Security group | **SSH (22) only, source "My IP"** | no other inbound port is needed. Not `0.0.0.0/0` |
| Outbound rules | leave the default (all) | Telegram, Meta, apt, GitHub, PyPI need it |
| Storage | **25 GiB gp3, Encrypted** | videos wait in a queue; the free tier allows up to 30 GB |
| Advanced: credit specification | **Standard** | the CPU can never bill for surplus credits |
| Advanced: metadata version | **V2 only (token required)** | blocks a class of credential-theft attacks |
| Advanced: termination protection | **Enable** | stops an accidental "Terminate" deleting the server and `.env` |
| File systems | None | videos live on the server's own disk |

Also create a **monthly budget alert** (Billing, Budgets) of about $15 so a surprise charge reaches you by email.

If SSH times out later, your home IP probably changed: edit the security group and set the SSH source to "My IP" again.

## 2. Connect (on your computer)
```bash
chmod 400 ~/Downloads/video-manager.pem
ssh -i ~/Downloads/video-manager.pem ubuntu@PUBLIC_IP
```
The login user on Ubuntu AMIs is `ubuntu`. Everything below runs as that user.

## 3. Get the code and run the base setup (on the server)
```bash
git clone https://github.com/dharnish-dp/video_manager.git ~/video_manager
bash ~/video_manager/deploy/setup-server.sh
```
- If `git clone` asks for a username and password, the repo is private: use a read-only deploy key, never your GitHub password.
- The script is safe to run twice. It ends by printing memory, swap and the date, and prints `tests ok` when the four test groups pass.
- If you prefer to do it by hand, the script is short and readable: it is the same commands, in order.

## 4. Bring the secrets across (on your computer, a separate terminal)
```bash
scp -i ~/Downloads/video-manager.pem /path/to/video_manager/.env ubuntu@PUBLIC_IP:~/video_manager/.env
```
Then on the server:
```bash
cd ~/video_manager
chmod 600 .env
sed -i '/^FACEBOOK_APP_ID=/d;/^FACEBOOK_APP_SECRET=/d' .env     # setup-only values, not needed here
.venv/bin/python manager.py check
```
`check` posts nothing. Expect `[ok]` for the bot, chat, allowed approvers, schedule and Instagram credentials, and `[--] disabled` for
YouTube and Facebook. Do not continue while any line says `FAIL`.

## 5. Install and start the service
```bash
sudo cp deploy/video-manager.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now video-manager
sudo systemctl status video-manager --no-pager
```
What these do: copy the instruction sheet to where Linux looks for services; re-read the sheets; `enable` starts it on every boot and
`--now` also starts it immediately; `status` shows whether it is running. You want `Active: active (running)`.
The unit already uses `User=ubuntu` and `/home/ubuntu/video_manager`; edit those two if you use another user or folder.

## 6. Prove it works
1. Press **Approve** on a video in the Telegram group. The buttons change to "Approved - queued" within seconds.
2. `.venv/bin/python manager.py status` shows 1 waiting and the next slot.
3. It posts by itself at the next slot. To post right now, run `.venv/bin/python manager.py post` (**this publishes publicly**).

**Only one machine may run the manager per bot token.** Stop any copy on your laptop (`pgrep -fl manager.py` should print nothing).

## Everyday commands (on the server)
| Task | Command |
|---|---|
| Is it running? | `systemctl is-active video-manager` or `sudo systemctl status video-manager --no-pager` |
| Last 50 log lines | `journalctl -u video-manager -n 50 --no-pager` |
| Live log (Ctrl-C only stops watching) | `journalctl -u video-manager -f` |
| Errors only | `journalctl -u video-manager -p err --no-pager` |
| Queue and next slot | `cd ~/video_manager && .venv/bin/python manager.py status` |
| Restart | `sudo systemctl restart video-manager` |
| Stop / start | `sudo systemctl stop video-manager` / `sudo systemctl start video-manager` |
| Update the code | `cd ~/video_manager && git pull && .venv/bin/pip install -r requirements.txt && sudo systemctl restart video-manager` |
| Remove the service | `sudo systemctl disable --now video-manager` |

Update just after a slot has finished, not within a few minutes of 11:00, 17:00 or 22:00. A restart in the middle of an upload leaves
that post marked `uncertain` (never retried, check the Instagram profile).

## What you will see in the log
- `Listening for Approve/Reject presses ...`: the Telegram listener is up.
- `<video id> approved by <user id>, downloaded N MB`: an approval was processed.
- `Posting slot 2026-11-28 11:00 ...` then `<id> -> instagram ...`: a slot is running.
- `nothing queued, no posts this slot`: the queue was empty, so nothing was posted.
- Log timestamps use the server's timezone. The base setup sets Asia/Kolkata; before that they are UTC (add 5 h 30 min).

## Problems we met, and the fix
| Symptom | Cause | Fix |
|---|---|---|
| `ensurepip is not available` when creating `.venv` | `python3-venv` missing | `sudo apt -y install python3-venv`, then `rm -rf .venv` and create it again |
| SSH `Connection timed out` | your IP is no longer in the security group | set the SSH source to "My IP" again |
| Log times look 5.5 hours behind | the server is still on UTC | `sudo timedatectl set-timezone Asia/Kolkata` (slots are unaffected; they use `schedule.timezone`) |
| Approve does nothing | a second copy is polling Telegram, or the service is stopped | stop the other copy; `systemctl status video-manager` |
| `post` published a video unexpectedly | `post` is a real run, not a test | use it only when you mean to post now |
| `post --dry-run` emptied the queue | dry run still marks videos posted and deletes their files | do not use it against a real queue |

## Later: backups, alerts, hardening
See `docs/deployment.md` sections 5 and 6: nightly SQLite backup, a heartbeat alert if the service stops, systemd sandboxing options,
and the list of known gaps. Cost and sizing are in section 2 and 7 of the same file. How the posting logic and slots work is in section 1.
