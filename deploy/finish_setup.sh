#!/usr/bin/env bash
# Finish setup on the EXISTING hl-recorder instance (use this instead of re-running aws_launch.sh).
# Safe to re-run: re-copies the project, re-runs setup, rewrites the cron lines.
set -euo pipefail
export AWS_DEFAULT_REGION="${REGION:-ap-northeast-1}"
ACCT="$(aws sts get-caller-identity --query Account --output text)"
BUCKET="${BUCKET:-hl-data-$ACCT}"
KEYFILE="$HOME/.ssh/hl-key.pem"
PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"

IP="$(aws ec2 describe-instances --filters Name=tag:Name,Values=hl-recorder Name=instance-state-name,Values=running \
      --query 'Reservations[0].Instances[0].PublicIpAddress' --output text)"
[[ "$IP" != "None" && -n "$IP" ]] || { echo "no running instance named hl-recorder found"; exit 1; }
echo "instance at $IP, bucket $BUCKET"

SSH=(ssh -i "$KEYFILE" -o StrictHostKeyChecking=accept-new -o ConnectTimeout=5 "ubuntu@$IP")
for _ in $(seq 1 30); do "${SSH[@]}" true 2>/dev/null && break || sleep 5; done

rsync -a --exclude data --exclude .venv --exclude __pycache__ -e "ssh -i $KEYFILE -o StrictHostKeyChecking=accept-new" "$PROJECT_DIR" "ubuntu@$IP:~/"
"${SSH[@]}" "cd ~/stat-arb-claude && ./deploy/setup_ec2.sh"
"${SSH[@]}" "(crontab -l 2>/dev/null | grep -v hl-recorder-cron; \
  echo '0 * * * * BUCKET=$BUCKET /home/ubuntu/stat-arb-claude/deploy/sync_to_s3.sh >> /home/ubuntu/sync.log 2>&1 # hl-recorder-cron'; \
  echo '30 3 * * * cd /home/ubuntu/stat-arb-claude && .venv/bin/python scripts/pull_history.py >> /home/ubuntu/pull.log 2>&1 # hl-recorder-cron') | crontab -"
sleep 8
"${SSH[@]}" 'systemctl is-active hl-recorder; tail -5 ~/recorder.log'
echo "Done. Instance $IP"
