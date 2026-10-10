#!/usr/bin/env bash
# Run on your Mac. Pushes the project to the EC2 box and STARTS the forward shadow run.
# This starts the official forward evidence period for PR-20261010-spot-perp-carry.
# Run ./deploy/finish_setup.sh first if you changed code since the last deploy.
set -euo pipefail
export AWS_DEFAULT_REGION="${REGION:-ap-northeast-1}"
KEYFILE="$HOME/.ssh/hl-key.pem"
PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
"$PROJECT_DIR/.venv/bin/python" "$PROJECT_DIR/scripts/prereg.py" verify   # refuse to start if the registry/file was tampered
IP="$(aws ec2 describe-instances --filters Name=tag:Name,Values=hl-recorder Name=instance-state-name,Values=running \
      --query 'Reservations[0].Instances[0].PublicIpAddress' --output text)"
[[ "$IP" != "None" && -n "$IP" ]] || { echo "no running hl-recorder instance"; exit 1; }
read -r -p "Start the forward shadow period on $IP now? This is the official start. [y/N] " ok
[[ "$ok" == "y" ]] || { echo "aborted"; exit 1; }
rsync -a --exclude data --exclude .venv --exclude __pycache__ -e "ssh -i $KEYFILE -o StrictHostKeyChecking=accept-new" "$PROJECT_DIR" "ubuntu@$IP:~/"
rsync -a -e "ssh -i $KEYFILE" "$PROJECT_DIR/research/" "ubuntu@$IP:~/stat-arb-claude/research/"
ssh -i "$KEYFILE" "ubuntu@$IP" 'cd ~/stat-arb-claude && chmod +x deploy/run_carry_shadow.sh && mkdir -p data/shadow \
  && sudo cp deploy/hl-shadow.service /etc/systemd/system/ && sudo systemctl daemon-reload \
  && sudo systemctl enable hl-shadow && sudo systemctl restart hl-shadow && sleep 15 \
  && systemctl is-active hl-shadow && tail -5 ~/shadow.log'
echo "Started (or resumed from the existing log). The next daily decision is at 00:05 UTC; if this is a fresh session it will hold nothing until then."
