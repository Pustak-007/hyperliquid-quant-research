# PR-20261010-hip3-semis-pairs

- **Date:** 2026-10-10
- **Status:** DRAFT  (becomes LOCKED via `python scripts/prereg.py lock <this file>`; never edit after locking - write a new one)
- **Author:** Pustak, with Claude (all judgment calls below were delegated to and made by Claude; the author may supersede them before the first test is run)
- **Note on the name:** the file is called "semis-pairs" but the fixed pair set also includes COIN/CRCL.

## 1. Hypothesis and economic rationale
**Claim.** On Hyperliquid's HIP-3 `xyz` stock perps, the log price ratio of two closely related companies mean-reverts over hours to a day. When the ratio stretches (|z| >= 2 versus its own recent history), a dollar-neutral long/short pair earns, on average, more than the cost of trading it.

**Why it should hold.** Companies in one sector share most of their news and factor exposure (semis/memory: AMD, INTC, MU, SNDK; crypto-equities: COIN, CRCL). Short-lived divergences come from uneven order flow in thin perp books, not from changed fundamentals. Retail-heavy perp flow pushes one leg and market makers lean against it. The other side of the trade is the order-flow pusher, who pays a spread to get filled.

**Why it might not.** Our earlier crypto reversal signal was real but earned about 1-1.5 bps per unit of turnover against 2.5-6.5 bps of costs (E-03). This test asks whether a sector-pair spread, which removes most common-factor noise, has a larger edge per trade, and whether it survives a pessimistic HIP-3 fee assumption. Divergences can also be genuine news (earnings) and keep running; the stop rule handles that.

**What this is NOT.** It is not the "TradFi equities vs digital perp" strategy (that needs a brokerage leg and is out of scope). Both legs here are HIP-3 perps. It is not expected to make meaningful money at $500; it tests whether an edge exists and builds the track record.

## 2. Data and universe
- **Universe (fixed now, not searched):** three disjoint pairs, all `xyz:` perps: **MU/SNDK, AMD/INTC, COIN/CRCL**. They were picked from the highest weekday-return correlations (0.82, 0.71, 0.73) with no overlap; no other pairs are evaluated.
- **Prior-knowledge disclosure.** Before writing this, the author and Claude viewed (research_log.md E-07): liquidity, spreads and depth of the markets; funding level and dispersion; weekday vs weekend volatility; and the weekday hourly return correlation matrix since 2026-05-01. They did NOT look at spread z-scores, mean reversion, or any pair P&L. The pair choice therefore used correlation knowledge; **historical data cannot confirm this hypothesis**.
- **Development data:** `data/hip3/` hourly candles (close prices) and funding history, 2026-03-16 to 2026-10-10 (API cap of ~5000 bars), used for plumbing and for the one historical gate run in section 6.
- **Confirmatory data = forward only:** everything from the first `session_start` of a shadow run citing this id. Historical results are descriptive and can only veto deployment, never confirm.
- **Held-out:** none historically (all history is available and counts as the single gate run). The forward period is the held-out test.

