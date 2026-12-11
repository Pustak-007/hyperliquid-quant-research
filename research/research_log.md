# Research log

Rule: every idea we test gets an entry, including failures. The **variant count** is what lets anyone judge whether a
"significant" result is luck. Entries before 2026-10-10 are **exploratory and were not pre-registered**; treat their
p-values as hypothesis-generating only. From here on, new ideas get a locked pre-registration (research/prereg/) first.

Running variant count (distinct configs evaluated, all exploratory): **~70**  (24 + 24 + 4 + 9 + 9) + 1 pre-registered carry + 1 pre-registered HIP-3 pairs (failed gate) + 1 pre-registered HIP-3 funding-diff (failed gate)

## Data
Hyperliquid perps, 25 coins passing liquidity gates ($15M 24h vol, $3M OI), hourly bars 2026-04-12 -> 2026-10-09
(~6 months, one market regime), funding history over the same window. Order-book recorder running on AWS since 2026-10-10.

## E-01  BTC-beta pair daemon (user's original design)  -  REJECTED as designed
Code review only (no backtest). Issues: equal-notional legs despite betas 0.35-3.5 (not neutral), model frozen 84h vs
3-6h half-lives, time-stop shorter than half-life range, weak t-stat gate (-1.8) with ~100 candidates, KeyError after
universe rebuild strands open positions, fills at mid with no slippage.

## E-02  Hourly factor-residual reversal/momentum scan  -  NO EDGE
- 24 (h, f) tests, rank IC of past-h residual return vs next-f residual return, block-bootstrap CIs, Bonferroni.
- Result: only h=3,6 / f=6 significant, reversal, IC ~ -0.02, stable sign across thirds. All other cells null.
- Longer horizons flip sign across the sample (momentum early, reversal late) -> regime, not edge.

## E-03  Rank-weighted short-horizon reversal portfolio  -  KILLED BY COSTS
- 4 configs. z-weighted version lost money (extreme movers trend); rank weights gave +3% to +27% gross/yr but gross Sharpe
  not distinguishable from a circular-shift null (p 0.18-0.5).
- Costs at 2.3-9.6 turns/day were 21%-228% of equity/yr (taker) and 21%-88% (maker). Edge ~1-1.5 bps per unit turnover vs
  costs of 2.5-6.5 bps. Not tradeable at retail costs.

## E-04  Funding-rate persistence and cross-sectional carry  -  PERSISTENT BUT SMALL
- Persistence: trailing vs forward funding rank IC ~ +0.6 at every horizon (9 tests) - real.
- Neutral carry portfolio (9 configs): funding income only +5% to +7%/yr of gross; price P&L dominates (-13% to +23%),
  no config beats the null (p 0.08-0.70), results flip between halves. Not viable standalone.

## E-05  Spot-perp carry feasibility (descriptive, no trades)
- Median funding ~ +10% APR, positive 87% of hours (bullish sample). 9 perps appear to have an HL USDC spot market
  (name-matched, NOT verified; spot book depth unchecked): XPL, PUMP, ENA, HYPE, ETH, BTC (30d windows never negative),
  ZEC, SOL, WLD (negative windows 15-20%).
- Realistic return on capital ~5-8%/yr after tying up spot + margin => ~$25-40/yr on $500. A baseline, not alpha.

