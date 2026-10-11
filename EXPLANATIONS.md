# EXPLANATIONS — the ideas, the terms, and why we did what we did

For the human owner and for any new Claude instance. Plain language first; precision where it matters.

## 1. The big picture
We are not trying to "beat the sharks". Firms like Jane Street win through speed, tiny costs and breadth. A small trader's
possible edges are **capacity-limited niches** (too small for big firms) and **structural premiums** (like funding). Just as
important: because it's easy to fool yourself in quant research, the project's real product is a **trustworthy process and
record**. A modest, honest, verified result is worth more (to employers/allocators) than a spectacular backtest.

## 2. Terms
- **Perpetual future (perp):** a futures contract with no expiry. To keep its price near spot, longs and shorts exchange a
  **funding payment** (hourly on Hyperliquid). When funding > 0, longs pay shorts.
- **Spot / perp hedge (cash-and-carry):** hold the asset (spot) and short the same quantity of the perp. Price moves cancel,
  you collect funding when it is positive. "Delta-neutral".
- **Statistical arbitrage (stat-arb):** trade many assets long/short so market moves cancel, betting that temporary relative
  mispricings revert. The statistics are about *which* mispricings tend to revert.
- **Factor / beta / residual:** most coins move with the market (BTC, "alt beta"). A *residual* is what's left after removing
  that common move. We trade the residual, not the market.
- **Order book (L2):** the list of buy offers (bids) and sell offers (asks) with sizes. **Mid** = average of best bid/ask.
  **Spread** = ask − bid. A market order "walks the book": big orders fill at worse prices (**slippage**).
- **bps (basis point):** 0.01%. 4.5 bps = 0.045%.
- **Taker / maker:** a taker order removes liquidity from the book (pays higher fee); a maker order rests in the book (lower fee,
  maybe a rebate, but may not fill).
- **Turnover:** how much you trade. Costs scale with turnover; edge per unit turnover must exceed cost per unit turnover.
- **IC (information coefficient) / rank IC:** correlation between a signal today and what happens next, using ranks so outliers
  don't dominate. 0.02 is tiny; 0.6 (funding persistence) is huge.
- **Sharpe ratio:** mean return ÷ volatility, annualised. Noisy with short samples (our null tests showed ±1.5 by luck alone).
- **Block bootstrap / circular-shift null:** significance tests that respect autocorrelation: resample in blocks, or slide the
  signal in time against returns to see what luck alone produces.
- **Bonferroni:** when you run N tests, require p < 0.05/N, because some will look good by chance.

## 3. Why the first strategy "didn't work" (and what that means)
- Hourly residual reversal was **statistically real but economically tiny**: ≈1–1.5 bps per unit of turnover. Our costs were
  2.5 bps (best case, maker) to 6.5 bps (taker). Same signal, lower costs (as big firms have) → profitable; at our costs → not.
- It is *not* proof that stat-arb can't work for us. We tested one signal family, 25 coins, 6 months, one regime.
- Z-score weights lost money because extreme movers (ZEC, PUMP) trend; rank weights fixed the sign but not the economics.

## 4. Why spot-perp carry, and why only "modest"
Funding is structural (leveraged longs pay a premium) and very persistent (IC≈0.6). Hedging away price risk leaves roughly
5–8%/yr on capital — about $25–40/yr on $500. It won't make anyone rich. We chose it because (a) it's testable now, (b) it's a
low-risk way to calibrate real execution (fees, fills, margin), and (c) it starts a clean track record. Risks: funding can go
negative in a bear market; Unit-wrapped BTC/ETH carry bridge risk; the perp short can be liquidated in a huge rally if margin
isn't managed; basis can widen in stress.

## 5. The research-discipline system (why it exists)
**Problem:** with enough tries anything looks good. ~70 variants were already tried exploratorily.
- **Pre-registration** (`scripts/prereg.py`): write hypothesis, rules, cost model, success and kill criteria *before* testing; `lock`
  hashes the file into `research/registry.jsonl`. Editing later is detectable. One idea = one locked document.
- **Forward period:** evidence must come from data that didn't exist when the rules were written. History we've already seen can't
  confirm a hypothesis chosen with that knowledge (the pre-registration says so explicitly).
- **Shadow trading** (`scripts/run_shadow.py`): runs the strategy against the *live* order book, simulates fills by walking the
  book with real fees, accrues real funding, and logs every decision. It cannot place real orders.
