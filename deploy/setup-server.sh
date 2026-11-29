#!/usr/bin/env bash
# One-time base setup for a fresh Ubuntu 24.04 server (this is what we did by hand on the AWS t3.micro).
# Run as the normal login user (ubuntu on AWS) from anywhere, after cloning the repo:
#     bash ~/video_manager/deploy/setup-server.sh
# Safe to run twice. It does NOT copy .env and does NOT start the service (see deploy/README.md).
# Optional: TZ_NAME=Asia/Kolkata (default) sets the server's timezone, which only affects log timestamps and `date`;
# the posting slots use schedule.timezone from config.yaml.
set -euo pipefail

TZ_NAME="${TZ_NAME:-Asia/Kolkata}"
cd "$(dirname "$0")/.."
APT="sudo env DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a apt-get -y -q"

echo "== 1/6 packages"
$APT update
$APT upgrade
$APT install python3-venv python3-pip git sqlite3 ufw unattended-upgrades fail2ban

echo "== 2/6 timezone ($TZ_NAME)"
sudo timedatectl set-timezone "$TZ_NAME"

echo "== 3/6 swap (1 GB safety net for a 1 GB server)"
if ! swapon --show | grep -q "/swapfile"; then
    if [ ! -f /swapfile ]; then
        sudo fallocate -l 1G /swapfile
        sudo chmod 600 /swapfile
        sudo mkswap /swapfile
    fi
    sudo swapon /swapfile
fi
grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null

echo "== 4/6 firewall (SSH only; the service makes outbound connections only)"
sudo ufw allow OpenSSH
sudo ufw --force enable

echo "== 5/6 automatic security updates"
sudo dpkg-reconfigure -f noninteractive unattended-upgrades

echo "== 6/6 python environment and tests"
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
.venv/bin/python tests/test_flow.py > /dev/null && echo "tests ok"

echo
free -h
swapon --show
date
echo
echo "Base setup done. Next: copy .env from your computer, run 'manager.py check', then install the service (deploy/README.md steps 4-6)."
