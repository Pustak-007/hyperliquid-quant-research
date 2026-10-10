"""Vectorised cost-aware backtest for a weights panel (weights are fractions of equity)."""
import numpy as np
import pandas as pd

BARS_PER_YEAR = 24 * 365


def backtest(close: pd.DataFrame, funding: pd.DataFrame, weights: pd.DataFrame,
             lag: int = 1, fee_bps: float = 4.5, slip_bps: float = 2.0):
    """lag=0 trades at the signal bar's close (optimistic); lag=1 one bar later (default, conservative).
    Costs are charged per unit of traded notional. Positive funding => longs pay."""
    ret = close.pct_change()
    w = weights.shift(1 + lag).fillna(0.0)
    gross = (w * ret.fillna(0.0)).sum(1)
    fund = -(w * funding).sum(1)
    turnover = w.diff().abs().sum(1)
    cost = turnover * (fee_bps + slip_bps) / 1e4
    net = gross + fund - cost
    return pd.DataFrame({"gross": gross, "funding": fund, "cost": -cost, "net": net, "turnover": turnover})


def stats(res: pd.DataFrame) -> dict:
    net = res["net"]
    if len(net) < 2 or net.std() == 0:
        return {"sharpe": np.nan}
    eq = (1 + net).cumprod()
    return {
        "sharpe": net.mean() / net.std() * np.sqrt(BARS_PER_YEAR),
        "sharpe_gross": res["gross"].mean() / res["gross"].std() * np.sqrt(BARS_PER_YEAR),
        "ann_ret": net.mean() * BARS_PER_YEAR,
        "ann_vol": net.std() * np.sqrt(BARS_PER_YEAR),
        "max_dd": (eq / eq.cummax() - 1).min(),
        "turnover_per_day": res["turnover"].mean() * 24,
        "cost_ann": -res["cost"].mean() * BARS_PER_YEAR,
        "funding_ann": res["funding"].mean() * BARS_PER_YEAR,
    }
