"""The variance model inside SebastianR's M6 method (team 7cb34dbb, 3rd in the forecasting track).

What the team did (`external/sebrad_M6/generate_rank_probabilities.r`, checked against its submissions
in `notebooks/sebrad_m6_check.py`, DECISIONS.md entry 6): the sample covariance of daily log returns
over the last three years is used, unscaled, as the scale matrix of a multivariate t with 4 degrees of
freedom; daily returns are drawn from it independently over the days of the period and summed.

For one stock that is a complete variance forecast:

    s2      = sample variance of the daily log returns over the last `years` calendar years
    daily   r = s * T,  T ~ t(df)             so  Var(r) = s2 * df / (df - 2)   (= 2 * s2 at df = 4)
    h days  the sum of h independent such draws,  var = h * s2 * df / (df - 2)

A common scale factor cannot change ranks, so the doubling is invisible to the M6 score. Here the
realised variance is observed, so it can be tested. Two rows are written from the same estimate:

    sebrad         as published: the t is not rescaled, the forecast variance is df / (df - 2) * s2
    sebrad_scaled  the same shape rescaled so that its variance equals s2

The gap between the two rows is the doubling alone. Quantiles of the sum of h t(df) draws have no
closed form for h > 1; they are the same for every stock and day up to the scale s, so they are
simulated once per horizon (`n_sims` draws, mirrored so the quantiles are exactly symmetric).

Departures from the team's code, both stated in entry 15: the mean is zero (the team's mean model
is not rebuilt; its forecasts carry almost no direction), and the covariance is not re-estimated on
a bootstrap sample of the days for every simulation (that adds parameter uncertainty to the
quantiles and leaves the variance forecast unchanged).
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd
from scipy import stats

from thesis.models.base import forecast_rows, window_mask


@lru_cache(maxsize=None)
def sum_t_quantiles(h: int, df: float, levels: tuple[float, ...], n_sims: int, seed: int) -> np.ndarray:
    """Quantiles of the sum of h independent standard t(df) draws (scale one, not variance one)."""
    if h == 1:
        return stats.t.ppf(levels, df)
    draws = np.random.default_rng(seed + h).standard_t(df, size=(n_sims, h)).sum(axis=1)
    return np.quantile(np.concatenate([draws, -draws]), levels)


def sample_variance(stock: pd.DataFrame, years: float, min_obs: int, max_abs_return: float) -> np.ndarray:
    """Sample variance of the daily returns over the last `years` calendar years up to and including
    each day. Moves of `max_abs_return` or more are dropped, as in the team's code."""
    r = stock.set_index("date")["ret"]
    r = r.where(r.abs() < max_abs_return)
    return r.rolling(f"{round(years * 365)}D", min_periods=min_obs).var().to_numpy()


def fit_predict(stock: pd.DataFrame, windows, horizons, cfg: dict) -> pd.DataFrame:
    spec = cfg["models"]["sebrad"]
    levels = cfg["evaluation"]["quantiles"]
    df = float(spec["df"])
    g = stock.sort_values("date").reset_index(drop=True)
    s2 = sample_variance(g, spec["years"], spec["min_obs"], spec["max_abs_return"])
    sym = g["symbol"].iloc[0]
    inflate = df / (df - 2)                      # variance of a t(df) with unit scale
    out = []
    for fit_origin, until in windows:
        m = window_mask(g["date"], fit_origin, until)
        if not m.any():
            continue
        for h in horizons:
            c = sum_t_quantiles(h, df, tuple(levels), int(spec["n_sims"]), int(cfg.get("seed", 0)))
            s = np.sqrt(s2[m])
            for model, k in (("sebrad", 1.0), ("sebrad_scaled", 1.0 / inflate)):
                out.append(forecast_rows(sym, g["date"][m], h, model, h * s2[m] * inflate * k, levels,
                                         quantiles=np.sqrt(k) * s[:, None] * c[None, :],
                                         fit_origin=fit_origin))
    return pd.concat(out, ignore_index=True)
