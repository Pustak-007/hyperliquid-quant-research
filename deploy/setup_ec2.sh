#!/usr/bin/env bash
# Run once on a fresh Ubuntu 22.04/24.04 instance, from inside ~/stat-arb-claude.
set -euo pipefail
sudo apt-get update -y && sudo apt-get install -y python3-venv rsync
# Ubuntu 24.04 dropped the apt awscli package; use the snap (AWS CLI v2)
command -v aws >/dev/null || sudo snap install aws-cli --classic
cd ~/stat-arb-claude
python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
mkdir -p data/l2 data/hist
sudo cp deploy/hl-recorder.service /etc/systemd/system/hl-recorder.service
sudo systemctl daemon-reload
sudo systemctl enable hl-recorder
sudo systemctl restart hl-recorder   # picks up code/unit changes on re-runs
echo "recorder started. Check: systemctl status hl-recorder ; tail -f ~/recorder.log"
echo "Now add the cron jobs (see deploy/README.md)."
