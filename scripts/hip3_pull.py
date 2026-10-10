"""Pull 1h candles + funding history for liquid HIP-3 (xyz etc.) perps into data/hip3/ (parquet, resumable). Read-only public API."""
import sys, time
from pathlib import Path
import pandas as pd, requests

U = "https://api.hyperliquid.xyz/info"
OUT = Path(__file__).resolve().parent.parent / "data" / "hip3"
MIN_VOL = float(sys.argv[1]) if len(sys.argv) > 1 else 5e6


def post(b, tries=8):
    for i in range(tries):
        r = requests.post(U, json=b, timeout=30)
        if r.status_code == 429:
            time.sleep(2 ** i); continue
        r.raise_for_status(); time.sleep(0.25); return r.json()
    raise RuntimeError("rate limited")


def liquid():
    out = []
    for d in [x["name"] for x in post({"type": "perpDexs"}) if x]:
        meta, ctx = post({"type": "metaAndAssetCtxs", "dex": d})
        out += [m["name"] for m, c in zip(meta["universe"], ctx) if float(c["dayNtlVlm"]) >= MIN_VOL]
    return out


def candles(coin):
    r = post({"type": "candleSnapshot", "req": {"coin": coin, "interval": "1h", "startTime": 0, "endTime": int(time.time() * 1000)}})
    df = pd.DataFrame(r); df["ts"] = pd.to_datetime(df["t"], unit="ms", utc=True)
    for c in "ohlcv": df[c] = df[c].astype(float)
    return df[["ts", "o", "h", "l", "c", "v"]]


def funding(coin):
    rows, t = [], 0
    while True:
        r = post({"type": "fundingHistory", "coin": coin, "startTime": t})
        if not r: break
        rows += r
        if len(r) < 500: break
        t = r[-1]["time"] + 1
    df = pd.DataFrame(rows); df["ts"] = pd.to_datetime(df["time"], unit="ms", utc=True)
    df["rate"] = df["fundingRate"].astype(float); df["premium"] = df["premium"].astype(float)
    return df[["ts", "rate", "premium"]].drop_duplicates("ts")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for coin in liquid():
        f = OUT / (coin.replace(":", "_") + "_{}.parquet")
        try:
            candles(coin).to_parquet(str(f).format("1h"), index=False)
            funding(coin).to_parquet(str(f).format("funding"), index=False)
            print("ok", coin, flush=True)
        except Exception as e:
            print("FAIL", coin, e, flush=True)
