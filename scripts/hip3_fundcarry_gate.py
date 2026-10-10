"""Historical gate run for PR-20261010-hip3-funding-diff-carry (locked rules, ONE run, no tuning). Gate: net P&L > 0."""
import numpy as np, pandas as pd
from pathlib import Path
D = Path(__file__).resolve().parent.parent / "data" / "hip3"
PAIRS = [("MU", "SNDK"), ("AMD", "INTC"), ("COIN", "CRCL")]
LEG, ENTER, EXIT, FEE_BPS, EQ0 = 75.0, 0.15, 0.05, 10.0, 500.0


def load(c):
    k = pd.read_parquet(D / f"xyz_{c}_1h.parquet").set_index("ts")
    f = pd.read_parquet(D / f"xyz_{c}_funding.parquet").set_index("ts")["rate"]
    f.index = f.index.floor("h")                      # exchange timestamps carry ms jitter
    return k, f[~f.index.duplicated(keep="last")]


def run_pair(a, b):
    (ka, fa), (kb, fb) = load(a), load(b)
    idx = ka.index.intersection(kb.index); ka, kb = ka.loc[idx], kb.loc[idx]
    fa, fb = fa.reindex(idx), fb.reindex(idx)
    F14 = (fa.rolling(336, min_periods=300).mean().shift(1) - fb.rolling(336, min_periods=300).mean().shift(1)) * 8760   # uses funding before bar t
    fa0, fb0 = fa.fillna(0.0), fb.fillna(0.0)
    pos, ent_i, qa, qb, rows, n = 0, None, 0.0, 0.0, [], 0
    for i in range(len(idx) - 1):
        t = idx[i]
        if pos != 0 and i > ent_i:
            pnl = qa * (ka["c"].iloc[i] - ka["c"].iloc[i - 1]) + qb * (kb["c"].iloc[i] - kb["c"].iloc[i - 1])
            pnl -= qa * ka["c"].iloc[i] * fa0.iloc[i] + qb * kb["c"].iloc[i] * fb0.iloc[i]
            rows.append((t, pnl))
        if t.hour != 0 or pd.isna(F14.iloc[i]):
            continue
        d, nxt = F14.iloc[i], i + 1
        if pos != 0 and (abs(d) < EXIT or np.sign(d) != -pos):          # pos=-1 means short A (d>0)
            pa, pb = ka["o"].iloc[nxt], kb["o"].iloc[nxt]
            rows.append((idx[nxt], qa * (pa - ka["c"].iloc[i]) + qb * (pb - kb["c"].iloc[i]) - (abs(qa) * pa + abs(qb) * pb) * FEE_BPS / 1e4)); pos = 0
        elif pos == 0 and abs(d) >= ENTER:
            pos = -1 if d > 0 else 1
            pa, pb = ka["o"].iloc[nxt], kb["o"].iloc[nxt]
            qa, qb = pos * LEG / pa, -pos * LEG / pb
            rows.append((idx[nxt], -(abs(qa) * pa + abs(qb) * pb) * FEE_BPS / 1e4 + qa * (ka["c"].iloc[nxt] - pa) + qb * (kb["c"].iloc[nxt] - pb)))
            ent_i, n = nxt, n + 1
    return pd.Series(dict(rows)), n


tot, N = [], 0
for a, b in PAIRS:
    p, n = run_pair(a, b); N += n; tot.append(p)
    print(f"{a}/{b}: holdings {n}, net P&L ${p.sum():.2f}")
P = pd.concat(tot, axis=1).fillna(0).sum(axis=1).sort_index()
eq = EQ0 + P.cumsum(); dd = (eq.cummax() - eq).max() / EQ0
days = (P.index[-1] - P.index[0]).total_seconds() / 86400; h = len(P) // 2
print(f"\nGATE: net P&L ${P.sum():.2f} over {days:.0f} days | net APR on $500: {P.sum()/EQ0*365/days*100:.2f}% | max DD {dd*100:.2f}% | holdings {N}")
print(f"first half ${P.iloc[:h].sum():.2f}  second half ${P.iloc[h:].sum():.2f}")
print("GATE", "PASS (deploy forward shadow)" if P.sum() > 0 else "FAIL (log as failed; do not deploy)")
