# PR-20261010-spot-perp-carry

- **Date:** 2026-10-10
- **Status:** LOCKED at registration (timestamp and SHA-256 are in research/registry.jsonl; never edit after locking - supersede with a new pre-registration)
- **Author:** Pustak, with Claude (all judgment calls below were delegated to and made by Claude; the author may supersede them before the forward period starts)

## 1. Hypothesis and economic rationale
**Claim.** On Hyperliquid, the perpetual funding rate for BTC, ETH and HYPE is persistently positive (longs pay shorts). Holding equal units long spot and short perp is price-neutral, so it collects funding. After realistic fees, slippage and basis moves, the net return on capital over a forward period is positive and exceeds a cash-like hurdle.

**Why it should persist.** Leveraged speculators who want long exposure pay a premium to hold it; the arbitrageurs who take the other side are limited by capital and the cost of tying it up. HL also builds a baseline interest component into funding (about 10.9% APR when premium is zero).

**What this is NOT.** It is not a claim of alpha or a market-beating strategy. It is a modest structural yield and, equally important, a low-risk vehicle to calibrate execution (live vs shadow fills, fees, margin handling) and to start a verifiable track record. Expected size: roughly 4-8% per year on capital, i.e. about $20-40/yr on $500.

**Known weakness.** The funding history seen so far is from a mostly bullish regime; funding can go negative for long stretches in a bear market. The rules below flatten the position when that happens, but a regime change would reduce or eliminate returns.

## 2. Data and universe
- Instruments: perps BTC, ETH, HYPE with spot pairs @142 (UBTC, Unit Bitcoin), @151 (UETH, Unit Ethereum), @107 (HYPE). Mapping verified 2026-10-10. SOL (@156/USOL) is excluded (negative 30-day funding windows in 15% of the sample).
- **Prior knowledge disclosure.** Before writing this document the author and Claude had already viewed descriptive funding statistics for these coins (research_log.md E-04/E-05: mean APR and share of negative 30-day windows over 2026-04 to 2026-10) and spot book depth/basis snapshots on 2026-10-10. The universe and the idea were chosen with that knowledge. **Historical data therefore cannot confirm this hypothesis.**
- **Confirmatory data = forward only:** everything from the first `session_start` record of a shadow run that cites this pre-registration's id (hash-chained in data/shadow/). Historical data may be used only for descriptive sanity checks and for implementing the simulator.
- Development data: HL funding history and spot/perp candles up to the lock date (used for plumbing and sanity, never for tuning).

## 3. Signal definition (no free parameters; decided now)
- Each UTC day at 00:00, for each coin compute `F14` = mean hourly funding rate over the trailing 14 days, annualized (x 8760), from the published hourly funding history, and `F3` = same over the trailing 72 hours.
- **Enter** a coin if flat and `F14 >= 5%` APR and `F3 > 0`.
- **Exit** a held coin if `F14 < 2%` APR, or `F3 < 0` (fast guard).
- Decisions use only data published before 00:00; orders are sent at 00:05 UTC.

## 4. Portfolio construction and execution
- Position per active coin: buy spot and sell perp in **equal units**, target notional $110 per coin (maximum $330 across three coins), for $500 virtual capital. Capital used = spot notional + perp margin at no more than 2x leverage (perp margin = 50% of notional), i.e. 1.5x notional.
- Idle capital (coins not active) stays idle and counts as zero return in the primary metric.
- Both legs are sent within the same evaluation tick as taker orders (each side walks the live book in the shadow simulator).
- No rebalancing of the hedge after entry (equal units stay neutral); the perp margin ratio is monitored and, in the simulator, flagged if it would breach a 2x leverage cap (price rally > 50% on the short leg).
- No leverage on the spot leg. No other coins. No parameter search.

## 5. Cost model (pessimistic)
- Perp taker fee 4.5 bps; **spot taker fee 7 bps (verify against the account's actual fee schedule before going live)**; +1.0 bp extra slippage per fill on top of the book walk; actual hourly funding from the exchange history (no estimates).
- Entry + exit round trip is about 26 bps of notional, so the break-even holding time at 8% APR is roughly 12 days. Marks use mid-price of both legs, so basis moves appear in P&L.
- Sensitivity only (not used for the decision): maker fees (perp 1.5 bps, spot 4 bps).

## 6. Trial budget
**One configuration.** No variants will be evaluated for decision purposes. Any change to thresholds (5%, 2%, 14d, 72h) requires a new pre-registration and counts as a new trial.

## 7. Evaluation and success criteria (decided before any forward data)
The forward shadow period must run **at least 8 weeks** continuously on AWS (gaps longer than 6 hours must be disclosed in the tearsheet). Then, on forward data only:
- **S1 (primary):** annualized net return on total virtual capital ($500, idle capital included) **>= 4%** after all modeled costs and mark-to-market basis.
- **S2:** maximum equity drawdown (including basis) **<= 2% of capital**.
- **S3:** total fees + slippage **<= 30% of gross funding collected**.
- **S4:** median simulated fill slippage **<= 3 bps** per leg versus mid.
- **S5 (significance, low power by design):** 80% block-bootstrap interval (block = 3 days) for mean daily net return has a **lower bound > 0**. With roughly 56 days of data this is weak evidence only; the tearsheet must say so.
All criteria S1-S4 must hold and S5 must not fail for the idea to graduate to live trading.

**Graduation to live:** only after the shadow period passes, run **$50 live** for at least 4 weeks (about $20-$25 per leg after fees). Live passes if median realized slippage is within 2 bps of the shadow's, there are no unreconciled positions or margin events, and live net return is not worse than shadow by more than 1% annualized on capital (excluding the fixed cost of fee tiers).

## 8. Kill criteria (stop and log as failed)
Any of the following during the forward period:
- Net annualized return on capital < 2% after 8 weeks, or negative after 12 weeks.
- Aggregate funding on held coins negative for 3 consecutive weeks.
- Any single-day equity drawdown > 1.5% of capital.
- Median simulated slippage > 6 bps per leg.
- Discovery that spot assets cannot be used as intended (e.g. spot/perp balances cannot be margined or transferred as assumed, or Unit-wrapped assets carry a bridge or redemption problem).

## 9. Capacity and risks
- **Capacity:** spot ask depth within 10 bps of mid on 2026-10-10: HYPE $58k, ETH $333k, BTC $494k; spreads 0.1-1.1 bps. Roughly $50-100k before slippage matters on HYPE; irrelevant at $500.
- **Funding regime:** negative funding in a bear market; handled by exit rules but returns may vanish.
- **Venue and wrapper risk (largest):** BTC and ETH spot are Unit-wrapped assets (UBTC, UETH); bridge, custody or depeg risk is not hedged. HL smart-contract / L1 / ADL risk.
- **Margin and liquidation:** the perp short can be liquidated in a violent rally if margin is not topped up; keep leverage <= 2x and verify how spot holdings interact with perp margin (assumed NOT to count as collateral).
- **Basis risk:** spot and perp can diverge during stress, producing mark-to-market losses even if funding is positive.
- **Model risk:** taker-only shadow fills ignore queue position and market-moving latency; fee assumptions need checking against the real fee schedule.
- **Scale:** returns of about $20-40 per year on $500 make this a process and execution exercise, not income.
