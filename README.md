<div align="center">

# Honest Quant: Hyperliquid Perpetuals Research

**Pre-registered hypotheses · realistic costs · tamper-evident paper trading · every failure on the record**

![Python](https://img.shields.io/badge/python-3.12-blue)
![Tests](https://img.shields.io/badge/tests-31%20passing-brightgreen)
![Trading](https://img.shields.io/badge/real%20money-none%20(paper%20only)-lightgrey)
![Ideas tested](https://img.shields.io/badge/ideas%20tested-6-orange)

</div>

---

Most trading research you see online is a backtest that looks great because someone tried a hundred variants and kept the
best one. This project goes the other way. Every idea is **written down and cryptographically locked before it is tested**,
costs are modelled pessimistically, live paper trading is recorded in a **hash-chained log that can't be quietly edited**, and
failures are published next to successes.

It's a one-person research stack for [Hyperliquid](https://hyperliquid.xyz) perpetual futures: data pipelines, a cost-aware
backtester, a paper-trading engine that walks the real order book, and an AWS deployment that runs it 24/7.

## Results at a glance

| # | Idea | How it was tested | Verdict |
|---|------|-------------------|---------|
| E-01 | BTC-beta pair-trading daemon | Code review | ❌ Rejected: not actually market-neutral, no costs, stale models |
| E-02/03 | Hourly residual reversal (25 liquid perps) | Signal scan + rank-weighted portfolio, bootstrap nulls | ❌ Real but tiny: ~1–1.5 bps edge vs 2.5–6.5 bps costs |
| E-04 | Cross-sectional funding carry | 9 configs vs circular-shift null | ❌ Funding persistent (IC ≈ 0.6), but price noise swamps it |
| **E-06** | **Spot–perp cash-and-carry (BTC, ETH, HYPE)** | **Locked pre-registration → live paper run on AWS from 2026-10-09 (≥ 8 weeks required)** | ⚠️ **Incomplete: crashed after 11.5 days (unmonitored), +0.04% net. Disclosed as [DEV-02](research/research_log.md)** |
| E-08 | Stock-perp sector pairs (MU/SNDK, AMD/INTC, COIN/CRCL) | Locked pre-registration → one historical gate run | ❌ Gross edge ≈ $0; 206 round trips of costs sank it |
| E-09 | Stock-perp funding-differential carry | Locked pre-registration → one historical gate run | ❌ Residual price risk ≫ funding collected |

About 73 configurations have been evaluated in total, and all of them are counted in [`research/research_log.md`](research/research_log.md).
That count is what lets a reader judge whether any "significant" result is just luck.

> **The honest headline:** at retail costs, small statistical edges keep dying on fees and slippage. The one structural idea
> (funding carry, worth roughly **$20–40 a year on $500**) earned funding at about the expected rate in its live paper run, but that run
> crashed after 11.5 days and went unnoticed, so it is recorded as incomplete instead of being quietly re-run. The value here is the process, not the P&L.

## How it works

```mermaid
flowchart LR
    A[Idea] --> B[Pre-registration<br/>hypothesis, rules, costs,<br/>pass/kill criteria]
    B -->|SHA-256 locked into<br/>registry hash chain| C{Historical gate run<br/>one config, no tuning}
    C -->|fails| F[Logged as failed<br/>research_log.md]
    C -->|passes| D[Forward paper trading on AWS<br/>live order book, hash-chained log]
    D --> E[Tearsheet scores<br/>pre-committed S1–S5]
    E -->|pass| G[$50 live calibration]
    E -->|fail| F
```

### The integrity machinery
- **Pre-registration** (`scripts/prereg.py`): a hypothesis, its exact rules, cost model, trial budget and pass/kill thresholds are written
  *before* any test. Locking hashes the file into `research/registry.jsonl`, a hash chain where editing any locked file breaks `verify`.
- **Tamper-evident logs** (`statarb/audit.py`): every decision, fill, funding payment and equity snapshot is appended with the SHA-256 of the
  previous record. Delete, edit or reorder one line and every hash after it breaks.
- **Trial counting**: every variant evaluated is logged, including the failures, so multiple-testing luck stays visible.
- **Disclosed deviations**: when the live run did something the plan didn't say (a start-up bug, [DEV-01](research/research_log.md)), it was
  written up instead of being quietly restarted.

### Realistic execution
- Fills **walk the live L2 order book** (`statarb/fills.py`) plus an extra slippage haircut, with per-instrument taker fees.
- Actual hourly funding is charged; spot and perp are marked separately, so basis moves show up in P&L.
- Guards for stale books, feed drops and margin distance-to-liquidation, all logged.

## Repo map

```
statarb/        core library
  audit.py        hash-chained append-only log (+ verify)
  fills.py        taker fills by walking the order book
  shadow.py       paper-trading engine; resumes from its own log after restarts
  strategies.py   SpotPerpCarry (the pre-registered live strategy)
  backtest.py     cost-aware vectorised backtester    inference.py  block bootstrap, circular-shift nulls
  signals.py      PCA factor residuals, neutral weights margin.py   liquidation-distance monitor
scripts/        pull_history · record_l2 (websocket recorder) · run_shadow · prereg · tearsheet
                hip3_* (stock-perp survey, data pull, gate runs) · check_server
research/       prereg/ (locked documents) · registry.jsonl (hash chain) · research_log.md (every test, every failure)
deploy/         one-shot AWS launch, systemd units, hourly S3 backup
tests/          31 unit tests: fills, audit chain, engine, resume, carry rules, margin, tearsheet
```

## Quickstart

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m unittest tests.test_core          # 31 tests
.venv/bin/python scripts/prereg.py verify             # is the registry chain intact?
.venv/bin/python scripts/pull_history.py              # candles + funding (rate-limit aware, resumable)
.venv/bin/python scripts/run_shadow.py --strategy demo_plumbing --coins BTC ETH --exploratory --duration 20   # smoke test
.venv/bin/python scripts/tearsheet.py data/shadow/<log>.jsonl   # score a shadow run against S1–S5
```

New idea? `scripts/prereg.py new <slug>` → fill every section → `lock` → *then* test.

## Lessons learned (the expensive way)
- **A significant statistic is not an economic edge.** The hourly reversal was statistically real and still lost money after costs.
- **Costs decide everything at small size.** A signal that pays a fund with rebates and maker execution loses at retail taker fees.
- **Hedges must be exact.** "Similar" stocks (correlation 0.7–0.8) leave enough residual noise to bury a funding edge.
- **Test the start-up path, not just steady state.** Both live-run deviations (DEV-01, DEV-02) came from start-up code.
- **An unmonitored experiment is an unfinished experiment.** Automated health checks and alerts belong in version one.
- **Rank weights, not z-weights.** Extreme movers trend; z-scores hand them the most capital.

## Further reading
- [`EXPLANATIONS.md`](EXPLANATIONS.md): the ideas and terms in plain language, and why each decision was made
- [`research/research_log.md`](research/research_log.md): the full record of every experiment
- [`PROGRESS.md`](PROGRESS.md): timeline and known issues

---

<sub>Paper trading only: no real orders, no exchange keys in this repo. Nothing here is investment advice.</sub>
