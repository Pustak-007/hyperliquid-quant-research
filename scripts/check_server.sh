#!/usr/bin/env bash
# Read-only health check of the forward shadow run + recorder on the EC2 box. Reads values from .env.local.
# Prints: server time, service states, last log lines, problems recorded, the latest daily-decision metadata,
# and the S3 backup freshness (needs a valid `aws login` session; skipped otherwise).
set -uo pipefail
cd "$(dirname "$0")/.."
[[ -f .env.local ]] || { echo "missing .env.local (copy .env.local.example and fill it in)"; exit 1; }
set -a; source .env.local; set +a
KEY="${HL_KEY/\$HOME/$HOME}"
echo "local: $(date '+%F %T %Z') | UTC: $(date -u '+%F %T')"
ssh -i "$KEY" -o BatchMode=yes -o ConnectTimeout=20 "ubuntu@$HL_HOST" 'bash -s' <<'REMOTE' || echo "!! SSH FAILED (see HANDOFF.md > Troubleshooting access)"
echo "server UTC: $(date -u '+%F %T')"; uptime; free -m | sed -n 1,2p
echo -n "services: "; systemctl is-active hl-shadow hl-recorder | tr '\n' ' '; echo
echo "--- shadow.log (last 2):"; tail -2 ~/shadow.log | cut -c1-260
D=~/stat-arb-claude/data/shadow
echo "--- records by kind:"; cat $D/*.jsonl | grep -o '"kind":"[a-z_]*"' | sort | uniq -c
echo "--- latest daily-decision metadata:"
grep -h '"_meta"' $D/*.jsonl | tail -1 | python3 -c "
import sys,json
for l in sys.stdin:
    r=json.loads(l); st=r['data']['strat_state']
    print('active:',st['active'],'| last_eval_day:',st['last_eval_day'],'| meta:',st['signals'].get('_meta'))
    print('signals (F14%,F3% APR):',{k:(round(v['f14']*100,1),round(v['f3']*100,1)) for k,v in st['signals'].items() if k!='_meta' and v.get('f14') is not None})"
echo "--- chain integrity:"; cd ~/stat-arb-claude && .venv/bin/python -c "
import glob,sys; sys.path.insert(0,'.')
from statarb.audit import verify
for f in sorted(glob.glob('data/shadow/*.jsonl')): print(f, verify(f)[2])"
REMOTE
echo "--- S3 backups (needs aws login):"
AWS_DEFAULT_REGION="$HL_REGION" aws s3 ls "s3://$HL_BUCKET/shadow/" 2>&1 | tail -2
