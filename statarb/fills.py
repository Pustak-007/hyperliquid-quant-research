"""Taker fill simulation by walking the visible order book."""

BOOK = dict  # {"bids": [(px, sz), ...] best first, "asks": [(px, sz), ...] best first}


def mid_price(book: BOOK) -> float:
    return (book["bids"][0][0] + book["asks"][0][0]) / 2.0


def taker_fill(book: BOOK, side: int, notional_usd: float = 0.0, fee_bps: float = 4.5, extra_slip_bps: float = 0.0,
               qty_target: float | None = None):
    """Simulate a market order of `notional_usd` (side=+1 buy, -1 sell) against the book.

    Returns a dict with filled notional/qty, VWAP, slippage vs mid (bps, positive = cost), fee, and a
    `partial` flag when the visible depth was insufficient (the unfilled remainder is NOT executed).
    `extra_slip_bps` adds pessimism for latency / book movement between decision and arrival.
    If `qty_target` is given the order is sized in units instead (used to close a position exactly).
    """
    levels = book["asks"] if side > 0 else book["bids"]
    mid = mid_price(book)
    qty = 0.0
    if qty_target is not None:
        rem_q = qty_target
        for px, sz in levels:
            take = min(rem_q, sz)
            qty += take
            rem_q -= take
            if rem_q <= 1e-12:
                break
        notional_usd = qty_target * mid  # reference size for reporting
        # filled notional computed below from the walked levels
        walked, left = 0.0, qty
        for px, sz in levels:
            t = min(left, sz)
            walked += t * px
            left -= t
            if left <= 1e-12:
                break
        filled, remaining = walked, max(rem_q, 0.0) * mid
    else:
        remaining = notional_usd
        for px, sz in levels:
            take = min(remaining, px * sz)
            qty += take / px
            remaining -= take
            if remaining <= 1e-9:
                break
        filled = notional_usd - max(remaining, 0.0)
    vwap = filled / qty if qty > 0 else mid
    slip_bps = side * (vwap - mid) / mid * 1e4 + (extra_slip_bps if filled > 0 else 0.0)
    exec_px = vwap * (1 + side * extra_slip_bps / 1e4) if filled > 0 else mid
    return {
        "side": side, "req_notional": notional_usd, "filled_notional": filled, "qty": qty,
        "vwap": exec_px, "mid": mid, "slip_bps": slip_bps,
        "fee_usd": filled * fee_bps / 1e4, "partial": remaining > 1e-6,
    }
