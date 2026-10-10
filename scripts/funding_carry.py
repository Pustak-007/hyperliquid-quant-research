"""Funding-rate analysis: (1) level/persistence, (2) does trailing funding predict forward funding,
(3) a dollar+factor-neutral cross-sectional carry portfolio (short high funding, long low funding),
with price P&L and funding P&L reported separately, costs, and a circular-shift null."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from statarb.backtest import backtest, stats  # noqa: E402
from statarb.data import load_panel  # noqa: E402
from statarb.inference import block_bootstrap_mean, circular_shift_null  # noqa: E402
from statarb.signals import residual_returns, weights_from_signal  # noqa: E402

APR = 24 * 365
close, funding = load_panel("1h")
ret = close.pct_change()
print(f"panel: {close.shape[1]} coins, {len(close)} bars, {close.index[0]:%Y-%m-%d} -> {close.index[-1]:%Y-%m-%d}\n")

# 1) levels -------------------------------------------------------------------------------------
apr = funding.mean() * APR
print("annualized mean funding (positive = longs pay shorts):")
print(f"  cross-section: median {apr.median():+.1%}, min {apr.min():+.1%} ({apr.idxmin()}), max {apr.max():+.1%} ({apr.idxmax()})")
print(f"  share of hours with positive funding: {(funding > 0).values.mean():.0%}   (HL baseline interest is +10.9% APR)")
print("  top 5 / bottom 5:", ", ".join(f"{c} {v:+.0%}" for c, v in apr.sort_values().tail(5)[::-1].items()), "|",
      ", ".join(f"{c} {v:+.0%}" for c, v in apr.sort_values().head(5).items()), "\n")

# 2) persistence: rank IC of trailing mean funding vs forward mean funding --------------------------
def ic_series(a, b):
    out = np.full(len(a), np.nan)
    for t in range(len(a)):
        ok = ~np.isnan(a[t]) & ~np.isnan(b[t])
        if ok.sum() >= 8:
            out[t] = np.corrcoef(rankdata(a[t][ok]), rankdata(b[t][ok]))[0, 1]
    return out

print("persistence: rank IC(trailing mean funding over L, forward mean funding over next F)")
for L in (24, 72, 168):
    for F in (24, 72, 168):
        tr = funding.rolling(L).mean().values
        fw = funding.rolling(F).mean().shift(-(1 + F) + 1).values  # bars t+1+1 .. t+1+F (lag 1)
        fw = funding.rolling(F).mean().shift(-(F + 1)).values
        ic = ic_series(tr, fw)
        m, lo, hi, p = block_bootstrap_mean(ic, block=max(L, F))
        print(f"  L={L:>3} F={F:>3}: IC {m:+.3f}  [{lo:+.3f}, {hi:+.3f}]  p={p:.3f}")

# 3) cross-sectional carry portfolio ---------------------------------------------------------------
_, Bs = residual_returns(ret, k=3)
print("\nneutral carry portfolio (short high trailing funding, long low), gross=1:")
print(f"{'L':>4} {'rebal':>5} | {'price pnl/yr':>12} {'funding/yr':>10} | {'net SR taker':>12} {'net SR maker':>12} | {'ret/yr taker':>12} {'turn/day':>8} {'null p':>7} | halves(taker)")
for L in (24, 72, 168):
    sig = -funding.rolling(L).mean()
    for rebal in (24, 72, 168):
        W = weights_from_signal(sig, Bs, rebal=rebal, weighting="rank")
        res_t = backtest(close, funding, W, lag=1, fee_bps=4.5, slip_bps=2.0)
        res_m = backtest(close, funding, W, lag=1, fee_bps=1.5, slip_bps=1.0)
        st, sm = stats(res_t), stats(res_m)
        # null: weights shifted in time against (price - funding) per-asset pnl
        _, _, p = circular_shift_null(W.values, (ret - funding).values, lag=1, n=300)
        h1, h2 = stats(res_t.iloc[: len(res_t) // 2])["sharpe"], stats(res_t.iloc[len(res_t) // 2:])["sharpe"]
        price = res_t["gross"].mean() * APR
        print(f"{L:>4} {rebal:>5} | {price:>+12.1%} {res_t['funding'].mean()*APR:>+10.1%} | {st['sharpe']:>+12.2f} {sm['sharpe']:>+12.2f} | "
              f"{res_t['net'].mean()*APR:>+12.1%} {st['turnover_per_day']:>8.2f} {p:>7.3f} | {h1:+.2f}/{h2:+.2f}")
