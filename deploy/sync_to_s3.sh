#!/usr/bin/env bash
# Hourly: push recorded data to S3, then drop local files older than 2 days (only after a clean sync).
set -euo pipefail
export PATH="$PATH:/snap/bin"   # cron's PATH doesn't include snap binaries
: "${BUCKET:?set BUCKET, e.g. export BUCKET=my-hl-data}"
cd /home/ubuntu/stat-arb-claude
aws s3 sync data/l2   "s3://${BUCKET}/l2"   --only-show-errors
aws s3 sync data/hist "s3://${BUCKET}/hist" --only-show-errors
# the shadow-trading audit logs ARE the evidence: back them up (never deleted locally by the cleanup below)
[ -d data/shadow ] && aws s3 sync data/shadow "s3://${BUCKET}/shadow" --only-show-errors || true
find data/l2 -type f -mtime +2 -delete
find data/l2 -type d -empty -delete
