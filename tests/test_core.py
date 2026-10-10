import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from statarb.audit import AuditLog, verify
from statarb.fills import taker_fill
from statarb.shadow import ShadowEngine

BOOK = {"bids": [(99.0, 1.0), (98.0, 5.0)], "asks": [(101.0, 1.0), (102.0, 5.0)]}


class FillTests(unittest.TestCase):
    def test_buy_within_top_level(self):
        f = taker_fill(BOOK, +1, 50.5, fee_bps=4.5)
        self.assertAlmostEqual(f["vwap"], 101.0); self.assertAlmostEqual(f["slip_bps"], 100.0)  # (101-100)/100
        self.assertAlmostEqual(f["fee_usd"], 50.5 * 4.5e-4); self.assertFalse(f["partial"])

    def test_buy_walks_two_levels(self):
        f = taker_fill(BOOK, +1, 203.0)  # 101 for 1.0 + 102 for 102/102 = 1.0
        self.assertAlmostEqual(f["qty"], 2.0); self.assertAlmostEqual(f["vwap"], 203.0 / 2.0); self.assertFalse(f["partial"])

    def test_sell_slippage_is_positive_cost(self):
        f = taker_fill(BOOK, -1, 99.0)
        self.assertAlmostEqual(f["slip_bps"], 100.0)

    def test_partial_when_depth_exhausted(self):
        f = taker_fill(BOOK, +1, 10_000.0)
        self.assertTrue(f["partial"]); self.assertLess(f["filled_notional"], 10_000.0)

    def test_extra_slip_hurts(self):
        a, b = taker_fill(BOOK, +1, 50.0), taker_fill(BOOK, +1, 50.0, extra_slip_bps=5.0)
        self.assertAlmostEqual(b["slip_bps"] - a["slip_bps"], 5.0); self.assertGreater(b["vwap"], a["vwap"])


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.p = Path(tempfile.mkdtemp()) / "t.jsonl"

    def test_chain_ok_and_resumes(self):
        log = AuditLog(self.p); log.append("a", {"x": 1}); log.append("b", {"y": 2})
        AuditLog(self.p).append("c", {"z": 3})  # reopen and continue
        ok, n, _ = verify(self.p); self.assertTrue(ok); self.assertEqual(n, 3)

    def test_edit_detected(self):
        log = AuditLog(self.p); log.append("a", {"x": 1}); log.append("b", {"y": 2})
        lines = self.p.read_text().splitlines(); rec = json.loads(lines[0]); rec["data"]["x"] = 999
        lines[0] = json.dumps(rec, sort_keys=True, separators=(",", ":")); self.p.write_text("\n".join(lines) + "\n")
        self.assertFalse(verify(self.p)[0])

    def test_deletion_detected(self):
        log = AuditLog(self.p)
        for i in range(3): log.append("a", {"i": i})
        lines = self.p.read_text().splitlines(); self.p.write_text("\n".join([lines[0], lines[2]]) + "\n")
        self.assertFalse(verify(self.p)[0])


class Const:
    name, version = "const", "1"
    def __init__(self, t): self.t = t
    def target_notional(self, ts, books, state): return self.t


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.log = AuditLog(Path(tempfile.mkdtemp()) / "s.jsonl")

    def test_round_trip_loses_exactly_costs(self):
        eng = ShadowEngine(Const({"X": 50.0}), self.log, equity0=500.0, fee_bps=4.5, extra_slip_bps=0.0)
        eng.on_books({"X": BOOK})                      # buy $50 at ask 101
        eng.strategy = Const({"X": 0.0}); eng.on_books({"X": BOOK})  # sell back at bid 99
        # long ~0.495 units bought at 101, sold at 99 => lose spread (~2%) plus fees
        self.assertLess(eng.equity(), 500.0 - 0.9); self.assertAlmostEqual(eng.qty["X"], 0.0, places=9)
        self.assertGreater(eng.fees, 0)

    def test_position_clipped_and_gross_cap(self):
        eng = ShadowEngine(Const({"X": 10_000.0}), self.log, max_pos_usd=100.0, max_gross_usd=300.0)
        eng.on_books({"X": {"bids": [(99.0, 100.0)], "asks": [(101.0, 100.0)]}})
        self.assertAlmostEqual(eng.notionals({})["X"], 100.0, delta=1.0)

    def test_short_pays_negative_funding_sign(self):
        eng = ShadowEngine(Const({"X": -50.0}), self.log, extra_slip_bps=0.0)
        eng.on_books({"X": {"bids": [(99.0, 100.0)], "asks": [(101.0, 100.0)]}})
        before = eng.equity(); eng.accrue_funding({"X": 0.0001}, 1.0)   # positive funding: shorts RECEIVE
        self.assertGreater(eng.equity(), before)

    def test_log_is_intact_after_run(self):
        eng = ShadowEngine(Const({"X": 40.0}), self.log)
        eng.on_books({"X": BOOK}); eng.snapshot({"X": BOOK})
        self.assertTrue(verify(self.log.path)[0])


