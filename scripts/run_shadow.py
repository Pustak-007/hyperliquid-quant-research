"""Run a strategy in shadow mode against live Hyperliquid books (read-only; no trading keys involved).

  python scripts/run_shadow.py --strategy demo_plumbing --coins BTC ETH --exploratory --duration 30
  python scripts/run_shadow.py --strategy spot_perp_carry --coins BTC ETH HYPE @142 @151 @107 \
         --prereg PR-20261010-spot-perp-carry --max-pos 125 --max-gross 700 --spot-fee-bps 7
  add --resume data/shadow/<file>.jsonl to continue an existing session (state is rebuilt from the log)

A run must reference a LOCKED pre-registration (hash-verified) or be explicitly flagged --exploratory;
the choice is written into the first record of the audit log. Log: data/shadow/<session>.jsonl
"""
import argparse
import asyncio
import hashlib
import inspect
import json
import socket
import sys
import time
from pathlib import Path

import websockets

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from prereg import check_locked  # noqa: E402
from statarb.audit import AuditLog  # noqa: E402
from statarb.margin import margin_report  # noqa: E402
from statarb.fills import mid_price  # noqa: E402
from statarb.shadow import ShadowEngine  # noqa: E402
from statarb.strategies import REGISTRY  # noqa: E402
from statarb.universe import get_info  # noqa: E402

WS_URL = "wss://api.hyperliquid.xyz/ws"


def parse_book(d):
    bids, asks = d["levels"]
    return {"bids": [(float(l["px"]), float(l["sz"])) for l in bids], "asks": [(float(l["px"]), float(l["sz"])) for l in asks]}


async def feed(coins, books, stop, on_error=None, book_ts=None):
    while not stop.is_set():
        t_conn, n_msg = time.time(), 0
        try:
            async with websockets.connect(WS_URL, ping_interval=20, ping_timeout=20) as ws:
                for c in coins:
                    await ws.send(json.dumps({"method": "subscribe", "subscription": {"type": "l2Book", "coin": c}}))
                while not stop.is_set():
                    m = json.loads(await asyncio.wait_for(ws.recv(), timeout=60))
                    n_msg += 1
                    if m.get("channel") == "l2Book" and m["data"]["levels"][0] and m["data"]["levels"][1]:
                        books[m["data"]["coin"]] = parse_book(m["data"])
                        if book_ts is not None:
                            book_ts[m["data"]["coin"]] = time.time()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            info_ = {"error": repr(e), "cause": repr(e.__cause__), "connected_s": round(time.time() - t_conn, 1), "msgs": n_msg}
            print(f"feed error {info_}; reconnecting", flush=True)
            if on_error:
                on_error(info_)
            await asyncio.sleep(2)