## E-06  Spot-perp carry (BTC, ETH, HYPE)  -  PRE-REGISTERED 2026-10-10, awaiting forward data
- Locked as PR-20261010-spot-perp-carry (one config, no search; sha256 in research/registry.jsonl).
- Feasibility checked first (descriptive only): spot pairs @142/@151/@107 verified, spreads 0.1-1.1 bps, depth $58k-$494k within 10 bps.
- Confirmatory evidence = forward shadow period only (>= 8 weeks), then $50 live (>= 4 weeks). Thresholds S1-S5 and kill rules are in the document.
- Implemented 2026-10-10 (strategy code hash is recorded in every session log): SpotPerpCarry, per-instrument fees (spot 7 bps, UNVERIFIED), resumable state, stale-book guard, feed-error logging; 23 unit tests; live exploratory runs entered all three hedged pairs with equal units (slippage ~1.1-1.2 bps per leg, fees 7/4.5 bps).
- Known issue: intermittent websocket drops observed on the dev Mac (connection closes ~1.6 s after subscribing, clears on its own); root cause undetermined, could not reproduce in isolation. Mitigations: reconnect loop, feed_error and stale_books records in the audit log, no trading on books older than 30 s. Gaps must be disclosed in the tearsheet.
- Verified 2026-10-10 from Hyperliquid docs: base-tier fees perp 4.5/1.5 bps (taker/maker), spot 7/4 bps - the pre-registered 7 bps spot taker assumption is correct. Fee tiers use 14d weighted volume (spot counts double); at this size we are tier 0.
- Margin: maintenance margin = 0.5 / maxLeverage of notional (BTC 40x -> 1.25%, ETH 25x -> 2%, HYPE 10x -> 5%; first tier, ample for this size); leverage is checked only at open. Built statarb/margin.py + runner logging: at the pre-registered 2x isolated model the shorts liquidate at roughly +48% (BTC), +47% (ETH), +43% (HYPE) from entry; a margin_warning is logged below 20% distance.
- STILL UNVERIFIED: whether spot UBTC/UETH/HYPE count as perp collateral or net against the short (docs do not say; we assume they do NOT, i.e. margin comes from USDC). Test with a tiny real position before scaling the live phase.
- Forward period not started (start with deploy/start_shadow.sh).
- Variant count unchanged by this entry except +1 pre-registered config.

## OPS-LOG  Forward-period operational record (append here; disclose gaps > 6 h per the pre-registration)
- 2026-10-10 00:05 UTC: first daily decision under the fixed code fired 1.8 s after 00:05; all three pairs held
  (F14 APR: BTC 8.7%, ETH 9.9%, HYPE 8.0%; F3 positive). Verified at 13:45 UTC: services active, chain intact (36,391 records), S3 backup fresh.
- 2026-10-10 ~08:17-08:19 UTC: exchange websocket gateway returned HTTP 502 for ~2 min (37 feed_error records); the stale-book guard
  paused all decisions (longest gap 78 s, 2 stale_books records), then the feed recovered. No trades were made on stale books.
- 2026-10-09 18:07 -> 2026-10-10 13:45: 5 routine "Expired" (code 1000) connection rotations by the exchange (~every 3 h) and 1 abrupt close;
  reconnects were immediate. No gap approaches the 6 h disclosure threshold.
- 2026-10-10 13:56 UTC (21:56 HKT) session-start check: services active, load 0, 572/1905 MB; chain intact (36,721 records, head 71442b3eabc9);
  feed_error 43, stale_books 2, no margin_warning; S3 shadow backup synced 13:00 UTC. Equity 499.59, fees 0.38. No gap; next decision 2026-10-11 00:05 UTC.
- Cost/capacity notes: the decision log grows ~33 MB/day (decisions every 2 s) -> ~1.9 GB over 8 weeks; fine for disk/S3, but resume
  re-verifies the whole chain (watch restart time). Changing logging cadence would be a code change that must be disclosed.

## E-07  HIP-3 / RWA perps feasibility survey (descriptive, read-only, no trades, 0 variants)  -  2026-10-10 (a Saturday, ~14:30 UTC)
- Script: scripts/hip3_survey.py (public info API only). 9 third-party perp DEXs listed by `perpDexs` (xyz, flx, vntl, hyna, km, abcd, cash, para, mkts, io);
  304 markets in total, 53 with >= $1M 24h volume, 18 with >= $15M (our crypto gate). Nearly all liquid ones are on `xyz`.
