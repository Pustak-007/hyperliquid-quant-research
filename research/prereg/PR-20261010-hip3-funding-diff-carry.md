# PR-20261010-hip3-funding-diff-carry

- **Date:** 2026-10-10
- **Status:** DRAFT  (becomes LOCKED via `python scripts/prereg.py lock <this file>`; never edit after locking - write a new one)
- **Author:** Pustak, with Claude (all judgment calls below were delegated to and made by Claude)

## 1. Hypothesis and economic rationale
**Claim.** Funding rates on HIP-3 `xyz` stock perps differ persistently between two closely related companies. Holding a dollar-neutral pair (short the perp with the higher trailing funding, long the one with the lower) collects the funding difference while the price legs largely cancel. After costs, the net return on capital is positive.

**Why it should persist.** Funding is set by perp-vs-oracle premium, which reflects one-sided speculative demand. Demand for a name (e.g. hype on one chip stock) is idiosyncratic and slow-moving; the 14-day trailing funding difference was persistent in crypto (rank IC about +0.6, E-04). The payer is the over-crowded long side.

**Why it might not.** E-04 found price noise swamping funding income in a market-neutral crypto carry portfolio, and E-08 found pair spreads have ~zero gross edge but real hourly noise (sector-pair residual volatility of tens of percent a year). A funding difference of ~10-20% APR may be smaller than that noise over 8 weeks, so the test can easily be inconclusive. The pre-registered gate and low turnover are meant to make that cheap to learn.

**What this is NOT.** Not alpha at scale; a test of whether HIP-3 funding differences can be harvested net of costs. No brokerage leg; both legs are HIP-3 perps.

## 2. Data and universe
- **Universe (fixed, same pairs as PR-20261010-hip3-semis-pairs):** MU/SNDK, AMD/INTC, COIN/CRCL (`xyz:` perps).
- **Prior-knowledge disclosure.** Viewed before writing: liquidity/depth, per-coin funding mean and standard deviation over ~208 days, weekday/weekend funding and volatility, weekday return correlations (E-07); and the failed gate result of the sibling pairs-reversion idea (E-08), whose gross P&L was ~zero. Per-pair funding DIFFERENCES and the carry P&L were NOT examined. **Historical data cannot confirm this hypothesis.**
- **Development data:** `data/hip3/` 1h candles + funding, 2026-03-16 to 2026-10-10; used for one historical gate run (section 6).
- **Confirmatory data = forward only** (first `session_start` citing this id). No historical held-out set.

## 3. Signal definition (no free parameters; decided now)
- Each UTC day at 00:00, for each pair (A, B) compute `D = F14(A) - F14(B)` where `F14` = mean hourly funding rate over the trailing 14 days, annualized (x 8760), from the published hourly funding history.
- **Enter** when flat and `|D| >= 15%` APR: if D > 0, short A / long B (the short leg collects the higher funding); if D < 0, long A / short B.
- **Exit** when `|D| < 5%` APR or its sign flips, evaluated daily. No stop-loss and no time-stop (carry). Positions are held through weekends.
- Decisions use data published before 00:00; orders at 00:05 UTC.

## 4. Portfolio construction and execution
- **$75 notional per leg** (equal dollars, hedge ratio 1, not estimated), at most one position per pair, gross <= $450 on $500 virtual capital, perp margin <= 2x leverage.
- Taker orders on both legs in the same tick; no re-hedging after entry; idle capital counts as zero return.
- Shadow only (paper) in a separate strategy module and log.

## 5. Cost model (pessimistic)
- Taker fee **9 bps per fill** (twice the base 4.5; the HIP-3 surcharge is unverified: docs only say deployers may add a 0-300% fee share), **+1 bp slippage** per fill, actual hourly funding both legs. Round trip = 4 fills, about $0.30 at $75/leg. Sensitivity only: 4.5 bps and 2.5 bps.
- Historical gate uses next-bar open as the fill price.

## 6. Trial budget
**One configuration, one historical gate run** (counts as 1 trial). **Gate:** net P&L after section-5 costs <= 0 -> logged as failed, not deployed. If > 0, deploy forward shadow; the gate result is not evidence of an edge. Any change to 15%, 5%, 14 days, pairs or sizes needs a new pre-registration.

## 7. Evaluation and success criteria (forward data only)
Forward shadow >= 8 weeks (gaps > 6 h disclosed).
- **S1:** annualized net return on $500 (idle included) **>= 6%**.
- **S2:** max drawdown **<= 4% of capital**.
- **S3:** fees + slippage **<= 30% of gross funding collected**.
- **S4:** at least **6 completed pair holdings** (otherwise "inconclusive", not a pass); net-positive in each half.
- **S5 (low power):** 80% block-bootstrap interval (3-day blocks) of mean daily net return has lower bound > 0.
All of S1-S4 must hold and S5 must not fail to graduate to a live test (which needs its own pre-registration).

## 8. Kill criteria
- Gate run net P&L <= 0.
- Forward: net return negative after 6 weeks, or net annualized < 2% after 8 weeks.
- Any single-day equity drawdown > 1.5% of capital.
- Funding difference collected is negative over any 3 consecutive weeks for the held pairs.
- Real HIP-3 fees found above 9 bps per fill.

## 9. Capacity and risks
- **Capacity:** liquidity is not a limit at $75 legs; edge size is.
- **Price risk:** the hedge is a sector correlation (0.6-0.8), not an identity; idiosyncratic moves (earnings) dominate funding income over short windows.
- **Oracle / market-hours risk:** weekend and holiday oracle behaviour, deployer parameter changes, delistings.
- **Funding regime:** funding differences can flip; the exit rule responds with a 14-day lag.
- **Implementation:** needs a new strategy module and separate shadow log (not `statarb/strategies.py`).
- **Scale:** at this size dollars are tiny; value is process and the record.