class FeeFnTests(unittest.TestCase):
    def test_spot_fee_used_for_spot_names(self):
        log = AuditLog(Path(tempfile.mkdtemp()) / "f.jsonl")
        eng = ShadowEngine(Const({"@1": 50.0, "X": 50.0}), log, extra_slip_bps=0.0,
                           fee_fn=lambda c: 7.0 if c.startswith("@") else 4.5)
        book = {"bids": [(99.0, 100.0)], "asks": [(101.0, 100.0)]}
        eng.on_books({"@1": book, "X": book})
        fills = {json.loads(l)["data"]["coin"]: json.loads(l)["data"] for l in log.path.read_text().splitlines() if '"kind":"fill"' in l}
        self.assertAlmostEqual(fills["@1"]["fee_usd"] / fills["@1"]["filled_notional"], 7e-4)
        self.assertAlmostEqual(fills["X"]["fee_usd"] / fills["X"]["filled_notional"], 4.5e-4)


class RestoreTests(unittest.TestCase):
    def test_restore_matches_live_state(self):
        book = {"bids": [(99.0, 100.0)], "asks": [(101.0, 100.0)]}
        log = AuditLog(Path(tempfile.mkdtemp()) / "r.jsonl")
        a = ShadowEngine(Const({"X": 40.0}), log); a.on_books({"X": book}); a.snapshot({"X": book})
        a.strategy = Const({"X": 80.0}); a.on_books({"X": book})        # fill AFTER the snapshot must be replayed too
        b = ShadowEngine(Const({}), AuditLog(log.path)); b.restore_from_log(log.path)
        self.assertAlmostEqual(b.qty["X"], a.qty["X"]); self.assertAlmostEqual(b.cash, a.cash); self.assertAlmostEqual(b.fees, a.fees)


class FakeInfo:
    def __init__(self, series): self.series = series            # {perp: hourly rate list (oldest first)}
    def funding_history(self, coin, start, end):
        return [{"fundingRate": str(r), "time": i} for i, r in enumerate(self.series[coin])]


def apr(x): return x / 8760