- Liquid markets: indices (SP500, XYZ100), commodities (GOLD, SILVER, BRENTOIL, CL), single stocks (NVDA, TSLA, AAPL, META, AMD, MU, SNDK, ...).
  Example NVDA: $45M vol, spread 0.4 bps, ~$0.4-0.7M depth within 10 bps; TSLA 1.3 bps; SP500 0.4 bps. Books are as good as our liquid crypto perps.
- Oracle/mark gap today: mostly within +-5 bps (a few up to ~10 bps on thin markets). Max leverage 10-50x.
- History: 1h candles available back >= 5,000 bars (~7 months, API cap), funding history exists (earliest points Nov 2025 / Mar 2026).
- FINDING 1: today most stock/commodity perps show funding at exactly ~5.5% APR (a fixed baseline), i.e. no dispersion to trade. Likely because the
  underlying markets are closed on Saturday (not verified). Historical samples show large swings (e.g. NVDA early sample sd ~70% APR), so funding
  does vary when markets are open. Must be checked on weekday data before any claim.
- FINDING 2: fees NOT verified. Docs: one fee tier across perps/HIP-3/spot; HIP-3 deployers can add a fee share of 0-300%; growth mode cuts protocol fees 90%.
  `xyz` markets show deployerFeeScale 1.0 and growthMode enabled; we need the real taker fee for xyz markets (check userFees / a tiny real trade) before costing anything.
- FINDING 3 (structural): the pitch "TradFi equities vs digital perps" needs a real-stock leg (brokerage, shorting, market hours) - outside our paper-only
  setup and a user decision. Without it only perp-vs-perp relative value (e.g. NVDA vs AMD, index vs constituents) is testable with our stack.
- Verdict: liquidity and history are NOT the blockers (better than expected). Open questions: true fees, weekday funding/oracle behaviour, overnight/weekend
  gaps and how the perp prices when its underlying is closed. Next: pull candles + funding for the ~20 liquid xyz markets and describe weekday vs weekend behaviour
  (still descriptive), then decide on ONE pre-registered hypothesis. No trials counted.

### E-07 addendum (2026-10-10 evening): descriptive pull of 29 liquid HIP-3 markets (scripts/hip3_pull.py, hip3_describe.py; data/hip3/, gitignored). 0 variants.
- History: 1h candles ~208 days (API cap) for most xyz markets (Mar 16 -> Oct 10); newer listings 50-160 days. Funding history covers the same span.
- Funding is NOT flat in general: per-coin funding sd is 13-220% APR (median ~35%), means mostly +5% to +13% APR (SP500 ~-1%, oil ~-20%, NATGAS/SKHX/SMSN +25-48%).
  Today's flat 5.5% was mostly a weekend effect: last-30d mean funding APR is ~7.4% on weekdays vs ~2.3% on weekends; only 0-11% of hours sit at the baseline.
- Weekend hourly volatility is only ~0.25-0.7x weekday volatility (median ~0.34x): the perps go quiet while the underlying is closed (they still trade 24/7). Weekday vol of single stocks is 35-150 bps/h.
- Base fee schedule from `userFees` (public, zero address): perp taker 4.5 bps / maker 1.5, spot 7/4 (same as crypto). The HIP-3 surcharge is STILL UNVERIFIED
  (docs: deployer fee share 0-300%, growth mode -90% protocol fee; xyz shows deployerFeeScale 1.0 and growth mode on). Treat taker cost as 4.5-9 bps/leg until checked.
- Read: the universe is deep, has ~7 months of history, and funding is a lively, high-variance series (unlike BTC/ETH carry), so a funding-dispersion or perp-vs-perp relative-value hypothesis is testable.
  Risks: high funding variance means high carry risk; stock perps have gap/oracle risk around opens; fees might double our costs.
- Next (autonomous): pre-register ONE narrow hypothesis. Leading candidate: hedged funding carry across the liquid xyz perps (long/short pairs inside sector to cancel beta), or sector-pair relative value; decide after a fees check and a quick look at sector correlation. Not yet locked.

