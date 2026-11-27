"""The variance-ratio test of decision 17 and its helpers."""
import numpy as np
import pandas as pd
import pytest

from thesis.evaluate.scores import mean_test
from thesis.evaluate.volare_results import (add_ratios, ceilings, coverage_test, outside_window,
                                            variance_ratio)


def _panel(scale: float, n_days: int = 400, n_stocks: int = 8, seed: int = 0) -> pd.DataFrame:
    """Returns with variance 1e-4; the forecast states `scale` times that, the realised variance is
    the true one times a mean-one noise."""
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2019-01-01", periods=n_days)
    rows = []
    for s in range(n_stocks):
        true = 1e-4
        rows.append(pd.DataFrame({
            "symbol": f"S{s}", "origin": days, "horizon": 1, "model": "m",
            "var": scale * true, "rv_h": true * rng.chisquare(10, n_days) / 10,
            "ret_h": rng.normal(0.0, np.sqrt(true), n_days)}))
    d = pd.concat(rows, ignore_index=True)
    half = 1.959964 * np.sqrt(d["var"])
    d["cov95"] = ((d["ret_h"] >= -half) & (d["ret_h"] <= half)).astype(float)
    return add_ratios(d)


def test_mean_test_without_lags_is_the_plain_t_test():
    x = np.random.default_rng(1).normal(0.3, 1.0, 500)
    r = mean_test(x, 0, null=0.0)
    se = x.std(ddof=0) / np.sqrt(len(x))
    assert r["mean"] == pytest.approx(x.mean()) and r["se"] == pytest.approx(se)
    assert r["stat"] == pytest.approx(x.mean() / se)
    assert r["lo"] < r["mean"] < r["hi"]
    assert mean_test(x, 0, null=x.mean())["stat"] == pytest.approx(0.0, abs=1e-12)


def test_mean_test_widens_for_a_persistent_series():
    rng = np.random.default_rng(2)
    e = rng.normal(size=3000)
    x = np.empty_like(e)
    x[0] = e[0]
    for t in range(1, len(e)):
        x[t] = 0.8 * x[t - 1] + e[t]
    assert mean_test(x, 20)["se"] > 2.0 * mean_test(x, 0)["se"]


def test_variance_ratio_is_one_for_a_correct_forecast_and_two_for_half_the_variance():
    right = variance_ratio(_panel(1.0), lags=5).iloc[0]
    assert right["ratio"] == pytest.approx(1.0, abs=0.03) and abs(right["t"]) < 2.5
    assert right["z2"] == pytest.approx(1.0, abs=0.08)
    half = variance_ratio(_panel(0.5), lags=5).iloc[0]
    assert half["ratio"] == pytest.approx(2.0, abs=0.06) and half["t"] > 10
    assert half["lo"] > 1.0 and half["stocks_above"] == half["n_stocks"] == 8
    assert half["ratio_of_means"] == pytest.approx(2.0, abs=0.06)
    wide = variance_ratio(_panel(2.0), lags=5).iloc[0]
    assert wide["ratio"] == pytest.approx(0.5, abs=0.02) and wide["t"] < -10 and wide["stocks_above"] == 0


def test_coverage_test_flags_an_interval_that_is_too_narrow():
    ok = coverage_test(_panel(1.0), [0.95], lags=5).iloc[0]
    assert ok["coverage"] == pytest.approx(0.95, abs=0.012) and abs(ok["t"]) < 2.5
    narrow = coverage_test(_panel(0.5), [0.95], lags=5).iloc[0]
    assert narrow["error_pp"] < -8 and narrow["t"] < -10      # half the variance: about 83 percent


def test_outside_window_also_drops_the_origins_whose_forecast_reaches_into_it():
    days = pd.Series(pd.bdate_range("2020-01-01", periods=60))
    start, end = days[30], days[39]
    keep1 = outside_window(days, start, end, 1)
    assert list(days[~keep1]) == list(days[29:40])
    keep20 = outside_window(days, start, end, 20)
    assert list(days[~keep20]) == list(days[10:40])
    assert outside_window(days, "2019-01-01", "2019-02-01", 20).all()


def test_ceilings_are_annualised_volatility_in_percent():
    d = _panel(1.0, n_days=100)
    d.loc[d["origin"] >= d["origin"].iloc[50], "var"] = 4e-4
    c = ceilings(d, d["origin"].iloc[50], d["origin"].iloc[99]).iloc[0]
    assert c["pre_max"] == pytest.approx(np.sqrt(252 * 1e-4) * 100)
    assert c["max"] == pytest.approx(2 * c["pre_max"]) and c["q99"] == pytest.approx(c["max"])