- **Audit log** (`statarb/audit.py`): each record contains the hash of the previous one; changing or deleting any line breaks the
  chain. It proves integrity, not the clock — push hashes somewhere external (git remote, email) to anchor timestamps.
- **Deviation log:** when we err (DEV-01) we write it down. A documented small deviation is more credible than a clean-looking lie.

## 6. How the live experiment works (so you can reason about its logs)
Every UTC day at 00:05 `SpotPerpCarry.refresh` fetches published hourly funding (up to 00:00), computes F14 (14-day mean APR) and
F3 (72 h mean). Enter if F14 ≥ 5% and F3 > 0; once held, exit if F14 < 2% or F3 < 0. `target_notional` emits targets only when a
change is needed (no rebalancing while held). The engine sizes orders by walking the book (flatten by quantity), charges perp 4.5
bps / spot 7 bps / +1 bp slippage, and logs `decision`, `fill`, `equity`, `margin` records. Safety: it never trades on a book older
than 30 s (`stale_books`), logs every feed drop (`feed_error`), and warns when a short is within 20% of liquidation
(`margin_warning`). If the service restarts it **resumes** from the log (positions, cash, fees, strategy state).

## 7. Decisions and why (so you don't relitigate them blindly)
| Decision | Why |
|---|---|
| Hourly bars, not 5-minute | ~200 days of history instead of ~17; mid-frequency signals don't need finer bars |
| Rank weights | Outlier-robust; matches what rank IC measures; z-weights were dominated by trending extremes |
| Taker-only shadow fills, +1 bp slippage | Conservative; queue position for maker fills can't be simulated honestly yet |
| One config, no parameter search for the carry | Zero extra trials; thresholds chosen from economics (5% ≈ above costs, 2% hysteresis) not tuned |
| 8-week forward minimum | Entry+exit costs ≈ 26 bps ≈ 12 days of funding; ~56 daily points for weak statistics |
| Equal *units* of spot and perp | Exact price neutrality; equal dollars would leave a small delta from the basis |
| Perp isolated-margin model at 2x | Simple, conservative liquidation monitor (+43–48% rally needed) |
| Pushing hashes/docs to GitHub (private repo) | An external timestamp strengthens the record (GitHub holds the commit time), though outsiders can only verify it if given access — but never push secrets or machine identifiers |
| Server: t3.small, one box for recorder + shadow | Cheap, covered by credits; revisit if memory is tight |

## 8. Things that are easy to get wrong
- Treating a p-value from the exploratory phase as evidence. It isn't (see variant count).
- Editing code during the forward period without disclosure.
- Assuming spot balances can collateralise the perp (unverified).
- Forgetting the instance's public IP changes on stop/start, and that the SSH allow-list is tied to the user's IP. **A VPN changes that IP**, so SSH silently fails while a VPN is on (this is exactly what happened on 2026-10-10).
- Reading the recorder's 5.4 s snapshot cadence as a bug (it's the exchange's public feed).

## 5. Why firms like Theo Quant can profit when our backtests did not (2026-10-11)
- Their public site (theoquant.ai) lists three market-neutral strategies: stat-arb, cross-exchange arbitrage, RWA perps (listed stocks at a broker vs
  equity-linked perps). It publishes no returns, fees, assets or signals; performance is only for verified qualified investors.
- Our four tested ideas (crypto reversal, crypto funding carry, HIP-3 pairs, HIP-3 funding differences) all died on cost or noise. The gap to a fund is mostly:
  fee tiers/rebates and maker execution, speed, breadth (hundreds of instruments), proprietary data, capital that makes a 1–2% edge worth running, and prime-broker routing.
  We can't copy those. That is not proof the ideas are dead for them; it is proof the naive retail version doesn't pay.
- Economics at our size: even 15%/yr on $500 is $75. Capital, not the model, is the ceiling. So the business route is the skill and verified record
  (freelance quant/data work, data products, tools), and only later (if ever) managing others' money, which needs licences, custodians, auditors.
- Venue is our choice (Hyperliquid), not theirs; they use ~19 centralized exchanges. Binance/Bybit block the user's VPN exit; OKX works.

## 6. Why a pre-registration is locked (explained to the user 2026-10-10)
If rules can be edited after seeing results, any pattern can be made to look good (fitting to noise). Locking (hash in registry.jsonl) forces judging a
strategy by rules fixed in advance. New idea = new pre-registration; mistakes = disclosed deviations (DEV-01), never silent edits.