- Sector structure check (weekday hourly log returns since 2026-05-01, descriptive): there is real clustering - semis/memory AMD-MU-INTC-SNDK 0.62-0.82 (MU-SNDK 0.82), COIN-CRCL 0.73, GOOGL-AMZN 0.47;
  AAPL is nearly uncorrelated with everything (0.0-0.14). Single stocks correlate 0.3-0.6 with SP500. So sector-pair / basket relative value is a coherent design on this universe
  (crypto had one dominant BTC factor; this has several). Candidate pairs/baskets to pre-register: semis {AMD, MU, INTC, SNDK}, {COIN, CRCL}. Still 0 variants run.

## E-08  HIP-3 sector-pair mean reversion (MU/SNDK, AMD/INTC, COIN/CRCL)  -  PRE-REGISTERED 2026-10-10, gate run pending
- Locked as PR-20261010-hip3-semis-pairs (sha256 in research/registry.jsonl). One configuration; z-score of ln(A/B) vs 120 weekday bars, enter |z|>=2, exit 0.5, stop 4, 24 h time-stop, flat Fri 21:00 UTC; $75/leg; cost 9 bps/fill + 1 bp slippage (pessimistic HIP-3 fee guess).
- Plan: (1) one historical gate run on data/hip3 (counts as 1 trial; net <= 0 -> logged as failed, no deployment); (2) if > 0, build a separate strategy module + shadow log and run >= 8 weeks forward (confirmatory).
- Variant count: +1 pre-registered config (the gate run is the only evaluation planned).
- **GATE RUN RESULT (2026-10-10, scripts/hip3_pairs_gate.py, single run, exactly the locked rules): FAILED -> idea logged as failed, NOT deployed.**
  Net P&L -$56.59 over 199 days (-20.7% annualized on $500), max drawdown 11.5%, 206 round trips (MU/SNDK 70 trades -$18.19, AMD/INTC 63 -$18.97, COIN/CRCL 73 -$19.44; negative in both halves: -$35.33 / -$21.27).
  Where the money went: gross P&L before any cost is only +$5.22 (+1.9% APR) - the signal has essentially no edge. 206 round trips x ~$0.30 cost = ~$62 of fees/slippage swamps it.
  Descriptive sensitivity (not for decision, allowed by section 5): at 5.5 bps/fill net -$28.78, at 2.5 bps -$10.24, at zero cost +$5.22. Even free trading would not clear the 8% hurdle.
  Same story as E-03: statistically plausible reversion, economically below the cost of crossing the spread at this turnover. Cost realism (9 bps/fill) is a guess; but the zero-cost result shows fees are not the root problem.
