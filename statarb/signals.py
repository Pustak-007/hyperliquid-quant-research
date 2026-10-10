"""Factor-residual reversion signal and dollar/factor-neutral portfolio construction.

At every bar t only data up to t is used. Factor loadings (PCA) are re-fit every `refit` bars on a
trailing window and then held fixed, so residuals between refits are genuinely out-of-sample.
"""
import numpy as np
import pandas as pd
from scipy.stats import rankdata


def _fit_factors(R: np.ndarray, k: int):
    """R: (L, n) returns window with no NaN. Returns V (n,k) PCA loadings on standardized returns,
    and betas B (n,k) of each asset's returns on the factor returns."""
    sd = R.std(0, ddof=1)
    sd[sd == 0] = 1.0
    Z = (R - R.mean(0)) / sd
    _, _, vt = np.linalg.svd(Z, full_matrices=False)
    V = vt[:k].T / sd[:, None]            # weights applied to raw returns
    F = R @ V                              # (L, k) factor returns
    X = np.column_stack([np.ones(len(F)), F])
    coef = np.linalg.lstsq(X, R, rcond=None)[0]   # (k+1, n)
    return V, coef[1:].T                   # B: (n, k)


def residual_returns(ret: pd.DataFrame, k: int = 3, window: int = 24 * 14, refit: int = 24, min_assets: int = 8):
    """Out-of-sample factor-residual returns, plus the loadings B in force at each bar."""
    R = ret.values
    T, n = R.shape
    resid = np.full((T, n), np.nan)
    Bs = np.zeros((T, n, k))
    V = B = valid = None
    for t in range(window, T):
        if (t - window) % refit == 0:
            win = R[t - window:t]
            valid = ~np.isnan(win).any(0)
            if valid.sum() >= max(min_assets, k + 2):
                V = np.zeros((n, k)); B = np.zeros((n, k))
                V[valid], B[valid] = _fit_factors(win[:, valid], k)
            else:
                V = None
        if V is None:
            continue
        r = R[t]
        ok = valid & ~np.isnan(r)
        f = np.nan_to_num(r) * ok @ V
        resid[t, ok] = r[ok] - B[ok] @ f
        Bs[t] = B
    return pd.DataFrame(resid, index=ret.index, columns=ret.columns), Bs


def target_weights(ret: pd.DataFrame, k=3, h=24, z0=0.5, rebal=12, gross=1.0, window=24 * 14, refit=24, zclip=3.0, weighting="z"):
    """Dollar- and factor-neutral weights from reversal of recent standardized residual returns."""
    resid, Bs = residual_returns(ret, k=k, window=window, refit=refit)
    e = resid.values
    sig = pd.DataFrame(e, index=ret.index, columns=ret.columns).rolling(window, min_periods=window // 2).std().values
    cum = pd.DataFrame(e, index=ret.index, columns=ret.columns).rolling(h, min_periods=h).sum().values
    z = cum / (sig * np.sqrt(h))
    T, n = z.shape
    W = np.zeros((T, n))
    cur = np.zeros(n)
    for t in range(T):
        if t % rebal == 0:
            zt = z[t]
            ok = ~np.isnan(zt)
            if ok.sum() >= max(8, k + 2):
                if weighting == "rank":     # outlier-robust: weights from cross-sectional ranks in [-1, 1]
                    rk = rankdata(zt[ok])
                    s = 2 * (rk - 1) / (len(rk) - 1) - 1
                else:
                    s = np.clip(zt[ok], -zclip, zclip)
                    s = np.sign(s) * np.maximum(np.abs(s) - z0, 0.0)
                w0 = -s                                    # short rich residuals, long cheap ones
                A = np.column_stack([np.ones(ok.sum()), Bs[t][ok]])   # neutralize dollar + factor exposure
                w0 = w0 - A @ np.linalg.lstsq(A, w0, rcond=None)[0]
                g = np.abs(w0).sum()
                cur = np.zeros(n)
                if g > 1e-9:
                    cur[ok] = w0 * (gross / g)
            else:
                cur = np.zeros(n)
        W[t] = cur
    return pd.DataFrame(W, index=ret.index, columns=ret.columns)


def weights_from_signal(sig: pd.DataFrame, Bs: np.ndarray, rebal: int = 24, gross: float = 1.0,
                        weighting: str = "rank", k: int = 3, min_assets: int = 8):
    """Generic: higher signal => long. Rank (or z) weights, dollar+factor neutral, rebalanced every `rebal` bars."""
    S = sig.values
    T, n = S.shape
    W = np.zeros((T, n))
    cur = np.zeros(n)
    for t in range(T):
        if t % rebal == 0:
            st = S[t]
            ok = ~np.isnan(st) & (np.abs(Bs[t]).sum(1) > 0)
            cur = np.zeros(n)
            if ok.sum() >= max(min_assets, k + 2):
                if weighting == "rank":
                    rk = rankdata(st[ok])
                    w0 = 2 * (rk - 1) / (len(rk) - 1) - 1
                else:
                    w0 = (st[ok] - st[ok].mean()) / (st[ok].std() + 1e-12)
                A = np.column_stack([np.ones(ok.sum()), Bs[t][ok]])
                w0 = w0 - A @ np.linalg.lstsq(A, w0, rcond=None)[0]
                g = np.abs(w0).sum()
                if g > 1e-9:
                    cur[ok] = w0 * (gross / g)
        W[t] = cur
    return pd.DataFrame(W, index=sig.index, columns=sig.columns)
