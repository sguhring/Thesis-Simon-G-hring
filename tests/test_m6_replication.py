"""The M6 replication module: the pieces that can be checked without the competition files, and one
check against the organisers' leaderboard that runs only where the raw M6 files are present."""
import numpy as np
import pandas as pd
import pytest

from thesis.evaluate import m6_replication as m6
from thesis.paths import RAW_M6, load_config


def test_periods_are_twelve_four_week_windows():
    starts, ends = m6.periods(load_config())
    assert len(starts) == 12 and (ends - starts == pd.Timedelta(days=28)).all()
    assert starts[0] == pd.Timestamp("2022-03-04") and ends[-1] == pd.Timestamp("2023-02-03")
    assert (ends.dayofweek == 4).all()                                # every period ends on a Friday


def test_fold_and_symmetric_remove_the_direction():
    p = np.array([[0.4, 0.2, 0.1, 0.1, 0.2]])
    assert np.allclose(m6.fold(p), [[0.3, 0.15, 0.1]])
    s = m6.symmetric(p)
    assert np.allclose(s, s[:, ::-1]) and np.isclose(s.sum(), 1.0)
    assert np.allclose(m6.fold(s), m6.fold(p))                        # the spread is untouched


def test_vilar_rule_gives_probabilities_and_uses_only_the_past():
    rng = np.random.default_rng(0)
    days = pd.bdate_range("2020-01-01", periods=400)
    symbols = [f"S{i}" for i in range(8)] + ["E0", "E1", "VXX", "DRE"]
    prices = pd.DataFrame(np.exp(np.cumsum(rng.normal(0, 0.01, (len(days), len(symbols))), axis=0)), index=days, columns=symbols)
    prices["DRE"] = np.nan                                            # an asset without data stays uniform
    etfs, stocks = ["E0", "E1"], symbols[:8]
    starts = [days[300], days[350]]
    own, group = m6.vilar_parts(prices, etfs, stocks, starts)
    for part in (own, group):
        assert part.shape == (2, len(symbols), 5) and np.allclose(part.sum(axis=2), 1.0)
    assert np.allclose(own[:, symbols.index("DRE")], 0.2) and np.allclose(group[:, symbols.index("DRE")], 0.2)
    assert np.allclose(group[0, 0], group[0, 1])                      # stocks share their group's frequencies
    later = prices.copy()
    later.loc[days[351]:] *= 3.0                                      # change the future only
    own2, group2 = m6.vilar_parts(later, etfs, stocks, starts)
    assert np.allclose(own, own2) and np.allclose(group, group2)


def test_best_weight_recovers_the_mixing_weight():
    rng = np.random.default_rng(1)
    own, group = rng.dirichlet(np.ones(5), (3, 10)), rng.dirichlet(np.ones(5), (3, 10))
    assert m6.best_weight(own, group, 0.35 * own + 0.65 * group) == pytest.approx(0.35)


def test_rank_frequencies_are_probabilities_and_ignore_a_common_scale():
    setup = {"mu": np.zeros(100), "vxx_pool": np.array([0.0])}
    vol = np.linspace(0.005, 0.03, 100)
    a = m6.rank_frequencies(vol, setup, 20_000, np.random.default_rng(2))
    b = m6.rank_frequencies(2 * vol, setup, 20_000, np.random.default_rng(2))
    assert np.allclose(a.sum(axis=1), 1.0) and np.allclose(a.sum(axis=0), 20.0)
    assert np.allclose(a, b)                                          # doubling every volatility changes no rank
    assert a[98, 0] + a[98, 4] > a[0, 0] + a[0, 4]                    # the more volatile asset sits at the ends


def test_by_class_finds_the_class_that_was_handled_differently():
    cls = m6.adagaussmc_classes()
    assert [int((cls == c).sum()) for c in m6.ADA_CLASSES] == [50, 37, 9, 3, 1]
    setup = {"mu": np.zeros(100), "vxx_pool": np.array([0.0])}
    vol = np.random.default_rng(3).uniform(0.005, 0.03, 100)
    same = m6.rank_frequencies(vol, setup, 40_000, np.random.default_rng(4))
    shuffled = vol.copy()
    shuffled[cls == 2] = np.random.default_rng(5).permutation(vol[cls == 2])   # the equity funds swap volatilities
    other = m6.rank_frequencies(shuffled, setup, 40_000, np.random.default_rng(4))
    rebuild, team = np.stack([same, same]), np.stack([same, other])
    out = m6.by_class(rebuild, team, np.stack([vol, vol]), cls)
    assert "VXX" not in out["corr"].columns                           # a single asset has no class to compare within
    assert (out.loc[1] > 0.97).all()                                  # the same forecast: every class matches
    assert out.loc[2, ("corr", "equity funds")] < 0.8 and out.loc[2, ("rank", "equity funds")] < 0.8
    for kind in ("stocks", "bond funds"):                             # the untouched classes keep their ordering
        assert out.loc[2, ("rank", kind)] > 0.97


