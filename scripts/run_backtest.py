"""Grid-search the residual-reversion signal on a TRAIN split, then report the chosen config on the
untouched TEST split. Every config tried is appended to data/trials.jsonl (the trial count is what
you need to judge overfitting)."""
import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from statarb.backtest import backtest, stats  # noqa: E402
from statarb.data import load_panel  # noqa: E402
from statarb.signals import target_weights  # noqa: E402

TRIALS = Path(__file__).resolve().parents[1] / "data" / "trials.jsonl"
GRID = {"k": [1, 3], "h": [6, 24, 48], "z0": [0.0, 0.5], "rebal": [6, 24]}


def main():
    close, funding = load_panel("1h")
    ret = close.pct_change()
    print(f"panel: {close.shape[1]} coins, {len(close)} hourly bars, {close.index[0]} -> {close.index[-1]}")
    split = close.index[int(len(close) * 0.6)]
    print(f"train < {split} <= test\n")

    rows = []
    for k, h, z0, rebal in itertools.product(*GRID.values()):
        cfg = dict(k=k, h=h, z0=z0, rebal=rebal)
        W = target_weights(ret, **cfg)
        res = backtest(close, funding, W)
        tr, te = stats(res.loc[:split]), stats(res.loc[split:])
        rows.append((cfg, tr, te))
        with open(TRIALS, "a") as f:
            f.write(json.dumps({"t": time.time(), "cfg": cfg, "train_sharpe": tr["sharpe"], "test_sharpe": te["sharpe"]}) + "\n")
        print(f"{cfg}  train SR {tr['sharpe']:+.2f} (gross {tr['sharpe_gross']:+.2f})   test SR {te['sharpe']:+.2f}")

    best = max(rows, key=lambda r: np.nan_to_num(r[1]["sharpe"], nan=-9))
    print(f"\n{len(rows)} configs tried. Best on TRAIN: {best[0]}")
    for name, s in (("train", best[1]), ("TEST ", best[2])):
        print(f"  {name}: " + ", ".join(f"{k}={v:+.3f}" for k, v in s.items()))
    print("\nmedian TEST Sharpe across all configs:", np.nanmedian([r[2]["sharpe"] for r in rows]).round(2))


if __name__ == "__main__":
    main()
