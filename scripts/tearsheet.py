"""Scorer for the forward shadow run: reads the hash-chained session logs and reports the pre-registered criteria
(PR-20261010-spot-perp-carry sections 7-8). Read-only; nothing here is tuned against live results.

    .venv/bin/python scripts/tearsheet.py data/shadow/*.jsonl
"""
import json
import random
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from statarb.audit import verify  # noqa: E402

DAY = 86400.0
GAP_DISCLOSE_S = 6 * 3600


def load(paths):
    recs = []
    for p in sorted(paths):
        ok, n, msg = verify(p)
        if not ok:
            raise SystemExit(f"{p}: chain NOT intact: {msg}")
        recs += [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]
    return recs


def block_bootstrap(xs, block=3, n=2000, seed=0, lo=10, hi=90):
    """Moving-block bootstrap interval of the mean. Returns (lo, hi) or None if fewer than 2 blocks of data."""
    if len(xs) < 2 * block:
        return None
    rng = random.Random(seed)
    starts = len(xs) - block + 1
    k = max(1, len(xs) // block)
    means = []
    for _ in range(n):
        sample = []
        for _ in range(k):
            s = rng.randrange(starts)
            sample += xs[s:s + block]
        means.append(statistics.fmean(sample))
    means.sort()
    return means[int(n * lo / 100)], means[int(n * hi / 100) - 1]


def compute(recs, equity0=500.0):
    eq = [r for r in recs if r["kind"] == "equity"]
    fills = [r["data"] for r in recs if r["kind"] == "fill"]
    if not eq:
        raise SystemExit("no equity records")
    t0 = next((r["ts"] for r in recs if r["kind"] == "session_start"), recs[0]["ts"])
    t1 = eq[-1]["ts"]
    days = (t1 - t0) / DAY
    final = eq[-1]["data"]["equity"]
    last = eq[-1]["data"]

    peak, mdd = equity0, 0.0
    for r in eq:
        e = r["data"]["equity"]
        peak = max(peak, e)
        mdd = max(mdd, (peak - e) / equity0)

    by_day = {}                                        # last equity of each UTC day
    for r in eq:
        by_day[int(r["ts"] // DAY)] = r["data"]["equity"]
    ends = [equity0] + [by_day[d] for d in sorted(by_day)]
    daily = [(b - a) / equity0 for a, b in zip(ends, ends[1:])]   # first/last entries are partial days
    gross_funding = -last.get("funding_paid", 0.0)     # funding_paid > 0 means we paid
    fees = last.get("fees_paid", 0.0)
    slip_usd = sum(f["filled_notional"] * f["slip_bps"] / 1e4 for f in fills)
    slips = [f["slip_bps"] for f in fills if "slip_bps" in f]

    ts_all = [r["ts"] for r in recs]
    gaps = [(a, b - a) for a, b in zip(ts_all, ts_all[1:]) if b - a > GAP_DISCLOSE_S]
    kinds = Counter(r["kind"] for r in recs)
    return {
        "days": days, "equity_final": final,
        "net_return": (final - equity0) / equity0,
        "net_apr": (final - equity0) / equity0 * 365 / days if days > 0 else float("nan"),
        "max_drawdown": mdd, "worst_day": min(daily) if daily else 0.0,
        "gross_funding": gross_funding, "fees": fees, "slippage_usd": slip_usd,
        "cost_ratio": (fees + slip_usd) / gross_funding if gross_funding > 0 else float("inf"),
        "median_slip_bps": statistics.median(slips) if slips else float("nan"), "n_fills": len(slips),
        "daily": daily, "mean_daily": statistics.fmean(daily) if daily else float("nan"),
        "ci80": block_bootstrap(daily), "gaps": gaps, "kinds": kinds,
    }


def report(m):
    ci = m["ci80"]
    s1 = m["net_apr"] >= 0.04
    rows = [
        ("S1 net APR on $500 >= 4%", f"{m['net_apr'] * 100:.2f}%", s1),
        ("S2 max drawdown <= 2%", f"{m['max_drawdown'] * 100:.3f}%", m["max_drawdown"] <= 0.02),
        ("S3 (fees+slip)/gross funding <= 30%", f"{m['cost_ratio'] * 100:.0f}%", m["cost_ratio"] <= 0.30),
        ("S4 median slip <= 3 bps/leg", f"{m['median_slip_bps']:.2f} bps ({m['n_fills']} fills)", m["median_slip_bps"] <= 3),
        ("S5 80% block-bootstrap lower bound > 0",
         "insufficient data (<6 daily points)" if ci is None else f"[{ci[0] * 1e4:.2f}, {ci[1] * 1e4:.2f}] bps/day",
         None if ci is None else ci[0] > 0),
    ]
    print(f"Forward period: {m['days']:.2f} days | equity {m['equity_final']:.2f} | net {m['net_return'] * 100:.3f}%")
    print(f"gross funding ${m['gross_funding']:.3f} | fees ${m['fees']:.3f} | slippage ${m['slippage_usd']:.3f}")
    for name, val, ok in rows:
        print(f"  {'--' if ok is None else ('PASS' if ok else 'FAIL'):4}  {name}: {val}")
    print(f"Kill checks: worst single day {m['worst_day'] * 100:.3f}% (kill if < -1.5%); "
          f"net APR < 2% after 8 weeks / negative after 12 -> kill (days elapsed: {m['days']:.1f})")
    print(f"Gaps > 6h between records: {len(m['gaps'])}" + "".join(f"\n  ts {a:.0f}: {g / 3600:.1f} h" for a, g in m["gaps"]))
    print("Problems logged:", {k: v for k, v in m["kinds"].items() if k in
                               ("feed_error", "stale_books", "margin_warning", "risk_reject", "fill_failed")})
    print("Note: S5 has low power by design (~56 days); first/last daily points are partial days. "
          "Idle capital is included in the $500 base.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    report(compute(load(sys.argv[1:])))