class CarryTests(unittest.TestCase):
    NOW = 20_000 * 86400 + 600.0      # 00:10 UTC

    def strat(self, **rates):
        from statarb.strategies import SpotPerpCarry
        base = {"BTC": [apr(0.08)] * 336, "ETH": [apr(0.08)] * 336, "HYPE": [apr(0.08)] * 336}
        base.update(rates)
        s = SpotPerpCarry(info=FakeInfo(base))
        s.armed_day = 19_999                        # as if the session had started the previous UTC day
        return s

    def test_enters_when_funding_high_and_recent_positive(self):
        s = self.strat(); s.refresh(self.NOW); self.assertEqual(s.active, {"BTC", "ETH", "HYPE"})

    def test_does_not_enter_below_threshold(self):
        s = self.strat(BTC=[apr(0.04)] * 336); s.refresh(self.NOW); self.assertNotIn("BTC", s.active)

    def test_no_entry_if_last_72h_not_positive(self):
        s = self.strat(ETH=[apr(0.12)] * 264 + [apr(-0.05)] * 72); s.refresh(self.NOW); self.assertNotIn("ETH", s.active)

    def test_hysteresis_holds_between_2_and_5(self):
        s = self.strat(); s.refresh(self.NOW)
        s.info = FakeInfo({c: [apr(0.03)] * 336 for c in ("BTC", "ETH", "HYPE")})
        s.refresh(self.NOW + 86400); self.assertEqual(s.active, {"BTC", "ETH", "HYPE"})   # held: 3% is above exit 2%

    def test_exit_below_2pct_and_on_negative_72h(self):
        s = self.strat(); s.refresh(self.NOW)
        s.info = FakeInfo({"BTC": [apr(0.01)] * 336, "ETH": [apr(0.10)] * 264 + [apr(-0.02)] * 72, "HYPE": [apr(0.08)] * 336})
        s.refresh(self.NOW + 86400); self.assertEqual(s.active, {"HYPE"})

    def test_not_before_0005_utc_and_once_per_day(self):
        s = self.strat(); s.refresh(20_000 * 86400 + 100.0); self.assertEqual(s.active, set())   # 00:01 -> too early
        s.refresh(self.NOW); first = set(s.active); s.info = FakeInfo({c: [0.0] * 336 for c in ("BTC", "ETH", "HYPE")})
        s.refresh(self.NOW + 3600); self.assertEqual(s.active, first)                            # same day: no re-eval

    def test_mid_day_start_does_not_trade_until_next_0005(self):
        s = self.strat(); s.armed_day = None        # a genuinely fresh session
        start = 20_000 * 86400 + 18 * 3600          # first run at 18:00 UTC (the bug: this used to trade immediately)
        s.refresh(start); s.refresh(start + 3600); self.assertEqual(s.active, set()); self.assertIsNone(s.last_eval_day)
        s.refresh(20_001 * 86400 + 100.0); self.assertEqual(s.active, set())          # next day 00:01: too early
        s.refresh(20_001 * 86400 + 300.0); self.assertEqual(s.active, {"BTC", "ETH", "HYPE"})       # next day 00:05: decides
        self.assertAlmostEqual(s.signals["_meta"]["delay_after_0005_s"], 0.0)

    def test_resumed_session_continues_daily_cadence(self):
        s = self.strat(); s.refresh(self.NOW)                                   # evaluated on day 20000
        st = s.get_state(); s2 = self.strat(); s2.set_state(st)
        s2.refresh(20_000 * 86400 + 50_000.0); self.assertEqual(s2.last_eval_day, 20_000)         # same day: no re-eval
        s2.refresh(20_001 * 86400 + 300.0); self.assertEqual(s2.last_eval_day, 20_001)            # next day: evaluates

    def test_insufficient_history_never_enters(self):
        s = self.strat(HYPE=[apr(0.2)] * 100); s.refresh(self.NOW); self.assertNotIn("HYPE", s.active)

    def test_targets_enter_once_then_stay_quiet_then_exit(self):
        s = self.strat(); s.refresh(self.NOW)
        bk = {"bids": [(99.0, 1e4)], "asks": [(101.0, 1e4)]}
        books = {c: bk for c in ("BTC", "ETH", "HYPE", "@142", "@151", "@107")}
        flat = {"positions_usd": {}}
        t = s.target_notional(0, books, flat)
        self.assertAlmostEqual(t["@142"], 110.0); self.assertAlmostEqual(t["BTC"], -110.0)       # equal units: ratio 1 here
        held = {"positions_usd": {"@142": 110.0, "BTC": -110.0, "@151": 110.0, "ETH": -110.0, "@107": 110.0, "HYPE": -110.0}}
        self.assertEqual(s.target_notional(0, books, held), {})                                  # no rebalancing while held
        s.active = {"HYPE"}
        t = s.target_notional(0, books, held); self.assertEqual(t["@142"], 0.0); self.assertEqual(t["BTC"], 0.0)  # exits

    def test_state_roundtrip(self):
        s = self.strat(); s.refresh(self.NOW); st = s.get_state()
        s2 = self.strat(); s2.set_state(st); self.assertEqual(s2.active, s.active); self.assertEqual(s2.last_eval_day, s.last_eval_day)


class MarginTests(unittest.TestCase):
    def test_liq_price_formula_is_self_consistent(self):
        from statarb.margin import liq_price_short
        E, L, mmr, q = 100.0, 2.0, 0.0125, 1.0
        P = liq_price_short(E, L, mmr); self.assertAlmostEqual(P, 148.148, places=2)
        # at P_liq: margin + pnl == maintenance requirement
        self.assertAlmostEqual(E * q / L + q * (E - P), mmr * q * P, places=9)

    def test_report_covers_only_perp_shorts(self):
        from statarb.margin import margin_report
        r = margin_report({"BTC": -0.001, "@142": 0.001, "ETH": 0.5}, {"BTC": 80000.0, "@142": 80000.0, "ETH": 2000.0},
                          {"BTC": 80000.0, "@142": 80000.0, "ETH": 2000.0}, {"BTC": 40.0, "ETH": 25.0})
        self.assertEqual(list(r), ["BTC"]); self.assertAlmostEqual(r["BTC"]["dist_to_liq"], 80000 * 1.5 / 1.0125 / 80000 - 1)
        self.assertAlmostEqual(r["BTC"]["margin_ratio"], 0.5)   # fresh position at 2x: margin = 50% of notional


