"""Does the short-horizon residual reversal found by signal_scan survive in a tradeable portfolio?
Rank-weighted (matches what rank IC measures), taker vs maker costs, circular-shift null."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from statarb.backtest import backtest, stats  # noqa: E402
from statarb.data import load_panel  # noqa: E402
from statarb.inference import circular_shift_null  # noqa: E402
from statarb.signals import target_weights  # noqa: E402

COSTS = {"taker (4.5+2bps)": (4.5, 2.0), "maker (1.5+1bps)": (1.5, 1.0)}

close, funding = load_panel("1h")
ret = close.pct_change()
print(f"panel: {close.shape[1]} coins, {len(close)} bars\n")
for h, rebal in [(3, 3), (3, 6), (6, 6), (6, 12)]:
    W = target_weights(ret, k=3, h=h, rebal=rebal, weighting="rank")
    obs, null, p = circular_shift_null(W.values, ret.values, lag=1, n=300)
    print(f"h={h} rebal={rebal}: gross SR {obs:+.2f}  null mean {null.mean():+.2f} sd {null.std():.2f}  p(one-sided)={p:.3f}")
    for name, (fee, slip) in COSTS.items():
        res = backtest(close, funding, W, lag=1, fee_bps=fee, slip_bps=slip)
        s = stats(res)
        h1, h2 = stats(res.iloc[: len(res) // 2]), stats(res.iloc[len(res) // 2:])
        print(f"   {name}: net SR {s['sharpe']:+.2f} (halves {h1['sharpe']:+.2f}/{h2['sharpe']:+.2f})  "
              f"ann gross {res['gross'].mean()*8760:+.1%}  cost {s['cost_ann']:.1%}  turnover/day {s['turnover_per_day']:.1f}")
