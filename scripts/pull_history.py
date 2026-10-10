"""Pull available candle + funding history for the liquid universe into data/hist/ (parquet).

Hyperliquid's candle endpoint only serves the most recent ~5000 candles per interval
(~17 days of 5m, ~208 days of 1h), so run this regularly and let files accumulate.
"""
import argparse
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from statarb.universe import get_info, liquid_universe  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "data" / "hist"
MS = {"5m": 5 * 60_000, "1h": 3_600_000}
PACE_S = 4.0          # candleSnapshot(5000) is heavy against the ~1200 weight/min IP budget
FRESH_S = 6 * 3600    # skip a dataset already written within this window (lets reruns resume)


def call(fn, *args, retries=8):
    """Call an Info endpoint, backing off on 429 rate limits."""
    delay = 5.0
    for attempt in range(retries):
        try:
            out = fn(*args)
            time.sleep(PACE_S)
            return out
        except Exception as e:
            if "429" in str(e) and attempt < retries - 1:
                print(f"    rate limited, sleeping {delay:.0f}s", flush=True)
                time.sleep(delay)
                delay = min(delay * 2, 120)
            else:
                raise


def fresh(path: Path) -> bool:
    return path.exists() and time.time() - path.stat().st_mtime < FRESH_S


def pull_candles(info, coin, interval, n=5000):
    end = int(time.time() * 1000)
    start = end - n * MS[interval]
    raw = call(info.candles_snapshot, coin, interval, start, end)
    if not raw:
        return pd.DataFrame()
    df = pd.DataFrame(raw).rename(columns={"t": "open_time", "o": "open", "h": "high", "l": "low", "c": "close", "v": "volume"})
    for col in ("open", "high", "low", "close", "volume"):
        df[col] = df[col].astype(float)
    df["open_time"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
    df["coin"] = coin
    # the final candle is still forming -> drop it to avoid lookahead-ish artefacts
    return df[["open_time", "coin", "open", "high", "low", "close", "volume"]].iloc[:-1]


def pull_funding(info, coin, days=180):
    end = int(time.time() * 1000)
    start = end - days * 86_400_000
    frames, cursor = [], start
    while cursor < end:  # endpoint pages ~500 rows at a time
        rows = call(info.funding_history, coin, cursor, end)
        if not rows:
            break
        frames.append(pd.DataFrame(rows))
        last = rows[-1]["time"]
        if last <= cursor:
            break
        cursor = last + 1
        time.sleep(0.1)
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames).drop_duplicates("time")
    df["time"] = pd.to_datetime(df["time"], unit="ms", utc=True)
    df["fundingRate"] = df["fundingRate"].astype(float)
    df["premium"] = df["premium"].astype(float)
    return df[["time", "coin", "fundingRate", "premium"]]


def merge_save(new: pd.DataFrame, path: Path, key):
    if new.empty:
        return
    if path.exists():
        new = pd.concat([pd.read_parquet(path), new]).drop_duplicates(key, keep="last")
    new.sort_values(key[0]).to_parquet(path, index=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=60)
    ap.add_argument("--funding-days", type=int, default=180)
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    info = get_info()
    uni = liquid_universe(info, top_n=args.top)
    print(f"{len(uni)} liquid perps: {[u['coin'] for u in uni]}")
    for i, u in enumerate(uni, 1):
        coin = u["coin"]
        try:
            for iv in ("5m", "1h"):
                path = OUT / f"candles_{iv}_{coin}.parquet"
                if not fresh(path):
                    merge_save(pull_candles(info, coin, iv), path, ["open_time", "coin"])
            path = OUT / f"funding_{coin}.parquet"
            if not fresh(path):
                merge_save(pull_funding(info, coin, args.funding_days), path, ["time", "coin"])
            print(f"[{i}/{len(uni)}] {coin} ok")
        except Exception as e:  # keep going; one bad coin shouldn't kill the pull
            print(f"[{i}/{len(uni)}] {coin} FAILED: {e}")
        time.sleep(0.2)


if __name__ == "__main__":
    main()
