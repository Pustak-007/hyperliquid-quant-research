"""Strategies usable by the shadow runner. Each has .name, .version, .target_notional(); optional get_state/set_state
(persisted in the audit log so a restarted run resumes) and refresh(now) (blocking, called off the event loop)."""
import time

from .fills import mid_price


class DemoPlumbing:
    """NOT a trading idea. Flips a small ETH/BTC position every few seconds so the engine, fills, funding and audit
    log can be exercised end to end. Never evaluate or present results from this strategy."""
    name, version = "demo_plumbing", "1"

    def __init__(self, flip_s: float = 8.0, size_usd: float = 25.0, **_):
        self.flip_s, self.size = flip_s, size_usd

    def target_notional(self, ts, books, state):
        phase = int(ts // self.flip_s) % 3
        s = (self.size, -self.size, 0.0)[phase]
        return {c: (s if c == "ETH" else -s) for c in ("ETH", "BTC") if c in books}


class SpotPerpCarry:
    """Implements PR-20261010-spot-perp-carry exactly. Long spot / short perp in equal UNITS on BTC, ETH, HYPE.
    Daily at 00:05 UTC (using funding published up to 00:00): enter if F14 >= 5% APR and F3 > 0; once held, exit if
    F14 < 2% APR or F3 < 0. No parameters are tunable here; changing any constant requires a new pre-registration."""
    name, version = "spot_perp_carry", "1"
    PAIRS = {"BTC": "@142", "ETH": "@151", "HYPE": "@107"}
    ENTER_APR, EXIT_APR, NOTIONAL_USD = 0.05, 0.02, 110.0
    HOURS_PER_YEAR = 8760

    def __init__(self, info=None, force_eval: bool = False, **_):
        if info is None:
            from .universe import get_info
            info = get_info()
        self.info, self.force_eval = info, force_eval
        self.last_eval_day, self.active, self.signals = None, set(), {}
        self.armed_day = None            # UTC day on which this strategy first ran; its first decision waits for the NEXT 00:05

    # persisted in the audit log -------------------------------------------------------------------
    def get_state(self):
        return {"last_eval_day": self.last_eval_day, "active": sorted(self.active), "signals": self.signals,
                "armed_day": self.armed_day}

    def set_state(self, st):
        if st:
            self.last_eval_day, self.active, self.signals = st["last_eval_day"], set(st["active"]), st["signals"]
            self.armed_day = st.get("armed_day")

    # daily signal ---------------------------------------------------------------------------------
    def refresh(self, now: float):
        day = int(now // 86400)
        if self.armed_day is None:
            self.armed_day = day
        if self.last_eval_day == day:
            return
        if not self.force_eval:
            # pre-registration: decisions at 00:05 UTC. A mid-day start must NOT trade on that day's stale decision;
            # the first decision is the first 00:05 after the session started (armed_day itself never evaluates,
            # unless a resumed session already has a last_eval_day, in which case normal daily cadence applies).
            if now % 86400 < 300 or (self.last_eval_day is None and day <= self.armed_day):
                return
        end_ms = day * 86400 * 1000                        # only funding published before 00:00 UTC today
        sig, active = {}, set(self.active)
        for perp in self.PAIRS:
            rows = self.info.funding_history(perp, end_ms - 14 * 86400 * 1000, end_ms)
            rates = [float(r["fundingRate"]) for r in rows]
            if len(rates) < 0.9 * 14 * 24:                 # insufficient history -> never enter, exit if held
                sig[perp] = {"f14": None, "f3": None, "n": len(rates)}
                active.discard(perp)
                continue
            f14 = sum(rates) / len(rates) * self.HOURS_PER_YEAR
            f3 = sum(rates[-72:]) / len(rates[-72:]) * self.HOURS_PER_YEAR
            sig[perp] = {"f14": f14, "f3": f3, "n": len(rates)}
            if perp in active:
                if f14 < self.EXIT_APR or f3 < 0:
                    active.discard(perp)
            elif f14 >= self.ENTER_APR and f3 > 0:
                active.add(perp)
        sig["_meta"] = {"evaluated_at": now, "delay_after_0005_s": now % 86400 - 300}   # lateness is auditable
        self.active, self.signals, self.last_eval_day = active, sig, day

    # execution targets ----------------------------------------------------------------------------
    def target_notional(self, ts, books, state):
        pos, out = state["positions_usd"], {}
        for perp, spot in self.PAIRS.items():
            if perp not in books or spot not in books:
                continue
            spot_flat, perp_flat = abs(pos.get(spot, 0.0)) < 1.0, abs(pos.get(perp, 0.0)) < 1.0
            if perp in self.active and (spot_flat or perp_flat):          # enter (or complete a missing leg)
                ratio = mid_price(books[perp]) / mid_price(books[spot])   # equal units: perp notional = units * perp mid
                out[spot], out[perp] = self.NOTIONAL_USD, -self.NOTIONAL_USD * ratio
            elif perp not in self.active and not (spot_flat and perp_flat):   # exit
                out[spot], out[perp] = 0.0, 0.0
        return out                                                     # anything not returned keeps its position


REGISTRY = {"demo_plumbing": DemoPlumbing, "spot_perp_carry": SpotPerpCarry}