def test_calibration_curve_uses_the_organisers_bins():
    p = np.array([0.0, 0.05, 0.0500001, 0.2, 0.2000001, 1.0])
    c = m6.calibration_curve(p, np.array([0, 1, 0, 1, 0, 1]))
    assert list(c.index) == ["(0.00, 0.05]", "(0.05, 0.10]", "(0.15, 0.20]", "(0.20, 0.25]", "(0.95, 1.00]"]
    assert list(c["n"]) == [2, 1, 1, 1, 1] and c.loc["(0.00, 0.05]", "came_true"] == 0.5


def test_calibration_slope_is_one_when_calibrated_and_halves_when_twice_too_extreme():
    rng = np.random.default_rng(6)
    p = rng.dirichlet(np.full(5, 8.0), (12, 4000))                    # (periods, assets, 5) true probabilities
    cum = p.cumsum(axis=2)
    fifth = (rng.uniform(size=(12, 4000, 1)) > cum).sum(axis=2)
    o = np.eye(5)[fifth]
    assert m6.calibration_slope(p, o) == pytest.approx(1.0, abs=0.05)
    too_sure = 0.2 + 2 * (p - 0.2)                                    # every probability twice as far from 0.2
    assert m6.calibration_slope(too_sure, o) == pytest.approx(0.5, abs=0.03)
    assert np.isnan(m6.calibration_slope(np.full_like(p, 0.2), o))    # 0.2 everywhere has no slope
    lo, hi = m6.slope_interval(too_sure, o, 200, np.random.default_rng(7))
    assert lo < m6.calibration_slope(too_sure, o) < hi                # the interval is around the estimate
    assert 0.4 < lo and hi < 0.6                                      # and excludes a calibrated slope of 1


def test_leaderboard_teams_keeps_active_teams_with_every_submission():
    rows = []
    for team, labs, active in (("full", m6.EVALUATIONS, 1), ("late", m6.EVALUATIONS[3:], 1), ("out", m6.EVALUATIONS, 0)):
        for lab in labs:
            for sym in ("A", "B"):
                rows.append({"Team": team, "Evaluation": lab, "Symbol": sym, "IsActive": active, **{r: 0.2 for r in m6.RANKS}})
    rows.append({"Team": "full", "Evaluation": "Trial run", "Symbol": "A", "IsActive": 1, **{r: 0.2 for r in m6.RANKS}})
    out = m6.leaderboard_teams(pd.DataFrame(rows), ["B", "A"])
    assert list(out) == ["full"] and out["full"].shape == (12, 2, 5)


@pytest.mark.skipif(not (RAW_M6 / "ijf_submissions.csv").exists(), reason="the organisers' M6 files are not present")
def test_scoring_reproduces_the_published_leaderboard():
    cfg = load_config()
    starts, ends = m6.periods(cfg)
    official, submissions = m6.load_official()
    symbols = sorted(official.columns)
    targets = m6.realised(official, symbols, starts, ends)
    for team in cfg["m6"]["replication"]["teams"].values():
        ours = m6.score(m6.submitted(submissions, team["id"], symbols), targets)
        assert ours == pytest.approx(team["leaderboard_rps"], abs=5e-6)
    assert m6.score(np.full((12, 100, 5), 0.2), targets) == pytest.approx(0.16, abs=1e-9)


def test_shifted_input_pairs_yesterdays_return_with_todays_market():
    rng = np.random.default_rng(1)
    days = pd.bdate_range("2022-01-03", periods=30)
    raw = pd.DataFrame(rng.normal(0, 0.01, (30, 4)), index=days, columns=list("ABCD"))
    market = raw[["A", "B"]].mean(axis=1)
    lr = raw.sub(market, axis=0)                                      # the team's input: r_{i,t} - m_t
    moved = m6.shifted_input(lr, market, [2], 1)
    assert moved[["A", "B", "D"]].equals(lr[["A", "B", "D"]])         # the other assets are untouched
    assert np.isnan(moved["C"].iloc[0])
    assert np.allclose(moved["C"].iloc[1:], raw["C"].shift(1).iloc[1:] - market.iloc[1:])   # r_{i,t-1} - m_t