## 3. Signal definition (no free parameters; decided now)
- Time grid: hourly UTC bars. Signals use only **weekday bars** (Mon 00:00 - Fri 21:00 UTC) because weekend perps trade with the underlying closed.
- For a pair (A, B): `s_t = ln(P_A,t) - ln(P_B,t)` using the hourly close (mid in the shadow run). The hedge ratio is fixed at 1 (equal dollar legs); it is not estimated.
- `z_t = (s_t - mean(s over the previous 120 weekday bars)) / std(s over the same window)`. The window excludes bar t.
- **Enter** when flat and `|z| >= 2`: if z > 2 short A / long B; if z < -2 long A / short B.
- **Exit** when `|z| <= 0.5`, or **stop** when `|z| >= 4`, or **time-stop** 24 hours after entry, or **flatten at Fri 21:00 UTC** (no weekend holding).
- No entries in the first 120 weekday bars after a gap or restart (window must be full).
- Decisions use bar-t information and are executed at the next evaluation tick (shadow: the live book at that tick; backtest: the next bar's open price).

## 4. Portfolio construction and execution
- Per pair: **$75 notional per leg** (gross $150), at most one open position per pair, three pairs maximum, so gross <= $450 on $500 virtual capital. Perp margin at no more than 2x (roughly $225 total). Idle capital counts as zero return in the primary metric.
- Both legs are sent in the same tick as taker orders (shadow engine walks the live book). No hedge rebalancing after entry.
- No other coins and no parameter search.
- Runs in shadow only (paper), as a separate strategy module and log; it does not touch the running carry service (see section 9).

## 5. Cost model (pessimistic)
- **Taker fee 9 bps per fill** (twice the base 4.5 bps, because the HIP-3 surcharge is unverified), plus **1.0 bp extra slippage** per fill on top of the book walk (shadow) or on top of the next-bar open (backtest). Actual hourly funding from exchange history is charged on both legs.
- Round trip (4 fills) = about 40 bps of one leg's notional, i.e. $0.30 per pair trade at $75.
- Sensitivity only (not for the decision): base 4.5 bps taker, and 1.5 bps maker.

## 6. Trial budget
**One configuration, one historical gate run.** The gate run (single pass over `data/hip3/`, with exactly the rules above) counts as 1 trial in research_log.md.
- **Deployment gate:** if the gate run's net P&L after the section-5 costs is **<= 0**, the idea is logged as failed and NOT deployed forward.
- If it is > 0, deploy the shadow run; the gate result is not evidence of an edge (see section 2).
Any change to thresholds (2, 0.5, 4, 120, 24 h, Friday 21:00), the pairs or the sizes requires a new pre-registration and counts as a new trial.

## 7. Evaluation and success criteria (decided before any forward data)
Forward shadow period of **at least 8 weeks** (gaps longer than 6 hours disclosed). On forward data only:
- **S1 (primary):** annualized net return on $500 (idle capital included) **>= 8%** after all costs.
- **S2:** maximum equity drawdown **<= 5% of capital**.
- **S3:** fees + slippage **<= 50% of gross trading P&L** (before costs).
- **S4:** at least **30 completed round trips** across the three pairs (otherwise the result is "inconclusive", not a pass), and a net-positive result in **each half** of the forward period.
- **S5 (low power by design):** 80% block-bootstrap interval (3-day blocks) of mean daily net return has a **lower bound > 0**.
All of S1-S4 must hold and S5 must not fail to graduate to a live test. A $50 live phase for >= 4 weeks would need its own acceptance rules, to be written into a new pre-registration after the shadow period.

## 8. Kill criteria (stop and log as failed)
- Gate run net P&L <= 0 (section 6).
- Forward: net return negative after 4 weeks with >= 15 round trips, or net annualized return < 2% after 8 weeks.
- Any single-day equity drawdown > 2% of capital.
- Costs exceed gross trading P&L over any 4-week window.
- Discovery that the real HIP-3 fee schedule or oracle behaviour makes the cost model optimistic (for example fees above 9 bps per fill).

## 9. Capacity and risks
- **Capacity:** books show $0.2-0.9M within 10 bps for liquid names; $75 legs are irrelevant to depth. Real capacity limit is edge size, not liquidity.
- **Oracle / market-hours risk:** stock perps follow an oracle tied to a closed market overnight and at holidays; US holidays are not handled specially (disclosed gap). Friday flatten avoids weekend gaps only.
- **Event risk:** earnings or news can make a spread trend rather than revert; the |z| >= 4 stop and 24 h time-stop bound this but gaps can exceed the stop.
- **Venue risk:** HIP-3 deployers can change parameters, fees or delist; `xyz` markets are third-party.
- **Model risk:** the shadow engine assumes taker fills against the displayed book at the tick (about 5.4 s feed resolution) and ignores queue and latency.
- **Implementation:** a new strategy file (not `statarb/strategies.py`) and a separate shadow log are required, so the running carry experiment is untouched. A shadow run counts only if its `session_start` cites this id.
- **Scale:** at $450 gross the best realistic outcome is a few dollars to tens of dollars per year; the value is the verified process.
