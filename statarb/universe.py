"""Liquid-perp universe selection from Hyperliquid metadata (read-only, public)."""
from hyperliquid.info import Info
from hyperliquid.utils import constants


def get_info() -> Info:
    return Info(constants.MAINNET_API_URL, skip_ws=True)


def liquid_universe(info: Info, min_vol_usd: float = 15e6, min_oi_usd: float = 3e6, top_n: int | None = None):
    """Return [{coin, vol, oi, mark}] sorted by 24h notional volume, filtered by liquidity gates."""
    meta, ctxs = info.meta_and_asset_ctxs()
    rows = []
    for m, c in zip(meta["universe"], ctxs):
        if m.get("isDelisted"):
            continue
        mark = float(c.get("markPx") or 0)
        vol = float(c.get("dayNtlVlm") or 0)
        oi = float(c.get("openInterest") or 0) * mark
        if vol >= min_vol_usd and oi >= min_oi_usd:
            rows.append({"coin": m["name"], "vol": vol, "oi": oi, "mark": mark})
    rows.sort(key=lambda r: r["vol"], reverse=True)
    return rows[:top_n] if top_n else rows