- Lessons: sector-pair reversion on hourly bars with taker execution is dead at our cost level; a maker-only version would be a NEW pre-registration (and the recorder's 5.4 s book resolution makes realistic maker simulation hard).
- Trials: the gate run is the 1 counted trial for this hypothesis (variant count above already includes it).

## E-09  HIP-3 funding-differential carry (MU/SNDK, AMD/INTC, COIN/CRCL)  -  PRE-REGISTERED then GATE FAILED 2026-10-10
- Locked as PR-20261010-hip3-funding-diff-carry (sha256 in registry). Short the higher-trailing-14d-funding leg / long the lower within each pair when |D| >= 15% APR, exit |D| < 5%; $75/leg; 9 bps + 1 bp per fill.
- Plumbing fix before any result was seen: the first gate script run produced zero entries because exchange funding timestamps carry ms jitter (e.g. 17:00:00.109) and did not align with candle timestamps; fixed by flooring to the hour. No rule changed.
- **GATE RESULT (single run): FAILED -> logged as failed, not deployed.** Net P&L -$26.51 over 51 days (-38% annualized), max drawdown 10.8%; only **2 holdings** triggered in the whole history (MU/SNDK -$18.84, AMD/INTC -$7.67, COIN/CRCL none). Zero-cost sensitivity: -$25.68, so the loss is price noise on the unhedged residual, not fees - exactly the E-04 pattern (funding income small vs price P&L).
- Interpretation: the pre-committed gate says stop. Honest caveat: with 2 holdings the result is nearly uninformative about whether a funding-difference edge exists in general; it does say that this specific rule rarely fires and that sector-pair residual price risk (10% drawdown on $500) is much larger than the funding collected. Not worth a forward run.
- Trials: +1 pre-registered config (gate run).

## E-10  Reference: what Theo Quant's own site says (read 2026-10-10, theoquant.ai; descriptive, no trials)
- Hong Kong quant fund team, founded 2022; vehicles: Capital Sharpe Fund SPC (Cayman, CIMA-regulated) managed by Capital Sharpe Investment (BVI FSC). Open only to qualified/professional investors. Service providers named: custodians Cactus Custody and Copper, administrator The Ascent Group, prime brokers BIT and LTP, auditor BDO.
- Claims: ~19 centralised exchanges (CEX), 40+ counterparties, ~$40M average daily volume, market-neutral strategies: stat-arb (cross-sectional relative value), cross-exchange arbitrage (USDT-denominated, HFT, low latency), RWA perpetuals (listed equities at traditional BROKERS vs equity-linked perps on crypto venues).
- NOT stated anywhere we could read: returns, AUM, fees, risk limits, leverage, signals, cost assumptions (performance only on request to verified investors). Their process article says: hypothesis -> statistical confirmation -> isolate/capture -> execution model must be profitable after all costs; same logic as our pre-registration.
- Takeaways for us: (1) venues are mostly CEX with prime-broker routing, i.e. institutional fee tiers we cannot get; (2) the RWA leg is a broker-vs-perp trade (needs brokerage; we can't do it paper-only); (3) ~$40M/day volume implies costs and capacity are their world, not ours; (4) their strategies are venue-agnostic; Hyperliquid is only our choice.

## OPS-LOG addendum 2026-12-11
- AWS account closed 2026-12-10 (free-plan credits used up); upgraded to paid by the owner, $5 budget alert set, data recovered without booting the old
  instance (its disk was mounted read-only on a temporary instance whose start-up script uploaded the files through a short-lived link; SSH from the
  owner's network was being reset). Recorder instance, disk and temporary instance deleted. Remaining: the owner's older `stat-arb-bot` instance (stopped) and the
  S3 bucket (~3.4 GB of L2 data); owner to decide.
- Later 2026-12-11: all S3 data downloaded to the Mac and verified (26,902 files, byte-identical); then every AWS resource deleted (account at $0/month,
  budget alert kept). L2 data 2026-10-10 to 2026-11-26 is preserved locally for the parked maker-execution idea.

## DEV-02  Protocol deviation: the forward run stopped after 11.5 days and was never restarted  (found 2026-12-11)
- What happened: `hl-shadow` crashed at about 2026-10-21 06:57 UTC (last record seq 513252, head 8407de1b1425). Every systemd restart then failed at start-up
  with `NameResolutionError` for api.hyperliquid.xyz (the exchange-metadata call in the start-up path has no retry), so the service crash-looped
  (~112,000 restarts) until AWS stopped the instance on 2026-12-09, when the account closed because the free-plan credits ran out. The L2 recorder kept
  running until 2026-11-26. Root cause of the persistent DNS failure: not determined (the earlier journal was not examined).
- Why it went unnoticed: no automated health check or alert existed, and no manual check was done between 2026-10-11 and 2026-12-11. HANDOFF had
  marked monitoring as the P0 priority; it was not built. That is the real failure.
- Evidence state: the disk copy and the S3 copy are identical (same head hash); the chain verifies; the crash loop wrote no records. Copy kept at
  data/recovery/disk_shadow.tgz (gitignored). The AWS resources were deleted after recovery.
- Consequence under the pre-registration: the minimum forward period (8 continuous weeks) was NOT met, so **PR-20261010-spot-perp-carry is
  INCOMPLETE: it neither passes nor fails.** It cannot graduate to live trading. A new run would need a new pre-registration (or an explicit restart
  rule), plus monitoring and start-up retries.
- Descriptive tearsheet of the 11.5 days (not a valid evaluation): equity $500.21 (+0.04%, +1.3% annualized on $500); gross funding $0.74;
  fees $0.38 + slippage $0.08 = 62% of funding (entry costs still being amortized); max drawdown 0.14%; median slippage 1.13 bps/leg;
  bootstrap 80% interval [0.03, 1.52] bps/day; 141 feed_error and 3 stale_books records; no gaps > 6 h inside the 11.5 days.
  Read: funding accrued at roughly 4.7%/yr on $500 gross before costs, in line with the pre-registered expectation, but the sample is far too short to conclude anything.
- Lessons: (1) a forward test without automated monitoring is not a forward test; (2) start-up paths need retries for network calls (DEV-01 was also a start-up bug);
  (3) cloud credits need a billing alert and a burn-rate estimate.

## DEV-01  Protocol deviation: first entry occurred at session start, not at a 00:05 UTC  (2026-10-09 ~18:08 UTC)
- What happened: the forward session started 2026-10-09 18:07:53 UTC (data/shadow/20261009-180753-spot_perp_carry.jsonl) and
  entered all three hedged pairs immediately. PR-20261010-spot-perp-carry specifies decisions at 00:05 UTC.
- Cause: implementation bug. The daily gate was "after 00:05 UTC and not yet evaluated today", so a mid-day start evaluated at once.
  No unit test covered a mid-day start. The user was told (incorrectly) that the first trades would happen at the next 00:05 UTC.
- Impact: the signal used was the correct one (funding published before 00:00 UTC of that day, F14/F3 rules unchanged; no look-ahead);
  it was simply executed ~18 h after 00:05 UTC of that day. Entry prices therefore differ from what a strict 00:05 schedule would
  have produced. By the pre-registration's definition the forward period starts at the first session_start record
  (2026-10-09 18:07:53 UTC); nothing is deleted or restarted to hide this.
- Fix: the first decision of a session now waits for the first 00:05 UTC after it started; resumed sessions keep their daily cadence;
  each evaluation records `delay_after_0005_s`. Regression tests added (29 tests). Deployed via a `session_resume` record whose
  code_sha256 differs from the original session_start (visible in the log).
- Lesson: test the start-up path, not only the steady-state path.

## Next candidates (to be pre-registered before any test)
1. Spot-perp carry as a live execution-calibration sleeve (BTC/ETH/HYPE).
2. Cross-venue funding/price gaps.
3. RWA / equity-style perps (HIP-3). Source: a screenshot of Theo Quant's (Hong Kong algo trading / market-making firm; venue unknown, strategies are venue-agnostic - Hyperliquid is only our venue) "Strategies" page the user saved (local copy: data/refs/strategies_screenshot.webp, gitignored). It lists three strategies: (1) Statistical Arbitrage - cross-sectional relative value, delta/dollar-neutral (= what we tested, E-02/E-03); (2) Cross-Exchange Arbitrage - low-latency multi-venue HFT (not feasible for us); (3) RWA Perpetuals - "TradFi equities vs digital perpetuals", zero equity beta, dual-leg settlement, alpha from pricing and funding-rate dislocations. Idea: perp on a tokenized stock vs the real stock (or vs another venue). Obstacles to check first: needs a brokerage leg (shorting, market hours) outside the paper-only setup; HIP-3 fees/liquidity/history unverified. Next step: read-only feasibility check, no trades, then pre-register. Not examined yet.
4. L2 microstructure (book imbalance, maker-only) once the recorder has several weeks of data.
5. Less-liquid tokens below the current $15M gate.
