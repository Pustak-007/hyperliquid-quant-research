"""Shadow (paper) trading engine: runs a strategy against LIVE order books, simulates taker fills by walking
the book with real fees, accrues funding, and writes every decision / fill / equity mark to a hash-chained
audit log. Nothing here talks to an exchange's trading API - there is no way for it to place a real order.

Known simplifications (state them when presenting results): taker-only fills, no queue position, fills occur
at the decision-time book plus `extra_slip_bps`, funding accrued from the latest published hourly rate.
"""
import json
from pathlib import Path
import time
from typing import Callable, Protocol

from .audit import AuditLog
from .fills import mid_price, taker_fill


class Strategy(Protocol):
    name: str
    version: str

    def target_notional(self, ts: float, books: dict, state: dict) -> dict:
        """Return {coin: signed target USD notional}. Coins not returned keep their current position."""


class ShadowEngine:
    def __init__(self, strategy: Strategy, log: AuditLog, equity0: float = 500.0, fee_bps: float = 4.5,
                 extra_slip_bps: float = 1.0, min_trade_usd: float = 10.0,
                 max_pos_usd: float = 100.0, max_gross_usd: float = 300.0,
                 fee_fn: Callable[[str], float] | None = None):
        self.strategy, self.log = strategy, log
        self.equity0, self.fee_bps, self.extra_slip_bps = equity0, fee_bps, extra_slip_bps
        self.fee_fn = fee_fn or (lambda coin: self.fee_bps)   # per-instrument taker fee in bps (spot vs perp)
        self.min_trade_usd, self.max_pos_usd, self.max_gross_usd = min_trade_usd, max_pos_usd, max_gross_usd
        self.qty: dict[str, float] = {}
        self.entry_px: dict[str, float] = {}      # volume-weighted average entry price of the open position
        self.cash = equity0
        self.fees = 0.0
        self.funding_paid = 0.0
        self.last_mid: dict[str, float] = {}

    # ---- accounting -------------------------------------------------------------------------------
    def notionals(self, books) -> dict:
        out = {}
        for c, q in self.qty.items():
            if c in books:
                self.last_mid[c] = mid_price(books[c])
            out[c] = q * self.last_mid.get(c, 0.0)
        return out

    def equity(self) -> float:
        return self.cash + sum(q * self.last_mid.get(c, 0.0) for c, q in self.qty.items())

    def state_view(self, books) -> dict:
        n = self.notionals(books)
        return {"positions_usd": n, "equity": self.equity(), "gross_usd": sum(abs(v) for v in n.values())}

    # ---- main step --------------------------------------------------------------------------------
    def on_books(self, books: dict, ts: float | None = None):
        ts = ts or time.time()
        for c, b in books.items():
            self.last_mid[c] = mid_price(b)
        state = self.state_view(books)
        targets = self.strategy.target_notional(ts, books, state)
        rec = {"targets": targets, "positions_usd": state["positions_usd"], "equity": state["equity"]}
        if hasattr(self.strategy, "get_state"):
            rec["strat_state"] = self.strategy.get_state()
        self.log.append("decision", rec)

        clipped = {c: max(-self.max_pos_usd, min(self.max_pos_usd, t)) for c, t in targets.items()}
        gross_after = sum(abs(clipped.get(c, state["positions_usd"].get(c, 0.0))) for c in set(clipped) | set(state["positions_usd"]))
        if gross_after > self.max_gross_usd:
            self.log.append("risk_reject", {"reason": "gross cap", "gross_after": gross_after, "cap": self.max_gross_usd})
            return
        for coin, tgt in clipped.items():
            if coin not in books:
                continue
            delta = tgt - state["positions_usd"].get(coin, 0.0)
            if abs(delta) < self.min_trade_usd:
                continue
            held = self.qty.get(coin, 0.0)
            if tgt == 0.0 and abs(held) > 0:   # flatten by quantity so no residual position is left behind
                f = taker_fill(books[coin], -1 if held > 0 else 1, fee_bps=self.fee_fn(coin),
                               extra_slip_bps=self.extra_slip_bps, qty_target=abs(held))
            else:
                f = taker_fill(books[coin], 1 if delta > 0 else -1, abs(delta), self.fee_fn(coin), self.extra_slip_bps)
            if f["filled_notional"] <= 0:
                self.log.append("fill_failed", {"coin": coin, "delta_usd": delta})
                continue
            self._apply_fill(coin, f["side"], f["qty"], f["vwap"], f["fee_usd"])
            self.log.append("fill", {"coin": coin, **f})

    def _apply_fill(self, coin, side, qty, vwap, fee):
        old = self.qty.get(coin, 0.0)
        new = old + side * qty
        if abs(new) < 1e-12:
            self.entry_px.pop(coin, None)
            new = 0.0
        elif old == 0.0 or (old > 0) != (new > 0):                     # opened, or flipped through zero
            self.entry_px[coin] = vwap
        elif abs(new) > abs(old):                                       # added to the position: re-average
            self.entry_px[coin] = (abs(old) * self.entry_px.get(coin, vwap) + qty * vwap) / abs(new)
        self.qty[coin] = new                                            # (reducing leaves the entry price unchanged)
        self.cash += -side * qty * vwap - fee
        self.fees += fee

    def accrue_funding(self, rates: dict, dt_hours: float):
        """rates: {coin: hourly funding rate}. Positive rate => longs pay shorts."""
        paid = 0.0
        for c, q in self.qty.items():
            if c in rates and c in self.last_mid:
                paid += q * self.last_mid[c] * rates[c] * dt_hours
        self.cash -= paid
        self.funding_paid += paid

    def snapshot(self, books, extra: dict | None = None):
        n = self.notionals(books)
        self.log.append("equity", {**(extra or {}), "equity": self.equity(), "cash": self.cash, "positions_usd": n,
                                   "qty": dict(self.qty), "entry_px": dict(self.entry_px),
                                   "gross_usd": sum(abs(v) for v in n.values()),
                                   "fees_paid": self.fees, "funding_paid": self.funding_paid})


    # ---- resume after a restart ----------------------------------------------------------------------
    def restore_from_log(self, path):
        """Rebuild cash / quantities / fee totals from an existing session log: take the last equity snapshot,
        then replay the fills recorded after it. Returns the last strategy state seen (or None)."""
        recs = [json.loads(l) for l in Path(path).read_text().splitlines()]
        snaps = [i for i, r in enumerate(recs) if r["kind"] == "equity" and "qty" in r["data"]]
        start = 0
        if snaps:
            d = recs[snaps[-1]]["data"]
            self.cash, self.qty, self.entry_px = d["cash"], dict(d["qty"]), dict(d.get("entry_px", {}))
            self.fees, self.funding_paid = d["fees_paid"], d["funding_paid"]
            start = snaps[-1] + 1
        for r in recs[start:]:
            if r["kind"] == "fill":
                f = r["data"]
                self._apply_fill(f["coin"], f["side"], f["qty"], f["vwap"], f["fee_usd"])
        states = [r["data"]["strat_state"] for r in recs if r["kind"] == "decision" and "strat_state" in r["data"]]
        return states[-1] if states else None