class EntryPriceTests(unittest.TestCase):
    def eng(self): return ShadowEngine(Const({}), AuditLog(Path(tempfile.mkdtemp()) / "e.jsonl"))

    def test_average_reduce_flip_flat(self):
        e = self.eng()
        e._apply_fill("X", +1, 1.0, 100.0, 0); e._apply_fill("X", +1, 1.0, 110.0, 0)
        self.assertAlmostEqual(e.entry_px["X"], 105.0)                  # re-averaged
        e._apply_fill("X", -1, 0.5, 120.0, 0); self.assertAlmostEqual(e.entry_px["X"], 105.0)   # reduce: unchanged
        e._apply_fill("X", -1, 2.0, 130.0, 0); self.assertAlmostEqual(e.qty["X"], -0.5); self.assertAlmostEqual(e.entry_px["X"], 130.0)  # flip
        e._apply_fill("X", +1, 0.5, 125.0, 0); self.assertNotIn("X", e.entry_px); self.assertEqual(e.qty["X"], 0.0)  # flat

    def test_restore_rebuilds_entry_prices(self):
        book = {"bids": [(99.0, 100.0)], "asks": [(101.0, 100.0)]}
        log = AuditLog(Path(tempfile.mkdtemp()) / "m.jsonl")
        a = ShadowEngine(Const({"X": -50.0}), log); a.on_books({"X": book}); a.snapshot({"X": book})
        a.strategy = Const({"X": -90.0}); a.on_books({"X": book})
        b = ShadowEngine(Const({}), AuditLog(log.path)); b.restore_from_log(log.path)
        self.assertAlmostEqual(b.entry_px["X"], a.entry_px["X"])


class TearsheetTests(unittest.TestCase):
    def _log(self, daily_gain, days):
        import importlib.util, time
        spec = importlib.util.spec_from_file_location("tearsheet", Path(__file__).resolve().parents[1] / "scripts/tearsheet.py")
        ts = importlib.util.module_from_spec(spec); spec.loader.exec_module(ts)
        d = tempfile.mkdtemp(); log = AuditLog(Path(d) / "s.jsonl")
        t0 = 1_800_000_000.0 // 86400 * 86400
        recs = [("session_start", t0, {})]
        recs.append(("fill", t0 + 1, {"coin": "X", "filled_notional": 100.0, "slip_bps": 2.0}))
        for i in range(days * 4 + 1):
            e = 500.0 + daily_gain * i / 4
            recs.append(("equity", t0 + i * 21600, {"equity": e, "fees_paid": 0.1, "funding_paid": -daily_gain * i / 4 * 1.2}))
        for k, t, data in recs:
            log.append(k, data)
        lines = [json.loads(l) for l in Path(log.path).read_text().splitlines()]
        for r, (_, t, _) in zip(lines, recs):
            r["ts"] = t
        return ts, lines

    def test_metrics_and_bootstrap(self):
        ts, recs = self._log(0.10, 20)
        m = ts.compute(recs)
        self.assertAlmostEqual(m["days"], 20.0); self.assertAlmostEqual(m["equity_final"], 502.0)
        self.assertAlmostEqual(m["net_apr"], 2.0 / 500 * 365 / 20); self.assertEqual(m["max_drawdown"], 0.0)
        self.assertAlmostEqual(m["median_slip_bps"], 2.0); self.assertGreater(m["ci80"][0], 0)
        self.assertEqual(m["gaps"], [])
        self.assertIsNone(ts.block_bootstrap([0.1] * 5))

    def test_drawdown_and_gap(self):
        ts, recs = self._log(0.10, 3)
        recs[3]["data"]["equity"] = 495.0
        recs[-1]["ts"] += 7 * 3600
        m = ts.compute(recs)
        self.assertAlmostEqual(m["max_drawdown"], 5.0 / 500); self.assertEqual(len(m["gaps"]), 1)


if __name__ == "__main__":
    unittest.main(verbosity=1)
