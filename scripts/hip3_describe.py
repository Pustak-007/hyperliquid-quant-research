"""Descriptive (no tests, no trials) look at pulled HIP-3 data: history span, funding level/dispersion, weekday vs weekend vol."""
from pathlib import Path
import numpy as np, pandas as pd
D = Path(__file__).resolve().parent.parent / "data" / "hip3"
print(f"{'coin':14}{'days':>5}{'fund mean%':>11}{'fund sd%':>9}{'%@base':>7}{'%neg':>6}{'wkday vol':>10}{'wkend vol':>10}{'ratio':>6}")
allf = {}
for f in sorted(D.glob("*_1h.parquet")):
    n = f.name[:-11]; c = pd.read_parquet(f).set_index("ts"); fu = pd.read_parquet(D / f"{n}_funding.parquet").set_index("ts")
    r = np.log(c["c"]).diff().dropna(); we = r.index.weekday >= 5
    apr = fu["rate"] * 8760 * 100; allf[n] = apr
    base = (np.abs(fu["rate"] - 0.0000125) < 2e-7).mean() * 100
    vw, ve = r[~we].std() * 1e4, r[we].std() * 1e4
    print(f"{n:14}{len(c)/24:5.0f}{apr.mean():11.1f}{apr.std():9.1f}{base:7.0f}{(apr<0).mean()*100:6.0f}{vw:10.1f}{ve:10.1f}{ve/vw:6.2f}")
F = pd.DataFrame(allf)
rec = F[F.index >= F.index.max() - pd.Timedelta(days=30)]
print("\nlast 30d cross-section mean funding APR %:", round(rec.mean().mean(), 1), "| mean of per-coin sd:", round(rec.std().mean(), 1))
print("weekday vs weekend mean funding APR % (all coins, last 30d):", round(rec[rec.index.weekday<5].mean().mean(),1), round(rec[rec.index.weekday>=5].mean().mean(),1))
print("weekday vs weekend per-coin funding sd (last 30d):", round(rec[rec.index.weekday<5].std().mean(),1), round(rec[rec.index.weekday>=5].std().mean(),1))
