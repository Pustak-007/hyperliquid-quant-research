# stat-arb-claude

> **New here (human or Claude)?** Start with [`CLAUDE.md`](CLAUDE.md) → [`HANDOFF.md`](HANDOFF.md) → [`PROGRESS.md`](PROGRESS.md) → [`EXPLANATIONS.md`](EXPLANATIONS.md).

Hyperliquid perp stat-arb research + shadow-trading stack.

Order of work: 1) data  2) backtester w/ realistic costs  3) factor-residual signal, walk-forward
4) shadow trading against live L2  5) $50 live to calibrate execution  6) scale only if live ~ sim.

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # always use .venv/bin/python
# (bare `python3` may point at a different interpreter, e.g. Homebrew's, that lacks the packages)
python scripts/pull_history.py --top 60      # candles (5m, 1h) + funding -> data/hist
python scripts/record_l2.py --top 30         # live L2 + trades -> data/l2 (run on AWS)
```

## Research discipline
```
.venv/bin/python scripts/prereg.py new <slug>          # write the hypothesis + kill criteria BEFORE testing
.venv/bin/python scripts/prereg.py lock <file>         # hash + timestamp into research/registry.jsonl (tamper-evident)
.venv/bin/python scripts/prereg.py verify              # chain intact? any locked file edited?
.venv/bin/python scripts/run_shadow.py --strategy <name> --coins ... --prereg <locked id>   # live paper trading, audit-logged
.venv/bin/python -m unittest tests.test_core           # fills / audit log / engine tests
```
Every idea and its outcome goes in `research/research_log.md`, including failures. Shadow runs without a locked
pre-registration must be flagged `--exploratory` and are never to be presented as evidence.
Anchor the registry/shadow-log head hashes somewhere external (git push, or email yourself) for stronger timestamps.
