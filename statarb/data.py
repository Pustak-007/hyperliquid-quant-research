"""Load the parquet history written by scripts/pull_history.py into aligned panels."""
from pathlib import Path

import numpy as np
import pandas as pd

HIST = Path(__file__).resolve().parents[1] / "data" / "hist"


def load_panel(interval: str = "1h", min_bars: int = 1500):
    """Return (close, funding): DataFrames indexed by UTC bar-open time, one column per coin.

    funding is the hourly funding rate per bar (positive => longs pay shorts), 0 where unknown.
    The panel starts where funding history starts so funding costs are never silently zero.
    """
    closes, fundings = {}, {}
    for p in sorted(HIST.glob(f"candles_{interval}_*.parquet")):
        coin = p.stem.split("_", 2)[2]
        f = HIST / f"funding_{coin}.parquet"
        if not f.exists():
            continue
        c = pd.read_parquet(p).drop_duplicates("open_time").set_index("open_time")["close"]
        if len(c) < min_bars:
            continue
        fd = pd.read_parquet(f)
        fd["bar"] = fd["time"].dt.floor("h")
        closes[coin] = c
        fundings[coin] = fd.groupby("bar")["fundingRate"].last()
    close = pd.DataFrame(closes).sort_index()
    funding = pd.DataFrame(fundings).reindex(close.index).fillna(0.0)
    start = max(s.index.min() for s in fundings.values())
    start = min(start, close.index[len(close) // 2])  # don't trim more than half the sample
    return close.loc[start:], funding.loc[start:]
