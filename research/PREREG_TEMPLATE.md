# {{ID}}

- **Date:** {{DATE}}
- **Status:** DRAFT  (becomes LOCKED via `python scripts/prereg.py lock <this file>`; never edit after locking - write a new one)
- **Author:** TODO

## 1. Hypothesis and economic rationale
What do you believe, and WHY should it be true? Who is on the other side of the trade and why do they lose?
(A pattern with no story for why it persists is usually noise.)

TODO

## 2. Data and universe
- Instruments / universe rule: TODO
- Data source and period used for development: TODO
- **Held-out data that will NOT be touched until the final test:** TODO  (e.g. last 6 weeks; or all recorder data after <date>)

## 3. Signal definition
Exact formula, lookback(s), normalization. Anyone should be able to re-implement it from this paragraph.

TODO

## 4. Portfolio construction and execution
Position sizing, neutrality constraints, rebalance schedule, order type (taker / maker), max leverage.

TODO

## 5. Cost model (be pessimistic)
Fees (bps, taker/maker), slippage assumption or book-walk, funding, borrow. Costs used in evaluation:

TODO

## 6. Trial budget
Maximum number of parameter variants / configs you will evaluate for this hypothesis: TODO
(Every extra variant raises the odds of a lucky winner. Count them in research/research_log.md.)

## 7. Evaluation and success criteria  (decided BEFORE looking at results)
- Primary metric and threshold (net of costs, on out-of-sample data): TODO
- Significance test used (e.g. block bootstrap / circular-shift null, p < ?): TODO
- Must hold in both halves of the sample / across regimes? TODO
- Minimum number of trades / independent bets: TODO

## 8. Kill criteria
Results that mean we STOP this idea (and log it as failed), e.g. net Sharpe < X, p > Y, fails in either half:

TODO

## 9. Capacity and risks
Rough capacity ($), main failure modes (crowding, regime change, venue risk, data issues):

TODO
