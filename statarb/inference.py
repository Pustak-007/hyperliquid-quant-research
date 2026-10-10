"""Significance tools: stationary block bootstrap and circular-shift permutation tests.

Overlapping horizons and serially-correlated returns make naive t-stats far too optimistic, so
everything here resamples in blocks / shifts in time to preserve autocorrelation.
"""
import numpy as np

BARS_PER_YEAR = 24 * 365


def block_bootstrap_mean(x: np.ndarray, block: int, n: int = 2000, seed: int = 0):
    """Mean of x with a 95% CI from a circular block bootstrap. Returns (mean, lo, hi, p_two_sided_vs_0)."""
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    T = len(x)
    if T < 3 * block:
        return np.nan, np.nan, np.nan, np.nan
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(T / block))
    starts = rng.integers(0, T, size=(n, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % T
    means = x[idx.reshape(n, -1)[:, :T]].mean(1)
    centered = means - x.mean()
    p = (np.abs(centered) >= abs(x.mean())).mean()
    return x.mean(), *np.percentile(means, [2.5, 97.5]), p


def sharpe(net: np.ndarray) -> float:
    net = np.asarray(net, float)
    return net.mean() / net.std() * np.sqrt(BARS_PER_YEAR) if net.std() > 0 else np.nan


def circular_shift_null(weights: np.ndarray, ret: np.ndarray, lag: int = 1, n: int = 300,
                        min_shift: int = 24 * 14, seed: int = 0):
    """Null distribution of gross Sharpe: shift the weights circularly against returns by a random
    offset (>= min_shift bars). Keeps each series' autocorrelation and the weights' cross-section
    intact, but destroys any real timing relationship. Returns (observed, null_array, p_one_sided)."""
    rng = np.random.default_rng(seed)
    T = len(ret)
    r = np.nan_to_num(ret)

    def gross(w):
        pos = np.vstack([np.zeros((1 + lag, w.shape[1])), w[:-(1 + lag)]])
        return (pos * r).sum(1)

    obs = sharpe(gross(weights))
    nulls = np.array([sharpe(gross(np.roll(weights, int(rng.integers(min_shift, T - min_shift)), axis=0)))
                      for _ in range(n)])
    p = ((nulls >= obs).sum() + 1) / (n + 1)
    return obs, nulls, p