async def main_async(a):
    cls = REGISTRY[a.strategy]
    info = get_info()
    strat = cls(info=info, force_eval=a.eval_now)
    if a.eval_now and a.prereg:
        sys.exit("refusing to start: --eval-now (testing shortcut) cannot be combined with --prereg")
    if a.prereg:
        ok, detail = check_locked(a.prereg)   # (not `info`: that name is the exchange client)
        if not ok:
            sys.exit(f"refusing to start: {detail}")
        prereg = {"id": a.prereg, "sha256": detail}
    elif a.exploratory:
        prereg = {"id": "EXPLORATORY"}
    else:
        sys.exit("refusing to start: pass --prereg <locked id> or --exploratory")

    spot_fee = a.spot_fee_bps if a.spot_fee_bps is not None else a.fee_bps
    fee_fn = lambda c: spot_fee if c.startswith("@") else a.fee_bps   # noqa: E731  (spot pairs are named "@N")
    eng_kw = dict(equity0=a.equity, fee_bps=a.fee_bps, extra_slip_bps=a.slip_bps, max_pos_usd=a.max_pos,
                  max_gross_usd=a.max_gross, fee_fn=fee_fn)
    start_rec = {
        "strategy": strat.name, "version": strat.version, "coins": a.coins, "prereg": prereg,
        "code_sha256": hashlib.sha256(inspect.getsource(sys.modules[cls.__module__]).encode()).hexdigest(),
        "engine": {**{k: v for k, v in eng_kw.items() if k != "fee_fn"}, "spot_fee_bps": spot_fee},
        "host": socket.gethostname()}
    if a.resume:
        path = Path(a.resume)
        first = json.loads(path.read_text().splitlines()[0])["data"]
        if first["prereg"].get("id") != prereg["id"] or first["strategy"] != strat.name:
            sys.exit("refusing to resume: strategy / pre-registration differ from the original session")
        log = AuditLog(path)                                  # verifies the whole chain before appending
        eng = ShadowEngine(strat, log, **eng_kw)
        if hasattr(strat, "set_state"):
            strat.set_state(eng.restore_from_log(path))
        else:
            eng.restore_from_log(path)
        log.append("session_resume", start_rec)
        print(f"resumed {path.name}: qty={eng.qty} cash={eng.cash:.4f}")
    else:
        sess = time.strftime("%Y%m%d-%H%M%S")
        log = AuditLog(ROOT / "data" / "shadow" / f"{sess}-{a.strategy}.jsonl")
        log.append("session_start", start_rec)
        eng = ShadowEngine(strat, log, **eng_kw)

    books, book_ts, stop = {}, {}, asyncio.Event()
    rates, last_fund_t, last_stale_log, last_margin_warn = {}, time.time(), 0.0, 0.0
    max_lev = {m["name"]: float(m["maxLeverage"]) for m in info.meta()["universe"]}
    feeder = asyncio.create_task(feed(a.coins, books, stop, on_error=lambda d: log.append("feed_error", d), book_ts=book_ts))
    t0 = last_snap = time.time()
    try:
        while a.duration is None or time.time() - t0 < a.duration:
            await asyncio.sleep(a.tick)
            if not all(c in books for c in a.coins):
                continue
            stale = {c: round(time.time() - book_ts.get(c, 0), 1) for c in a.coins if time.time() - book_ts.get(c, 0) > a.max_book_age}
            if stale:                                  # never trade on old books; leave a record of the gap (rate-limited)
                if time.time() - last_stale_log > 60:
                    log.append("stale_books", {"age_s": stale, "max_book_age_s": a.max_book_age})
                    last_stale_log = time.time()
                continue
            if hasattr(strat, "refresh"):
                await asyncio.to_thread(strat.refresh, time.time())   # blocking REST calls, off the event loop
            snap = dict(books)
            eng.on_books(snap)
            now = time.time()
            if now - last_snap >= a.snapshot:
                meta, ctxs = await asyncio.to_thread(info.meta_and_asset_ctxs)
                rates = {m["name"]: float(c["funding"]) for m, c in zip(meta["universe"], ctxs) if m["name"] in a.coins}
                eng.accrue_funding(rates, (now - last_fund_t) / 3600.0)
                last_fund_t = now
                mids = {c: mid_price(b) for c, b in snap.items()}
                mrep = margin_report(eng.qty, eng.entry_px, mids, max_lev, leverage=a.perp_leverage)
                eng.snapshot(snap, extra={"margin": mrep})
                worst = min((v["dist_to_liq"] for v in mrep.values()), default=None)
                if worst is not None and worst < a.margin_warn and now - last_margin_warn > 600:
                    log.append("margin_warning", {"worst_dist_to_liq": worst, "threshold": a.margin_warn, "margin": mrep})
                    print(f"MARGIN WARNING: nearest liquidation {worst:.1%} away", flush=True)
                    last_margin_warn = now
                last_snap = now
                print(f"{time.strftime('%H:%M:%S')} equity {eng.equity():.4f} fees {eng.fees:.4f} pos {eng.notionals(snap)}", flush=True)
    finally:
        stop.set()
        feeder.cancel()
        if books:
            eng.snapshot(dict(books))
        log.append("session_end", {"equity": eng.equity(), "fees": eng.fees, "funding_paid": eng.funding_paid})
        print(f"log: {log.path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--strategy", required=True, choices=list(REGISTRY))
    ap.add_argument("--coins", nargs="+", required=True)
    ap.add_argument("--prereg")
    ap.add_argument("--exploratory", action="store_true")
    ap.add_argument("--tick", type=float, default=2.0, help="seconds between strategy evaluations")
    ap.add_argument("--snapshot", type=float, default=60.0, help="seconds between equity/funding marks")
    ap.add_argument("--duration", type=float, default=None, help="stop after N seconds (default: run forever)")
    ap.add_argument("--equity", type=float, default=500.0)
    ap.add_argument("--fee-bps", type=float, default=4.5)
    ap.add_argument("--slip-bps", type=float, default=1.0)
    ap.add_argument("--spot-fee-bps", type=float, default=None, help="taker fee for spot pairs (default: same as --fee-bps)")
    ap.add_argument("--max-pos", type=float, default=100.0, help="per-instrument position cap, USD")
    ap.add_argument("--max-gross", type=float, default=300.0, help="gross exposure cap, USD")
    ap.add_argument("--resume", help="existing session log to continue")
    ap.add_argument("--perp-leverage", type=float, default=2.0, help="assumed leverage on the perp leg (isolated model)")
    ap.add_argument("--margin-warn", type=float, default=0.20, help="log a warning if a short is within this fraction of liquidation")
    ap.add_argument("--max-book-age", type=float, default=30.0, help="skip trading while any book is older than this (s)")
    ap.add_argument("--eval-now", action="store_true", help="TESTING ONLY: evaluate the daily signal immediately")
    a = ap.parse_args()
    try:
        asyncio.run(main_async(a))
    except KeyboardInterrupt:
        pass
