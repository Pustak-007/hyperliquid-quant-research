"""Historical gate run for PR-20261010-hip3-semis-pairs. Implements the locked rules exactly; ONE run, no tuning.
Deployment gate: net P&L after costs must be > 0 (descriptive only, never confirmatory)."""
import numpy as np, pandas as pd
from pathlib import Path
D = Path(__file__).resolve().parent.parent / "data" / "hip3"
PAIRS = [("MU", "SNDK"), ("AMD", "INTC"), ("COIN", "CRCL")]
LEG, LOOK, ENTER, EXIT, STOP, TSTOP_H, FEE_BPS, EQ0 = 75.0, 120, 2.0, 0.5, 4.0, 24, 10.0, 500.0


def load(c):
    k = pd.read_parquet(D / f"xyz_{c}_1h.parquet").set_index("ts")
    f = pd.read_parquet(D / f"xyz_{c}_funding.parquet").set_index("ts")["rate"]
    return k, f


def run_pair(a, b):
    (ka, fa), (kb, fb) = load(a), load(b)
    idx = ka.index.intersection(kb.index)
    ka, kb = ka.loc[idx], kb.loc[idx]
    fa, fb = fa.reindex(idx).fillna(0.0), fb.reindex(idx).fillna(0.0)
    wd = (idx.weekday < 4) | ((idx.weekday == 4) & (idx.hour <= 21))
    s = np.log(ka["c"]) - np.log(kb["c"])
    sw = s[wd]
    mu, sd = sw.rolling(LOOK).mean().shift(1), sw.rolling(LOOK).std().shift(1)
    z = ((sw - mu) / sd).reindex(idx)
    pos, ent_i, qa, qb, pnl_rows, trades = 0, None, 0.0, 0.0, [], []
    cum_fee = 0.0
    for i in range(len(idx) - 1):
        t = idx[i]; nxt = i + 1                       # execute at next bar's open
        # mark-to-market this bar (close to close) + funding, for the open position
        if pos != 0 and i > ent_i:
            pnl = qa * (ka["c"].iloc[i] - ka["c"].iloc[i - 1]) + qb * (kb["c"].iloc[i] - kb["c"].iloc[i - 1])
            pnl -= (qa * ka["c"].iloc[i] * fa.iloc[i] + qb * kb["c"].iloc[i] * fb.iloc[i])  # longs pay positive funding
            pnl_rows.append((t, pnl))
        if not wd[i] or pd.isna(z.iloc[i]):
            continue
        flatten = (t.weekday() == 4 and t.hour >= 21)
        if pos != 0:
            zi = z.iloc[i]
            if abs(zi) <= EXIT or abs(zi) >= STOP or (i - ent_i) >= TSTOP_H or flatten:
                pa, pb = ka["o"].iloc[nxt], kb["o"].iloc[nxt]
                gross_exit = qa * (pa - ka["c"].iloc[i]) + qb * (pb - kb["c"].iloc[i])
                fee = (abs(qa) * pa + abs(qb) * pb) * FEE_BPS / 1e4
                pnl_rows.append((idx[nxt], gross_exit - fee)); trades.append(dict(pair=f"{a}/{b}", exit=idx[nxt]))
                pos = 0
        elif not flatten and abs(z.iloc[i]) >= ENTER:
            pos = -1 if z.iloc[i] > 0 else 1           # z>2: short A / long B
            pa, pb = ka["o"].iloc[nxt], kb["o"].iloc[nxt]
            qa, qb = pos * LEG / pa, -pos * LEG / pb
            fee = (abs(qa) * pa + abs(qb) * pb) * FEE_BPS / 1e4
            # P&L from entry open to this bar's close is excluded; first mark is next bar's close vs the entry open
            pnl_rows.append((idx[nxt], -fee + qa * (ka["c"].iloc[nxt] - pa) + qb * (kb["c"].iloc[nxt] - pb)))
            pos, ent_i = pos, nxt
    # mark bar after entry already included above; avoid double count: loop's i>ent_i condition starts after ent bar
    return pd.Series(dict(pnl_rows)) if pnl_rows else pd.Series(dtype=float), trades


tot, allt = [], []
for a, b in PAIRS:
    p, tr = run_pair(a, b)
    allt += tr; tot.append(p.groupby(level=0).sum())
    print(f"{a}/{b}: trades {len(tr)}, net P&L ${p.sum():.2f}")
P = pd.concat(tot, axis=1).fillna(0).sum(axis=1).sort_index()
eq = EQ0 + P.cumsum(); dd = (eq.cummax() - eq).max() / EQ0
days = (P.index[-1] - P.index[0]).total_seconds() / 86400
h = len(P) // 2
print(f"\nGATE: net P&L ${P.sum():.2f} over {days:.0f} days | net APR on $500: {P.sum() / EQ0 * 365 / days * 100:.2f}% | max DD {dd*100:.2f}% | round trips {len(allt)}")
print(f"first half ${P.iloc[:h].sum():.2f}  second half ${P.iloc[h:].sum():.2f}")
print("GATE", "PASS (deploy forward shadow)" if P.sum() > 0 else "FAIL (log as failed; do not deploy)")
