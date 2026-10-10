"""Record top-of-book L2 (5 levels/side, throttled) + trades for liquid perps to parquet.

Output: data/l2/date=YYYY-MM-DD/hour=HH/{l2,trades}_<ts>.parquet  (sync to S3 with `aws s3 sync`).
Run under systemd/tmux on a small EC2 instance. Reconnects automatically.
"""
import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

import pandas as pd
import websockets

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from statarb.universe import get_info, liquid_universe  # noqa: E402

WS_URL = "wss://api.hyperliquid.xyz/ws"
OUT = Path(__file__).resolve().parents[1] / "data" / "l2"
LEVELS = 5


class Recorder:
    def __init__(self, coins, throttle_s, flush_s):
        self.coins, self.throttle_s, self.flush_s = coins, throttle_s, flush_s
        self.last_book = {}
        self.l2_rows, self.trade_rows = [], []

    def on_l2(self, d):
        coin, ts = d["coin"], d["time"]
        if ts - self.last_book.get(coin, 0) < self.throttle_s * 1000:
            return
        self.last_book[coin] = ts
        bids, asks = d["levels"]
        row = {"ts": ts, "coin": coin}
        for i in range(LEVELS):
            for side, lv in (("b", bids), ("a", asks)):
                row[f"{side}px{i}"] = float(lv[i]["px"]) if i < len(lv) else None
                row[f"{side}sz{i}"] = float(lv[i]["sz"]) if i < len(lv) else None
        self.l2_rows.append(row)

    def on_trades(self, trades):
        for t in trades:
            self.trade_rows.append({"ts": t["time"], "coin": t["coin"], "px": float(t["px"]),
                                    "sz": float(t["sz"]), "side": t["side"], "tid": t["tid"]})

    def flush(self):
        now = pd.Timestamp.now(tz="UTC")
        d = OUT / f"date={now:%Y-%m-%d}" / f"hour={now:%H}"
        d.mkdir(parents=True, exist_ok=True)
        for name, rows in (("l2", self.l2_rows), ("trades", self.trade_rows)):
            if rows:
                pd.DataFrame(rows).to_parquet(d / f"{name}_{int(time.time())}.parquet", index=False)
        print(f"{now:%H:%M:%S} flushed l2={len(self.l2_rows)} trades={len(self.trade_rows)}", flush=True)
        self.l2_rows, self.trade_rows = [], []

    async def run(self):
        async def flusher():
            while True:
                await asyncio.sleep(self.flush_s)
                self.flush()

        task = asyncio.create_task(flusher())
        backoff = 1
        try:
            while True:
                try:
                    async with websockets.connect(WS_URL, ping_interval=20, ping_timeout=20) as ws:
                        for c in self.coins:
                            for typ in ("l2Book", "trades"):
                                await ws.send(json.dumps({"method": "subscribe", "subscription": {"type": typ, "coin": c}}))
                        print(f"connected, subscribed to {len(self.coins)} coins", flush=True)
                        backoff = 1
                        while True:
                            # watchdog: a silent socket (no data for 60s) is treated as dead -> reconnect
                            msg = await asyncio.wait_for(ws.recv(), timeout=60)
                            m = json.loads(msg)
                            ch = m.get("channel")
                            if ch == "l2Book":
                                self.on_l2(m["data"])
                            elif ch == "trades":
                                self.on_trades(m["data"])
                except Exception as e:
                    print(f"ws error: {e!r}; reconnect in {backoff}s", flush=True)
                    self.flush()
                    await asyncio.sleep(backoff)
                    backoff = min(backoff * 2, 60)
        finally:
            task.cancel()
            self.flush()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=30)
    ap.add_argument("--throttle", type=float, default=1.0, help="min seconds between stored book snapshots per coin")
    ap.add_argument("--flush", type=float, default=300.0)
    ap.add_argument("--extra", nargs="*", default=[], help="extra raw market names, e.g. spot pairs like @142")
    args = ap.parse_args()
    coins = [u["coin"] for u in liquid_universe(get_info(), top_n=args.top)] + [c for c in args.extra]
    print("recording:", coins)
    asyncio.run(Recorder(coins, args.throttle, args.flush).run())


if __name__ == "__main__":
    main()
