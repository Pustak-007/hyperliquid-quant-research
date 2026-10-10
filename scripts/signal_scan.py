"""Horizon scan: does cumulative factor-residual return over the past h bars predict the NEXT f bars'
residual return across coins (rank IC)? Negative IC => reversal, positive => momentum.

Signal at close t is known; we enter one bar later (close t+1) and hold f bars, so forward return is
residual return over bars t+2 .. t+1+f. Significance via circular block bootstrap of the IC series.
Also reports IC by calendar third, to expose regime flips like the one seen in the first backtest.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from statarb.data import load_panel  # noqa: E402
from statarb.inference import block_bootstrap_mean  # noqa: E402
from statarb.signals import residual_returns  # noqa: E402

HS = [1, 3, 6, 12, 24, 48, 72, 168]
FS = [6, 24, 72]
K = 3
LAG = 1


def rank_ic_series(sig: np.ndarray, fwd: np.ndarray, min_n: int = 8):
    """Per-row Spearman correlation between sig and fwd over the valid cross-section."""
    out = np.full(len(sig), np.nan)
    for t in range(len(sig)):
        ok = ~np.isnan(sig[t]) & ~np.isnan(fwd[t])
        if ok.sum() >= min_n:
            a = rankdata(sig[t][ok])
            b = rankdata(fwd[t][ok])
            out[t] = np.corrcoef(a, b)[0, 1]
    return out


def main():
    close, _ = load_panel("1h")
    ret = close.pct_change()
    print(f"panel: {close.shape[1]} coins, {len(close)} bars, {close.index[0]:%Y-%m-%d} -> {close.index[-1]:%Y-%m-%d}")
    resid, _ = residual_returns(ret, k=K)
    R = resid.fillna(0.0).where(resid.notna())  # keep NaN where invalid
    sig_window = 24 * 14
    sd = resid.rolling(sig_window, min_periods=sig_window // 2).std()

    rows = []
    n_tests = 0
    for h in HS:
        cum = resid.rolling(h, min_periods=h).sum()
        z = (cum / (sd * np.sqrt(h))).values
        for f in FS:
            fwd = resid.rolling(f, min_periods=f).sum().shift(-(LAG + f)).values  # residual return t+1+1..t+1+f
            ic = rank_ic_series(z, fwd)
            block = max(h, f)
            m, lo, hi, p = block_bootstrap_mean(ic, block=block)
            thirds = [np.nanmean(x) for x in np.array_split(ic, 3)]
            rows.append(dict(h=h, f=f, ic=m, lo=lo, hi=hi, p=p, t1=thirds[0], t2=thirds[1], t3=thirds[2]))
            n_tests += 1

    df = pd.DataFrame(rows)
    bonf = 0.05 / n_tests
    df["verdict"] = np.where(df.p < bonf, np.where(df.ic < 0, "REVERSAL*", "MOMENTUM*"),
                             np.where(df.p < 0.05, "weak?", "-"))
    pd.set_option("display.width", 200, "display.float_format", lambda v: f"{v:+.4f}")
    print(f"\nrank IC of past-h residual return vs next-f residual return ({n_tests} tests; * = survives Bonferroni p<{bonf:.4f})")
    print(df.rename(columns={"t1": "IC_1st3rd", "t2": "IC_2nd3rd", "t3": "IC_3rd3rd"}).to_string(index=False))
    out = Path(__file__).resolve().parents[1] / "data" / "signal_scan.csv"
    df.to_csv(out, index=False)


if __name__ == "__main__":
    main()
