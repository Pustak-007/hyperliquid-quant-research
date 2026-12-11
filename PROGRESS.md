# PROGRESS — what has been done (chronological) and where everything is

All times UTC unless stated. Session 1 spanned 2026-10-09 → 2026-10-10. Git history groups the final files into logical
commits; it is a *reconstruction* of the work, not the literal order it happened (the research log and registry carry the real
timestamps).

## Timeline
| When | What | Outcome |
|---|---|---|
| 10-09 | Reviewed the user's original BTC-beta pair-trading daemon (shadow trading at mid price) | Rejected as designed: not beta-neutral, frozen model vs short half-lives, weak cointegration test with ~100 candidates, stuck-position bug after universe rebuild, no costs/slippage (research_log E-01) |
| 10-09 | Built data pipeline: liquid-perp universe, 5m/1h candles + funding history → parquet; hit 429 rate limits, added backoff + resume | 26 liquid perps pulled; ~6 months hourly + funding |
| 10-09 | Built vectorised backtester (fees, slippage, funding, lag), PCA factor-residual signal, neutral weights | Machinery verified with sanity checks (lag insensitivity, time-shuffle null) |
| 10-09 | Horizon scan (24 tests, rank IC, block bootstrap, Bonferroni) | Only 3–6 h reversal significant (IC≈-0.02, stable across thirds); everything else null (E-02) |
| 10-09 | Rank-weighted reversal portfolio, taker vs maker costs, circular-shift null | Gross +3…+27%/yr but not significant vs null; costs 21–228%/yr → **killed by costs** (E-03) |
| 10-09 | Funding persistence + cross-sectional carry portfolio | Funding is highly persistent (IC≈+0.6) but the neutral carry book earns only +5–7%/yr and price P&L dominates; not viable standalone (E-04) |
| 10-09 | Spot-perp feasibility: spot pairs @142/@151/@107/@156 verified, deep books, small basis | Cash-and-carry on BTC/ETH/HYPE ≈ 5–8%/yr on capital, ≈ $25–40/yr on $500 (E-05) |
| 10-10 | AWS: S3 bucket, IAM role (bucket-only), SSH-from-owner-IP security group, t3.small Ubuntu 24.04 in ap-northeast-1; L2 recorder as systemd service + hourly S3 sync | Running; fixed awscli-on-24.04 (snap) and cron PATH issues |
| 10-10 | Research-discipline stack: hash-chained audit log, pre-registration CLI + template, book-walking fill simulator, shadow engine, margin monitor | 29 unit tests passing |
| 10-10 | Pre-registered and **locked** `PR-20261010-spot-perp-carry` (one config, forward-only evidence) | Registry head `9f1926eea4da…` |
| 10-09 18:07 | Forward shadow run started on EC2 | See DEV-01 below |
| 10-10 | Verified Hyperliquid fees (spot 7 / perp 4.5 bps taker) and margin rules; built margin monitor | Liquidation ≈ +48% BTC / +47% ETH / +43% HYPE at the pre-registered 2x |
| 10-10 | Fixed DEV-01 bug; deployed via `session_resume`; added shadow-log S3 backup | `armed_day` present in live decision records (fixed code running) |
| 10-10 13:20 | Attempted post-00:05-UTC check: SSH failed, AWS session expired | Cause found 13:40: VPN tunnel changed the egress IP, which the SSH firewall rule doesn't allow. **Server status still unverified** — see HANDOFF.md |
| 10-10 13:45 | `aws login` + `allow_my_ip.sh` by the user; server verified | Up 21 h, decision fired on time, pairs held, chain intact, S3 fresh (OPS-LOG) |
| 10-10 | Handoff docs, git init, pushed to the GitHub repo (private) | this file |
| 10-10 evening | Built `scripts/tearsheet.py` (S1–S5 scorer + kill checks, 2 tests); first run on 0.8 days of live log | S1/S3 fail only because entry costs are front-loaded; not meaningful yet |
| 10-10 | HIP-3 / RWA perps survey, data pull (29 markets, ~208 days), sector correlations (research_log E-07) | Deep books, long enough history; funding varies widely; weekends quiet; fees for HIP-3 unverified |
| 10-10 | Pre-registered + gate-tested HIP-3 sector-pair mean reversion (E-08) | **FAILED**: net −$56.6 / 199 d; gross ≈ +$5, costs ≈ $62. Not deployed |
| 10-10 | Pre-registered + gate-tested HIP-3 funding-differential carry (E-09) | **FAILED**: net −$26.5, only 2 entries; price noise dominates. Not deployed |
| 10-10 | Researched Theo Quant (firm behind the user's strategy screenshot): site read (E-10) | HK fund, ~19 CEX, $40M ADV, institutional setup; no returns/fees/signals public |
| 12-11 | Downloaded all S3 data to the Mac (verified byte-for-byte), then deleted every AWS resource | AWS at $0/month; data only on the Mac (`data/s3_archive`, `data/recovery`) |
| 12-11 | Showcase repo made public (history rewritten: owner-only authorship); AWS account found closed (credits used up), upgraded, data recovered; carry run had crashed 10-21 | Pre-registration incomplete (DEV-02); resources deleted except the owner's old bot + S3 |
| 10-11 | **Goal clarified: build a business around the skill, not just a record.** Strategy advice given: trading $500 will not be the business; options = freelance quant/data work, paid data/research product, tools, (later) managed money | See HANDOFF §0 |

## Findings in one table
| Idea | Verdict | Why |
|---|---|---|
| BTC-beta pair daemon (original) | Rejected as designed | Not neutral; stale models; no costs |
| Hourly factor-residual reversal/momentum (25 coins, 6 mo) | No tradeable edge | Real but tiny (IC≈-0.02); costs 2.5–6.5 bps vs ≈1–1.5 bps edge per unit turnover |
| Cross-sectional funding carry (market-neutral) | Not viable alone | Funding +5–7%/yr, price noise swamps it, flips between halves |
| Spot-perp carry (BTC/ETH/HYPE) | **Under forward test** | Structural, persistent funding; small dollars; baseline + execution calibration |
| HIP-3 sector-pair mean reversion (E-08) | Failed gate | Gross edge ≈ 0; taker costs swamp it |
| HIP-3 funding-differential carry (E-09) | Failed gate | Residual price risk ≫ funding collected; 2 entries only |

Total variants evaluated so far (all exploratory except the one pre-registered): ≈ 70. Keep the running count in
`research/research_log.md`.

## The live experiment (the main asset)
- Defined by `research/prereg/PR-20261010-spot-perp-carry.md` (locked). Rules: each UTC day 00:05, enter a coin if trailing
  14-day mean funding ≥ 5% APR and trailing 72 h mean > 0; exit if 14-day < 2% APR or 72 h < 0; $110 notional per coin, equal
  units spot/perp, ≤2x perp leverage. Costs: perp 4.5 bps, spot 7 bps taker, +1 bp slippage, order-book walk, actual funding.
- Forward period: ≥ 8 weeks from 2026-10-09 18:07:53 UTC; success S1–S5 and kill rules in sections 7–8 of that document;
  then $50 live for ≥ 4 weeks only if it passes.
- **DEV-01 (documented deviation):** the session entered all three pairs at start (18:08 UTC) instead of waiting for a 00:05
  UTC decision, due to a gate bug. Signal data was correct (no look-ahead); execution was ~18 h later than a strict schedule. Fixed
  and deployed 2026-10-10 via `session_resume`. Full write-up in `research/research_log.md`.

## Repo map
```
CLAUDE.md  HANDOFF.md  PROGRESS.md  EXPLANATIONS.md  README.md      docs (start with CLAUDE.md)
statarb/
  universe.py      liquid-perp universe from exchange metadata
  data.py          load parquet candles/funding into aligned panels
  signals.py       PCA factor residuals, neutral weights (rank/z), generic weights_from_signal
  backtest.py      cost-aware vectorised backtest + stats
  inference.py     block bootstrap, circular-shift permutation null
  fills.py         taker fill by walking the order book (notional- or quantity-sized)
  shadow.py        paper-trading engine: decisions/fills/funding/equity → audit log; resume from log
  strategies.py    DemoPlumbing (NOT a strategy), SpotPerpCarry (the pre-registered one)
  margin.py        perp-short liquidation-distance monitor
  audit.py         hash-chained append-only log (+ verify)
scripts/
  pull_history.py  candles + funding (rate-limit aware)      record_l2.py   websocket L2+trades recorder
  run_backtest.py  grid on train/test split                   signal_scan.py horizon scan with significance
  rank_check.py    rank-weighted reversal portfolio check     funding_carry.py funding persistence + carry portfolio
  prereg.py        new / lock / verify / list pre-registrations
  run_shadow.py    live paper trading with guards (stale books, feed errors, margin warnings, prereg required)
  check_server.sh  read-only health check of the AWS box (needs .env.local)
research/          PREREG_TEMPLATE.md, prereg/ (locked docs), registry.jsonl (hash chain), research_log.md
deploy/            aws_launch.sh (one-time), finish_setup.sh, start_shadow.sh, systemd units, cron/sync scripts, IAM policy
tests/test_core.py fills, audit chain, engine, resume, carry rules, margin, entry prices
data/              (gitignored) candles, funding, recorded L2, shadow logs
```

## Known issues / open items
- None blocking. Server verified 2026-10-10 13:56 UTC; re-verify each session (HANDOFF.md §2). `scripts/tearsheet.py` (S1–S5 scorer) built 2026-10-10.
- Spot-as-perp-collateral / margin netting unverified (assumed *not* to count). Unit-wrapped asset risk unhedged.
- No scorer yet for S1–S5 (`scripts/tearsheet.py` to be written — HANDOFF P1).
- Websocket drops: on the dev Mac (VPN possible factor, unproven) and on the server (exchange 502 episode, routine 3 h 'Expired' rotations); mitigations in place and working (reconnect, 30 s stale-book guard, feed_error logging).
- SSH access depends on a one-address allow-list that the user's rotating VPN exit address breaks; stop-gap `scripts/allow_my_ip.sh`, durable fix = SSM Session Manager (HANDOFF §1).
- Python deps are unpinned (`requirements.txt`); consider pinning before long-term runs.
- AWS free-plan credit ($100, ~$20/mo at current size) ends ≈ April 2027 — download the S3 data before then.
