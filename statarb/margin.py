"""Perp short margin monitor (isolated-margin model, matches PR-20261010-spot-perp-carry section 4).

Hyperliquid: maintenance margin = 0.5 / maxLeverage of notional for the first margin tier (positions this small never
leave it); leverage is only checked when a position opens, so it must be watched afterwards. Short with entry price E,
posted margin = notional/L, quantity q: liquidated when  margin + q(E - P) <= mmr * q * P,
i.e. at  P_liq = E (1 + 1/L) / (1 + mmr).  Spot (long) legs are never margined here and are ignored.
"""


def liq_price_short(entry: float, leverage: float, mmr: float) -> float:
    return entry * (1.0 + 1.0 / leverage) / (1.0 + mmr)


def margin_report(qty: dict, entry_px: dict, mids: dict, max_lev: dict, leverage: float = 2.0) -> dict:
    out = {}
    for c, q in qty.items():
        if c.startswith("@") or q >= 0 or c not in entry_px or c not in mids or c not in max_lev:
            continue
        mmr = 0.5 / max_lev[c]
        liq = liq_price_short(entry_px[c], leverage, mmr)
        posted = abs(q) * entry_px[c] / leverage
        unreal = q * (mids[c] - entry_px[c])            # q < 0, so a falling price is a gain
        out[c] = {"entry": entry_px[c], "mark": mids[c], "liq_px": liq, "dist_to_liq": liq / mids[c] - 1.0,
                  "mmr": mmr, "margin_posted_usd": posted, "unrealized_usd": unreal,
                  "margin_ratio": (posted + unreal) / (abs(q) * mids[c])}
    return out
