#!/usr/bin/env bash
# Runs the PRE-REGISTERED spot-perp carry shadow session. Resumes the newest log for this pre-registration if one
# exists (so restarts/crashes continue the same hash-chained record); otherwise starts a fresh session.
set -euo pipefail
cd /home/ubuntu/stat-arb-claude
PID="PR-20261010-spot-perp-carry"
PY=.venv/bin/python
LAST="$(ls -t data/shadow/*-spot_perp_carry.jsonl 2>/dev/null | head -1 || true)"
ARGS=(--strategy spot_perp_carry --coins BTC ETH HYPE @142 @151 @107 --prereg "$PID"
      --max-pos 125 --max-gross 700 --spot-fee-bps 7 --fee-bps 4.5 --slip-bps 1.0)
if [[ -n "$LAST" ]]; then exec "$PY" -u scripts/run_shadow.py "${ARGS[@]}" --resume "$LAST"; fi
exec "$PY" -u scripts/run_shadow.py "${ARGS[@]}"
