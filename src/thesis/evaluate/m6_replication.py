"""M6 replicated (chapter 5): three published methods rebuilt and compared with what the teams submitted.

For Vilar, SebastianR and AdaGaussMC the forecasting rule is rebuilt from the team's published code
(read in `external/`, not copied; DECISIONS.md entry 6) and applied at the 12 submission dates with
data up to each date. A rebuild is compared with the team's submission in two ways: the correlation of
the 500 probabilities per period (did we compute the same forecast?) and the RPS of both against what
happened (does it perform the same?). The walk-through with every intermediate step is
`notebooks/m6_methods_tutorial.ipynb`; this module is what the manuscript's numbers come from.

Writes
    manuscript/tables/m6_leaderboard.md          the scoring code against the published leaderboard
    manuscript/tables/m6_replication.md          rebuild against submission, per method
    manuscript/tables/m6_replication_monthly.md  the same per submission (appendix)
    manuscript/tables/m6_adagaussmc_by_class.md  AdaGaussMC per submission and asset class (appendix)
    manuscript/tables/m6_adagaussmc_shift.md     AdaGaussMC submission 11 with the funds one trading day late
    manuscript/tables/m6_variance_level.md       what the RPS could not see
    manuscript/tables/m6_own_code.md             the teams' own code run for submission 12, if present
    manuscript/tables/m6_calibration.md          the organisers' Hypothesis 7 test, by group and for the three teams
    manuscript/tables/m6_calibration_curve.md    the calibration curve bin by bin (appendix)
    manuscript/figures/fig_m6_replication.*      per-period RPS and correlation
    manuscript/figures/fig_m6_calibration.*      the organisers' calibration curve, winners and the rest
    manuscript/figures/fig_m6_calibration_teams.*  the calibration slope team by team
    manuscript/_variables.yml (section m6)       the numbers quoted in the text

Run:  python -m thesis.evaluate.m6_replication      (about 16 minutes; once, five more for the shifted
      volatilities of submission 11, cached in data/processed)
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import yaml
from scipy.stats import spearmanr

from thesis.evaluate.scores import m6_quintile_targets, qlike, rps
from thesis.models.adavol import adavol
from thesis.paths import EXTERNAL, FIGURES, OUTPUTS, PROCESSED, RAW_M6, ROOT, TABLES, load_config

RANKS = ["Rank1", "Rank2", "Rank3", "Rank4", "Rank5"]
VARIABLES = ROOT / "manuscript" / "_variables.yml"
VILAR_DATA = EXTERNAL / "jmgvilar_M6competition" / "data"
ADA_REPO = EXTERNAL / "JdeVilmarest_m6-ijf"
OWN_CODE = OUTPUTS / "m6_original_code"          # written by notebooks/m6_original_code_month12.Rmd


# ---------- the competition: periods, outcomes, submissions ----------

def periods(cfg: dict) -> tuple[pd.DatetimeIndex, pd.DatetimeIndex]:
    """Start (the Friday before the period) and end date of the 12 four-week periods."""
    m6 = cfg["m6"]
    ends = pd.Timestamp(m6["first_period_end"]) + pd.to_timedelta(28 * np.arange(m6["n_periods"]), unit="D")
    return ends - pd.Timedelta(days=28), ends


def load_official() -> tuple[pd.DataFrame, pd.DataFrame]:
    prices = pd.read_csv(RAW_M6 / "assets_m6.csv", parse_dates=["date"])
    prices = prices.pivot(index="date", columns="symbol", values="price").sort_index().ffill()
    return prices, pd.read_csv(RAW_M6 / "ijf_submissions.csv")


def realised(prices: pd.DataFrame, order: list[str], starts, ends) -> list[np.ndarray]:
    """Per period the organisers' outcome matrix (assets, 5): the fifth each asset ended in."""
    px = prices[order]
    return [m6_quintile_targets((px.loc[s:e].iloc[-1] / px.loc[s:e].iloc[0] - 1).to_numpy()) for s, e in zip(starts, ends)]


EVALUATIONS = [f"{k} Submission" for k in ("1st", "2nd", "3rd", "4th", "5th", "6th", "7th", "8th", "9th", "10th", "11th", "12th")]


def submitted(submissions: pd.DataFrame, team_id: str, order: list[str]) -> np.ndarray:
    """(12, assets, 5): what the team handed in."""
    rows = submissions[submissions["Team"] == team_id]
    return np.array([rows[rows["Evaluation"] == lab].set_index("Symbol").loc[order, RANKS].to_numpy() for lab in EVALUATIONS])


def score(probs, targets) -> float:
    """Mean RPS over assets, then over periods, as the organisers compute it."""
    return float(np.mean([rps(p, t).mean() for p, t in zip(probs, targets)]))


def corr(a, b) -> float:
    return float(np.corrcoef(np.ravel(a), np.ravel(b))[0, 1])


def fold(p: np.ndarray) -> np.ndarray:
    """Remove the direction from quintile probabilities: average fifth 1 with 5 and 2 with 4."""
    return np.stack([(p[..., 0] + p[..., 4]) / 2, (p[..., 1] + p[..., 3]) / 2, p[..., 2]], axis=-1)


def symmetric(p: np.ndarray) -> np.ndarray:
    """The same forecast with its direction taken out, still five probabilities per asset."""
    return (p + p[..., ::-1]) / 2


def by_period(rebuild: np.ndarray, team: np.ndarray, targets: list[np.ndarray]) -> pd.DataFrame:
    rows = [{"rps_team": rps(team[i], targets[i]).mean(), "rps_rebuild": rps(rebuild[i], targets[i]).mean(),
             "corr": corr(rebuild[i], team[i]), "gap": np.abs(rebuild[i] - team[i]).mean()} for i in range(len(team))]
    return pd.DataFrame(rows, index=pd.Index(range(1, len(team) + 1), name="submission"))


# ---------- Vilar: quintile frequencies ----------

def load_vilar_prices(symbols: list[str]) -> pd.DataFrame:
    px = pd.read_csv(VILAR_DATA / "AdjClose.csv.gz", index_col=0, parse_dates=True, low_memory=False)
    return px.apply(pd.to_numeric, errors="coerce").rename(columns={"EG": "RE"})[symbols]   # Everest Re was RE in 2022


def asset_kinds(symbols: list[str]) -> tuple[list[str], list[str]]:
    universe = pd.read_csv(VILAR_DATA / "M6_Universe.csv").replace({"symbol": {"EG": "RE"}})
    kind = universe.set_index("symbol")["class"]
    return ([s for s in symbols if kind[s] == "ETF" and s != "VXX"],
            [s for s in symbols if kind[s] == "Stock" and s != "DRE"])


def _shares(block: pd.DataFrame) -> pd.DataFrame:
    """Share of days each asset spent in each fifth (rows 1..5); uniform without data."""
    return pd.DataFrame({s: np.full(5, 0.2) if block[s].notna().sum() == 0
                         else np.array([(block[s].dropna() == k).mean() for k in range(1, 6)]) for s in block.columns})


def vilar_parts(prices: pd.DataFrame, etfs: list[str], stocks: list[str], starts, lag: int = 20):
    """Per submission date the two ingredients of Vilar's rule, each (assets, 5): the asset's own
    quintile frequencies (0.2 last 100 days, 0.2 last 200, 0.6 whole history) and its group's
    (all ETFs or all stocks, last 1,000 days). Cell 9 of the team's notebook."""
    symbols = list(prices.columns)
    fifth = 1 + np.log(prices).diff(lag).dropna(how="all").apply(
        lambda day: pd.qcut(day, 5, duplicates="drop", labels=False), axis=1)
    own, group = [], []
    for start in starts:
        q = fifth.loc[:start]
        temporal = 0.2 * _shares(q.iloc[-5 * lag:]) + 0.2 * _shares(q.iloc[-10 * lag:]) + 0.6 * _shares(q.iloc[-400 * lag:])
        recent = _shares(q.iloc[-50 * lag:])
        by_type = pd.DataFrame({s: recent[etfs].mean(axis=1) if s in etfs else recent[stocks].mean(axis=1) if s in stocks
                                else recent["VXX"] if s == "VXX" else pd.Series(np.full(5, 0.2)) for s in symbols})
        own.append(temporal[symbols].to_numpy().T)
        group.append(by_type[symbols].to_numpy().T)
    return np.array(own), np.array(group)


def vilar_own_code_gap(rebuild: np.ndarray, symbols: list[str], starts) -> float:
    """Largest difference between the rebuild and the output of the team's own notebook (cells 2 to 9,
    executed from the clone, MIT licence) at the submission dates, which lie on the notebook's date grid."""
    import json
    import os
    import warnings
    repo = VILAR_DATA.parent
    cells = json.loads((repo / "code" / "m6paper.ipynb").read_text(encoding="utf-8"))["cells"]
    ns: dict = {"pd": pd, "np": np}
    cwd = os.getcwd()
    try:
        os.chdir(repo / "code")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            for i in (2, 3, 4, 5, 7, 8, 9):
                exec("".join(cells[i]["source"]), ns)
    finally:
        os.chdir(cwd)
    n = len(ns["lastd"]) // 3                                         # the notebook loops over temporal, type, mixed
    mixed = dict(zip(ns["lastd"][2 * n:], ns["resqg"][2 * n:]))
    theirs = [s if s != "RE" else "EG" for s in symbols]
    return float(max(np.abs(rebuild[i] - mixed[d][theirs].to_numpy().T).max() for i, d in enumerate(starts)))


def best_weight(own: np.ndarray, group: np.ndarray, team: np.ndarray) -> float:
    """Weight on the asset's own history that brings the rule closest to the submissions."""
    grid = np.round(np.arange(0.0, 1.0001, 0.05), 2)
    return float(grid[np.argmax([corr(w * own + (1 - w) * group, team) for w in grid])])


# ---------- SebastianR: bootstrap covariance, multivariate t, rank counting ----------

def rebuild_sebastianr(prices: pd.DataFrame, official: pd.DataFrame, starts, ends, spec: dict, rng) -> np.ndarray:
    """Steps 2 to 4 of the published code with the mean set to zero (its mean model is not rebuilt).

    The published code makes 10,000 trajectories, each from its own resample of the days; the config
    follows it (`resamples: 10000, draws_per_resample: 1`). Reusing a resample for several trajectories
    gives the same distribution and, as timed on 7 Dec 2026, saves no time."""
    symbols = list(prices.columns)
    returns = pd.DataFrame({s: np.log(prices[s].dropna()).diff() for s in symbols}).reindex(prices.index)
    returns = returns.where(returns.abs() < 0.4)                      # the code drops moves of 40 percent or more
    years, df, n_res, draws = spec["years"], spec["df"], spec["resamples"], spec["draws_per_resample"]
    out = []
    for start, end in zip(starts, ends):
        monday = start + pd.Timedelta(days=3)
        window = returns.loc[(returns.index > monday - pd.Timedelta(days=round(years * 365))) & (returns.index < monday)]
        window = window.dropna(how="all")
        alive = [s for s in symbols if window[s].iloc[-10:].abs().sum() > 0 and window[s].notna().sum() > 60]
        x = window[alive].to_numpy()
        seen = np.isfinite(x).astype(float)
        x = np.nan_to_num(x)
        days = len(official.loc[start:end]) - 1
        totals = np.empty((n_res * draws, len(alive)))
        for b in range(n_res):
            count = np.bincount(rng.integers(0, len(x), len(x)), minlength=len(x)).astype(float)
            xc, n, sx = x * count[:, None], (seen * count[:, None]).T @ seen, (x * count[:, None]).T @ seen
            cov = (xc.T @ x - sx * sx.T / np.maximum(n, 1)) / np.maximum(n - 1, 1)          # pairwise complete
            vals, vecs = np.linalg.eigh(cov)
            z = rng.standard_normal((draws, days, len(alive))) @ (vecs * np.sqrt(np.clip(vals, 1e-12, None))).T
            z /= np.sqrt(rng.chisquare(df, size=(draws, days)) / df)[:, :, None]            # multivariate t
            totals[b * draws:(b + 1) * draws] = z.sum(axis=1)
        place = np.minimum(totals.argsort(axis=1).argsort(axis=1) // 20, 4)                 # ranks 1-20 -> Rank1
        probs = np.full((len(symbols), 5), 0.2)                       # an asset without data stays uniform
        for a, s in enumerate(alive):
            probs[symbols.index(s)] = [(place[:, a] == k).mean() for k in range(5)]
        out.append(probs)
    return np.array(out)


# ---------- AdaGaussMC: AdaVol volatilities, independent Gaussians, rank counting ----------

def load_adagaussmc() -> tuple[pd.DataFrame, pd.DataFrame]:
    """The team's input (daily log returns minus the mean of the 50 stocks) and its volatility file."""
    lr = pd.read_csv(ADA_REPO / "data" / "logret_norm2.csv", index_col=0, parse_dates=True)
    sigma = pd.read_csv(ADA_REPO / "data" / "sigma_norm2_opt.csv", index_col=0, parse_dates=True)
    return lr, sigma


def table1_sigma(lr: pd.DataFrame) -> pd.DataFrame:
    """The published algorithm (WW Table 1, thesis module) on the team's input: no cut, order (1, 1)."""
    out = pd.DataFrame(np.nan, index=lr.index, columns=lr.columns)
    for c in lr.columns:
        ok = lr[c].notna() & (lr[c] != 0)
        out.loc[ok, c] = np.sqrt(adavol(lr.loc[ok, c].to_numpy()).sigma2[1:])
    return out


def _carry_forward(sigma: pd.DataFrame, x: np.ndarray) -> np.ndarray:
    """A volatility missing on a day with a return keeps the previous value (main.R, section 4)."""
    s = sigma.to_numpy().copy()
    for t in range(1, len(s)):
        m = np.isnan(s[t]) & ~np.isnan(x[t])
        s[t, m] = s[t - 1, m]
    return s


ADA_CLASSES = {1: "stocks", 2: "equity funds", 3: "bond funds", 4: "commodity funds", 5: "VXX"}


def adagaussmc_classes() -> np.ndarray:
    """The asset class of each of the 100 assets, by position in the team's files (keys of ADA_CLASSES)."""
    cls = np.ones(100, int)
    cls[list(range(50, 67)) + list(range(79, 99))] = 2
    cls[67:76] = 3
    cls[76:79] = 4
    cls[99] = 5
    return cls


def adagaussmc_setup(lr: pd.DataFrame) -> dict:
    """Class means of 4-week returns over 2015 to Dec 2020 and the VXX pool, as main.R builds them."""
    dates, x = lr.index, lr.to_numpy()
    cls = adagaussmc_classes()
    train = (dates >= "2015-01-01") & (dates < dates[dates.year >= 2021][0] - pd.Timedelta(days=28))
    end = dates.searchsorted(dates + pd.Timedelta(days=28), side="left")
    csum = np.vstack([np.zeros(100), np.nan_to_num(x).cumsum(0)])
    ccnt = np.vstack([np.zeros(100), (~np.isnan(x)).cumsum(0)])
    rows = np.arange(len(dates))
    fwd4 = np.where(ccnt[end] - ccnt[rows] > 0, csum[end] - csum[rows], x)
    pool = fwd4[train, 99]
    return {"mu": np.array([np.nanmean(fwd4[train][:, cls == cls[i]]) for i in range(100)]),
            "vxx_pool": pool[~np.isnan(pool)]}


def rank_frequencies(vol: np.ndarray, setup: dict, n: int, rng, batch: int = 20_000) -> np.ndarray:
    """Independent N(mu_class, 20 sigma^2) four-week returns, VXX from its own past; count the fifths."""
    counts = np.zeros((100, 5))
    for _ in range(n // batch):
        y = setup["mu"] + np.sqrt(20) * vol * rng.standard_normal((batch, 100))
        y[:, 99] = rng.choice(setup["vxx_pool"], batch)
        place = np.argsort(np.argsort(y, axis=1), axis=1) // 20
        counts += np.stack([(place == k).sum(0) for k in range(5)], axis=1)
    return counts / (n // batch * batch)


def rebuild_adagaussmc(lr: pd.DataFrame, sigma: pd.DataFrame, setup: dict, starts, n: int, rng) -> np.ndarray:
    vols = _carry_forward(sigma, lr.to_numpy())
    on_date = lr.index.searchsorted(starts, side="right") - 1
    return np.array([rank_frequencies(vols[r], setup, n, rng) for r in on_date])


# ---------- AdaGaussMC, one submission with some assets' returns a trading day out of step ----------

def shifted_input(lr: pd.DataFrame, market: pd.Series, assets: list[int], lag: int) -> pd.DataFrame:
    """The team's input with the returns of `assets` (column positions) paired with the market mean of
    `lag` trading days later: r_{i,t-lag} - m_t instead of r_{i,t} - m_t. `lr` holds r_{i,t} - m_t, so
    the shifted column is lr_{i,t-lag} + m_{t-lag} - m_t."""
    out = lr.copy()
    out.iloc[:, assets] = lr.iloc[:, assets].shift(lag).add(market.shift(lag) - market, axis=0)
    return out


def _team_notebook() -> dict:
    """The function cells of the team's AdaVol notebook, executed from the cloned file (no licence, so
    nothing is copied). Same loader as notebooks/adavol_m6_repo_check.py: two one-element assignments go
    through a slice and two NumPy 1 names are restored, none of which changes a number."""
    import json
    import warnings

    import scipy
    cells = json.loads((ADA_REPO / "Scripts" / "adavol.ipynb").read_text(encoding="utf-8"))["cells"]
    source = "\n\n".join("".join(c["source"]) for c in cells
                         if c["cell_type"] == "code" and "".join(c["source"]).lstrip().startswith(("def ", "# https")))
    for old, new in (("sigma2_hat[0] = gamma2_hat*", "sigma2_hat[:1] = gamma2_hat*"),
                     ("sigma2[t+1] = gamma2_hat*", "sigma2[t+1:t+2] = gamma2_hat*")):
        if source.count(old) != 1:
            raise RuntimeError("the team's notebook has changed; re-check _team_notebook")
        source = source.replace(old, new)
    if not hasattr(np, "alltrue"):
        np.alltrue = np.all
    if not hasattr(np, "NaN"):
        np.NaN = np.nan
    namespace = {"np": np, "sp": scipy}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        exec(source, namespace)
    return namespace


def _team_recipe(name: str, col: np.ndarray) -> tuple[str, np.ndarray]:
    """The team's volatility recipe for one asset, in decimal units as they ran it: returns of 4 sd or
    more (whole-file sd) and zero returns out, (p, q) in {1..5}^2 by the highest normality p-value of
    x_t / sigma_{t+1|t}, AdaVol with that order (DECISIONS.md entry 6, 25 Nov 2026)."""
    import warnings

    from scipy.stats import normaltest
    nb = _team_notebook()
    s = pd.Series(col)
    s[s.abs() >= 4 * s.std()] = np.nan
    keep = s.fillna(0).to_numpy() != 0
    x = s.to_numpy()[keep]
    best, fit = 0.0, None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for p in range(1, 6):
            for q in range(1, 6):
                try:
                    theta, _, _ = nb["adavol"](x, np.r_[np.full(p, 0.1), np.full(q, 0.9)], p=p, q=q, c_lambda=2)
                    sigma = nb["garch_sigma"](x, theta, p, q)
                    pvalue = normaltest(x / sigma).pvalue
                except Exception:                                      # the notebook skips failing orders the same way
                    continue
                if pvalue > best:
                    best, fit = pvalue, sigma
    out = np.full(len(s), np.nan)
    out[keep] = fit
    return name, out


def shifted_sigma(lr: pd.DataFrame, their_sigma: pd.DataFrame, shifted: pd.DataFrame, assets: list[int],
                  tag: str) -> pd.DataFrame:
    """The team's volatility file with the columns of `assets` recomputed by the team's recipe on the
    shifted input. The recipe takes about five minutes for 42 assets, so its output is cached in
    data/processed under `tag`. One unshifted asset is recomputed alongside and must give back the
    team's file: that is the check that the recipe run here is theirs."""
    cache = PROCESSED / f"m6_adagaussmc_sigma_{tag}.csv"
    names = [lr.columns[j] for j in assets]
    if cache.exists():
        new = pd.read_csv(cache, index_col=0, parse_dates=True)
    else:
        import os

        from joblib import Parallel, delayed
        control = lr.columns[0]
        jobs = [(n, shifted[n].to_numpy()) for n in names] + [("control", lr[control].to_numpy())]
        done = dict(Parallel(n_jobs=max(1, (os.cpu_count() or 2) - 1))(delayed(_team_recipe)(n, c) for n, c in jobs))
        gap = np.nanmax(np.abs(np.log(done.pop("control") / their_sigma[control].to_numpy())))
        if not gap < 1e-10:
            raise RuntimeError(f"the recipe no longer rebuilds the team's volatility file (|log ratio| {gap:.1e})")
        new = pd.DataFrame(done, index=lr.index)[names]
        new.to_csv(cache)
    out = their_sigma.copy()
    out[names] = new[names]
    return out


def by_class(rebuild: np.ndarray, team: np.ndarray, vol: np.ndarray, cls: np.ndarray) -> pd.DataFrame:
    """Where a mismatch sits. Per submission and asset class (VXX left out: one asset, drawn from its own
    past): `corr`, the correlation of the rebuilt with the submitted probabilities of that class, and
    `rank`, the rank correlation across the assets of the class between the submitted probability of
    an extreme fifth (lowest + highest) and the volatility the rebuild used (`vol`, (submissions, assets)).
    `rank` does not involve the rebuild's simulation: it asks only whether the submission is ordered by
    those volatilities. All assets are ranked together, so a class handled differently lowers `corr` in
    the other classes too, but leaves their `rank` intact."""
    out = {}
    for c, name in ADA_CLASSES.items():
        m = cls == c
        if m.sum() < 2:
            continue
        out[("corr", name)] = [corr(rebuild[i][m], team[i][m]) for i in range(len(team))]
        ok = [m & np.isfinite(vol[i]) for i in range(len(team))]
        out[("rank", name)] = [float(spearmanr(team[i][k, 0] + team[i][k, 4], vol[i][k]).statistic) for i, k in enumerate(ok)]
    return pd.DataFrame(out, index=pd.Index(range(1, len(team) + 1), name="submission"))


def variance_level(lr: pd.DataFrame, sigma: pd.DataFrame, starts, ends) -> dict:
    """20 sigma^2 at the submission date against the realised sum of squared daily returns, for the
    periods the team's data cover and the 99 assets with a volatility forecast."""
    dates, x = lr.index, lr.to_numpy()
    vols = _carry_forward(sigma, x)
    on_date = dates.searchsorted(starts, side="right") - 1
    fc, rv, n_periods = [], [], 0
    for s, e, r in zip(starts, ends, on_date):
        if e > dates[-1]:
            continue
        n_periods += 1
        ok = np.isfinite(vols[r]) & (np.arange(100) != 99)
        fc.append(20 * vols[r][ok] ** 2)
        rv.append(np.nansum(x[(dates > s) & (dates <= e)] ** 2, axis=0)[ok])
    fc, rv = np.concatenate(fc), np.concatenate(rv)
    return {"ratio": float(rv.mean() / fc.mean()), "too_low": float(np.mean(fc < rv)),
            "qlike": float(qlike(fc, rv).mean()), "periods": n_periods}


# ---------- the teams' own code, run for submission 12 (notebooks/m6_original_code_month12.Rmd) ----------

def own_code_results(submissions: pd.DataFrame, teams: dict) -> pd.DataFrame | None:
    files = {"adagaussmc": OWN_CODE / "adagaussmc_month12_from_their_code.csv",
             "sebastianr": OWN_CODE / "sebastianr_month12_from_his_code.csv"}
    rows = []
    for key, path in files.items():
        if not path.exists():
            continue
        code = pd.read_csv(path).replace({"ID": {"FB": "META"}}).set_index("ID")[RANKS]
        sub = submissions[(submissions["Team"] == teams[key]["id"]) & (submissions["Evaluation"] == "12th Submission")]
        sub = sub.set_index("Symbol")[RANKS]
        both = code.index.intersection(sub.index)
        a, b = code.loc[both].to_numpy(), sub.loc[both].to_numpy()
        rows.append({"key": key, "team": teams[key]["label"], "assets": len(both), "corr": corr(a, b),
                     "corr_folded": corr(fold(a), fold(b)), "gap": float(np.abs(a - b).mean())})
    return pd.DataFrame(rows).set_index("key") if rows else None


# ---------- Hypothesis 7: the organisers' calibration test (literature/m6_official/ijf_Hypothesis7.R) ----------

def leaderboard_teams(submissions: pd.DataFrame, order: list[str]) -> dict[str, np.ndarray]:
    """Every team of the leaderboard, team id -> (12, assets, 5): the active entries with all 12 submissions."""
    rows = submissions[(submissions["IsActive"] == 1) & submissions["Evaluation"].isin(EVALUATIONS)]
    n = rows.groupby("Team")["Evaluation"].nunique()
    return {team: np.array([g[g["Evaluation"] == lab].set_index("Symbol").loc[order, RANKS].to_numpy(float) for lab in EVALUATIONS])
            for team, g in rows.groupby("Team") if n[team] == len(EVALUATIONS)}


def calibration_curve(probs: np.ndarray, outcomes: np.ndarray, width: float = 0.05) -> pd.DataFrame:
    """The organisers' curve: stated probabilities in bins (a, a + width], zero in the first; per bin the
    mean stated probability, the share that came true and the count. All fifths, assets and periods pooled.
    `outcomes` is broadcast against `probs`, so several teams can share one outcome array."""
    p = np.asarray(probs, float)
    o = np.broadcast_to(outcomes, p.shape).ravel()
    p = p.ravel()
    n_bins = int(round(1 / width))
    b = np.clip(np.ceil(np.round(p / width, 9)).astype(int) - 1, 0, n_bins - 1)
    g = pd.DataFrame({"p": p, "o": o, "b": b}).groupby("b")
    out = pd.DataFrame({"stated": g["p"].mean(), "came_true": g["o"].mean(), "n": g.size()})
    out.index = pd.Index([f"({k * width:.2f}, {(k + 1) * width:.2f}]" for k in out.index], name="bin")
    return out


def calibration_slope(probs: np.ndarray, outcomes: np.ndarray) -> float:
    """One number for a calibration curve: the least-squares slope through (0.2, 0.2) of the outcome on the
    stated probability. 1: outcomes follow the stated probabilities one for one. Below 1: the probabilities
    are too far from 0.2 (overconfident). 0: they carry no information. NaN if every probability is 0.2."""
    x = np.asarray(probs, float) - 0.2
    y = np.broadcast_to(outcomes, x.shape) - 0.2
    den = float((x * x).sum())
    return float((x * y).sum() / den) if den > 0 else float("nan")


def slope_interval(probs: np.ndarray, outcomes: np.ndarray, n: int, rng, level: float = 0.90) -> tuple[float, float]:
    """Interval for `calibration_slope` from resampling the periods (first axis of both arrays) with
    replacement. The 100 assets of a period share one ranking, so the period is the unit that is drawn."""
    periods_ = len(probs)
    draws = [calibration_slope(probs[pick], outcomes[pick]) for pick in rng.integers(0, periods_, (n, periods_))]
    lo, hi = np.nanquantile(draws, [(1 - level) / 2, (1 + level) / 2])
    return float(lo), float(hi)


def _calibration_figures(curves: dict[str, pd.DataFrame], slopes: pd.Series, groups: dict[str, list[str]],
                         ours: dict[str, tuple[str, float, float]], width: float) -> None:
    from matplotlib import pyplot as plt

    from thesis.evaluate.style import AQUA, AXIS, BLUE, FIG_W, INK_2, MUTED, ORANGE, save, use_style
    use_style()
    colour = dict(zip(curves, (BLUE, ORANGE)))

    fig, (top, bottom) = plt.subplots(2, 1, figsize=(FIG_W, 4.6), sharex=True, gridspec_kw={"height_ratios": [3, 1.1]})
    top.plot([0, 1], [0, 1], color=AXIS, lw=0.8, ls="--")
    top.text(0.66, 0.70, "perfect calibration", color=MUTED, fontsize=7, rotation=33)
    for k, (name, c) in enumerate(curves.items()):
        top.plot(c["stated"], c["came_true"], color=colour[name], marker="o", ms=3.5, markeredgecolor="white",
                 markeredgewidth=0.6, label=f"{name} ({len(groups[name])} teams)")
        mid = (np.arange(len(c)) + 0.5) * width + (k - 0.5) * 0.4 * width
        bottom.bar(mid, c["n"], width=0.36 * width, color=colour[name])
    top.set_xlim(0, 1)
    top.set_ylim(0, 1)
    top.set_ylabel("relative frequency of the outcome")
    top.legend(loc="upper left")
    bottom.set_yscale("log")
    bottom.set_ylabel("probabilities\nin the bin")
    bottom.set_xlabel("stated probability")
    fig.tight_layout()
    save(fig, "fig_m6_calibration", FIGURES)

    jitter = np.random.default_rng(0)                                  # for the vertical scatter of the dots only
    fig, ax = plt.subplots(figsize=(FIG_W, 3.3))
    ax.axvline(1, color=AXIS, lw=0.8, ls="--")
    for row, name in enumerate(reversed(list(groups))):
        s = slopes[groups[name]].dropna()
        ax.scatter(s, row + jitter.uniform(-0.22, 0.22, len(s)), s=14, color=colour[name], alpha=0.75, edgecolors="white", linewidths=0.4)
    for k, (label, (tid, lo, hi)) in enumerate(ours.items()):
        y = 1.78 + 0.27 * k
        ax.plot([lo, hi], [y, y], color=AQUA, lw=1.6)
        ax.scatter(slopes[tid], y, s=22, color=AQUA, edgecolors="white", linewidths=0.6, zorder=3)
        ax.text(hi + 0.04, y, label, va="center", fontsize=7.5, color=INK_2)
    names = list(reversed(list(groups)))
    ax.set_yticks([0, 1, 1.78 + 0.27 * (len(ours) - 1) / 2])
    ax.set_yticklabels([f"{names[0]}\n({len(groups[names[0]])} teams)", f"{names[1]}\n({len(groups[names[1]])} teams)",
                        "the three rebuilt methods\n(90% interval)"])
    ax.set_ylim(-0.5, 1.78 + 0.27 * len(ours) + 0.1)
    ax.set_xlabel("slope of the team's calibration curve (1: calibrated, below 1: too extreme)")
    fig.tight_layout()
    save(fig, "fig_m6_calibration_teams", FIGURES)


# ---------- output ----------

def update_variables(section: str, values: dict) -> None:
    """Replace one section of manuscript/_variables.yml (numbers quoted in the text as {{< var ... >}})."""
    current = yaml.safe_load(VARIABLES.read_text(encoding="utf-8")) if VARIABLES.exists() else {}
    current = current or {}
    current[section] = values
    VARIABLES.write_text("# Generated by the pipeline; do not edit by hand.\n"
                         + yaml.safe_dump(current, sort_keys=True, allow_unicode=True), encoding="utf-8")


def _figure(monthly: dict[str, pd.DataFrame], labels: dict, published: dict) -> None:
    from matplotlib import pyplot as plt

    from thesis.evaluate.style import AQUA, BLUE, BLUE_RAMP, FIG_W, INK_2, MUTED, ORANGE, save, use_style
    use_style()
    fig, axes = plt.subplots(2, 3, figsize=(FIG_W, 3.9), sharex=True, sharey="row")
    months = np.arange(1, 13)
    for k, (key, m) in enumerate(monthly.items()):
        first = published[key]
        in_band = months >= first if first else np.zeros(12, bool)
        if first:
            for ax in axes[:, k]:
                ax.axvspan(first - 0.5, 12.5, color=AQUA, alpha=0.13, lw=0)
        axes[0, k].plot(months, m["rps_team"], color=ORANGE, marker="o", ms=3, lw=1.2, label="submitted")
        axes[0, k].plot(months, m["rps_rebuild"], color=BLUE, marker="o", ms=2.5, lw=1.2, label="rebuilt")
        axes[0, k].axhline(0.16, color=MUTED, lw=0.7, ls="--")
        axes[0, k].set_ylim(0.1475, 0.1635)
        axes[0, k].set_title(labels[key], loc="left", fontsize=9)
        axes[1, k].bar(months, m["corr"], width=0.62, color=[BLUE if b or not first else BLUE_RAMP[200] for b in in_band])
        axes[1, k].set_ylim(0.6, 1.0)
        axes[1, k].set_xticks(months)
        axes[1, k].tick_params(axis="x", labelsize=7)
        axes[1, k].set_xlabel("submission", color=INK_2)
    axes[0, 0].set_ylabel("RPS in the period")
    axes[1, 0].set_ylabel("correlation with\nthe submission")
    axes[0, 0].legend(frameon=False, fontsize=7, loc="lower left", ncols=2, borderaxespad=0.2)
    fig.tight_layout()
    save(fig, "fig_m6_replication", FIGURES)


def main() -> None:
    cfg = load_config()
    spec = cfg["m6"]["replication"]
    teams = spec["teams"]
    rng = np.random.default_rng(cfg["seed"])
    starts, ends = periods(cfg)
    official, submissions = load_official()
    symbols = sorted(official.columns)
    targets = realised(official, symbols, starts, ends)
    v: dict = {}                                                       # numbers for the text

    # 1. the leaderboard from the submissions
    lines = ["| team | published RPS | RPS recomputed from the submissions |", "|---|---|---|"]
    for key, t in teams.items():
        ours = score(submitted(submissions, t["id"], symbols), targets)
        if abs(ours - t["leaderboard_rps"]) > 5e-6:
            raise RuntimeError(f"the scoring code no longer reproduces the leaderboard for {t['label']}")
        lines.append(f"| {t['label']} | {t['leaderboard_rps']:.5f} | {ours:.5f} |")
    lines.append(f"| probability 0.2 for every quintile | 0.16000 | {score(np.full((12, 100, 5), 0.2), targets):.5f} |")
    (TABLES / "m6_leaderboard.md").write_text(
        "\n".join(lines) + "\n\n: The organisers' RPS recomputed from the teams' submissions. "
        "{#tbl-m6-leaderboard}\n", encoding="utf-8")

    # 2. the three rebuilds
    prices = load_vilar_prices(symbols)
    etfs, stocks = asset_kinds(symbols)
    team = {k: submitted(submissions, teams[k]["id"], symbols) for k in ("vilar", "sebastianr")}
    own, group = vilar_parts(prices, etfs, stocks, starts)
    rebuilds = {"vilar": 0.5 * own + 0.5 * group,
                "sebastianr": rebuild_sebastianr(prices, official, starts, ends, spec["sebastianr"], rng)}
    target_of = {"vilar": targets, "sebastianr": targets}

    lr, their_sigma = load_adagaussmc()
    ada_symbols = list(lr.columns)
    setup = adagaussmc_setup(lr)
    target_of["adagaussmc"] = realised(official, ada_symbols, starts, ends)
    team["adagaussmc"] = submitted(submissions, teams["adagaussmc"]["id"], ada_symbols)
    n_sims = spec["adagaussmc"]["n_sims"]
    rebuilds["adagaussmc"] = rebuild_adagaussmc(lr, their_sigma, setup, starts, n_sims, rng)
    paper_sigma = table1_sigma(lr)
    ada_table1 = rebuild_adagaussmc(lr, paper_sigma, setup, starts, n_sims, rng)

    monthly = {k: by_period(rebuilds[k], team[k], target_of[k]) for k in teams}
    published = {k: teams[k].get("published_from") for k in teams}     # first submission the code belongs to
    lines = ["| method | RPS, submitted | RPS, rebuilt | correlation, all 12 | correlation, published version | "
             "mean absolute difference |", "|---|---|---|---|---|---|"]
    for k, t in teams.items():
        m, first = monthly[k], published[k]
        sl = slice(first - 1, 12) if first else slice(0, 12)
        which = f"{corr(rebuilds[k][sl], team[k][sl]):.3f} (submissions {first} to 12)" if first and first < 12 \
            else f"{corr(rebuilds[k][sl], team[k][sl]):.3f} (submission 12)" if first else "not stated"
        lines.append(f"| {t['label']} | {score(team[k], target_of[k]):.5f} | {score(rebuilds[k], target_of[k]):.5f} | "
                     f"{corr(rebuilds[k], team[k]):.3f} | {which} | {np.abs(rebuilds[k] - team[k]).mean():.4f} |")
        v[k] = {"rps_team": f"{score(team[k], target_of[k]):.4f}", "rps_rebuild": f"{score(rebuilds[k], target_of[k]):.4f}",
                "corr_all": f"{corr(rebuilds[k], team[k]):.2f}",
                "corr_published": f"{corr(rebuilds[k][sl], team[k][sl]):.2f}",
                "corr_min": f"{m['corr'].min():.2f}", "corr_min_submission": int(m["corr"].idxmin()),
                "months_above_095": int((m["corr"] > 0.95).sum()),
                "rps_gap_max": f"{(m['rps_rebuild'] - m['rps_team']).abs().max():.4f}"}
    (TABLES / "m6_replication.md").write_text(
        "\n".join(lines) + "\n\n: Each rebuilt method against what the team submitted, 12 periods, 100 assets, "
        "five probabilities per asset. The published version is the range of submissions the released code "
        "belongs to: stated by SebastianR, the date of the data files for AdaGaussMC. {#tbl-m6-replication}\n",
        encoding="utf-8")

    head = "| submission | " + " | ".join(f"{teams[k]['label']}: correlation | RPS submitted | RPS rebuilt" for k in teams) + " |"
    lines = [head, "|---" * (1 + 3 * len(teams)) + "|"]
    for i in range(1, 13):
        lines.append(f"| {i} | " + " | ".join(
            f"{monthly[k].loc[i, 'corr']:.3f} | {monthly[k].loc[i, 'rps_team']:.4f} | {monthly[k].loc[i, 'rps_rebuild']:.4f}"
            for k in teams) + " |")
    (TABLES / "m6_replication_monthly.md").write_text(
        "\n".join(lines) + "\n\n: Rebuild against submission, period by period. {#tbl-m6-replication-monthly}\n",
        encoding="utf-8")
    _figure(monthly, {k: teams[k]["label"] for k in teams}, published)

    # AdaGaussMC by asset class: where the submission that is not reproduced differs
    cls = adagaussmc_classes()
    vol_on_date = _carry_forward(their_sigma, lr.to_numpy())[lr.index.searchsorted(starts, side="right") - 1]
    classes = by_class(rebuilds["adagaussmc"], team["adagaussmc"], vol_on_date, cls)
    kinds = list(classes["corr"].columns)
    code_of = {n: c for c, n in ADA_CLASSES.items()}
    ranked = [k for k in kinds if (cls == code_of[k]).sum() >= 5]      # three assets are too few to rank
    head = ("| submission | " + " | ".join(f"{k}: correlation" for k in kinds) + " | "
            + " | ".join(f"{k}: rank correlation" for k in ranked) + " |")
    lines = [head, "|---" * (1 + len(kinds) + len(ranked)) + "|"]
    for i in classes.index:
        lines.append(f"| {i} | " + " | ".join(f"{classes.loc[i, ('corr', k)]:.3f}" for k in kinds) + " | "
                     + " | ".join(f"{classes.loc[i, ('rank', k)]:.3f}" for k in ranked) + " |")
    sizes = ", ".join(f"{(cls == code_of[k]).sum()} {k}" for k in kinds)
    (TABLES / "m6_adagaussmc_by_class.md").write_text(
        "\n".join(lines) + f"\n\n: AdaGaussMC, rebuild against submission by asset class ({sizes}). Correlation: "
        "rebuilt against submitted probabilities of the class. Rank correlation: across the assets of the class, "
        "the submitted probability of the lowest or highest fifth against the volatility in the team's file. "
        "{#tbl-m6-adagaussmc-by-class}\n", encoding="utf-8")

    # AdaGaussMC: the submission that is not reproduced, with some funds' returns a trading day out of step
    shift = spec["adagaussmc"].get("shift")
    if shift:
        i = shift["submission"] - 1
        assets = list(range(shift["first_asset"] - 1, shift["last_asset"]))
        stocks = prices[ada_symbols[:50]]
        market = np.log(stocks / stocks.ffill().shift(1)).mean(axis=1).reindex(lr.index)
        moved = shifted_input(lr, market, assets, shift["lag_days"])
        tag = f"shift_s{shift['submission']}_a{shift['first_asset']}-{shift['last_asset']}_l{shift['lag_days']}"
        row = lr.index.searchsorted(starts[i], side="right") - 1
        vol_shift = _carry_forward(shifted_sigma(lr, their_sigma, moved, assets, tag), moved.to_numpy())[row]
        rng_s = np.random.default_rng([cfg["seed"], 11])               # its own stream: moves no other number
        p_shift = rank_frequencies(vol_shift, setup, n_sims, rng_s)
        t_i, o_i, r_i = team["adagaussmc"][i], target_of["adagaussmc"][i], rebuilds["adagaussmc"][i]
        factor = (vol_shift[assets] / vol_on_date[i][assets]) ** 2
        lines = ["| | all assets | " + " | ".join(kinds) + " | RPS |", "|---" * (3 + len(kinds)) + "|"]
        for label, p in (("the team's volatility file", r_i), ("funds' returns one trading day late", p_shift)):
            lines.append(f"| {label} | {corr(p, t_i):.3f} | "
                         + " | ".join(f"{corr(p[cls == code_of[k]], t_i[cls == code_of[k]]):.3f}" for k in kinds)
                         + f" | {rps(p, o_i).mean():.4f} |")
        lines.append("| " + " | ".join(["as submitted", ""] + [""] * len(kinds) + [f"{rps(t_i, o_i).mean():.4f}"]) + " |")
        (TABLES / "m6_adagaussmc_shift.md").write_text(
            "\n".join(lines) + f"\n\n: AdaGaussMC, submission {shift['submission']}: correlation of the rebuilt with the "
            f"submitted probabilities, with the team's volatility file and with the volatilities of assets "
            f"{shift['first_asset']} to {shift['last_asset']} ({ada_symbols[assets[0]]} to {ada_symbols[assets[-1]]}) "
            f"recomputed by the team's recipe on returns paired with the next trading day's market mean. "
            "{#tbl-m6-adagaussmc-shift}\n", encoding="utf-8")
        v["adagaussmc"]["shift"] = {
            "submission": int(shift["submission"]), "n_assets": len(assets),
            "first_symbol": ada_symbols[assets[0]], "last_symbol": ada_symbols[assets[-1]],
            "corr": f"{corr(p_shift, t_i):.2f}", "corr_file": f"{corr(r_i, t_i):.2f}",
            **{f"corr_{k.replace(' ', '_')}": f"{corr(p_shift[cls == code_of[k]], t_i[cls == code_of[k]]):.2f}" for k in kinds},
            "variance_factor_median": f"{np.median(factor):.1f}",
            "variance_factor_max": f"{factor.max():.0f}",
            "rps": f"{rps(p_shift, o_i).mean():.4f}", "rps_file": f"{rps(r_i, o_i).mean():.4f}",
            "rps_team": f"{rps(t_i, o_i).mean():.4f}"}

    # Vilar: the weight on the asset's own history that fits the early and the late submissions
    v["vilar"]["weight_1_9"] = f"{best_weight(own[:9], group[:9], team['vilar'][:9]):.2f}"
    v["vilar"]["weight_10_12"] = f"{best_weight(own[9:], group[9:], team['vilar'][9:]):.2f}"
    v["vilar"]["corr_1_9"] = f"{corr(rebuilds['vilar'][:9], team['vilar'][:9]):.3f}"
    v["vilar"]["corr_10_12"] = f"{corr(rebuilds['vilar'][9:], team['vilar'][9:]):.3f}"
    v["vilar"]["own_code_gap"] = f"{vilar_own_code_gap(rebuilds['vilar'], symbols, starts):.4f}"
    rps_year = {k: (score(team[k], target_of[k]), score(rebuilds[k], target_of[k])) for k in teams}
    v["all"] = {"rps_gap_year_max": f"{max(abs(a - b) for a, b in rps_year.values()):.4f}",
                "rps_gap_period_max": f"{max((m['rps_rebuild'] - m['rps_team']).abs().max() for m in monthly.values()):.3f}",
                "rps_team_spread": f"{max(a for a, _ in rps_year.values()) - min(a for a, _ in rps_year.values()):.4f}"}

    # SebastianR: how much direction the submissions carry, and what it was worth
    ts = team["sebastianr"]
    v["sebastianr"].update({
        "tilt": f"{np.abs(ts[..., 4] - ts[..., 0]).mean():.3f}",
        "direction_period_max": f"{max(abs(rps(symmetric(ts[i]), targets[i]).mean() - rps(ts[i], targets[i]).mean()) for i in range(12)):.3f}",
        "rps_without_direction": f"{score(symmetric(ts), targets):.4f}",
        "corr_folded_published": f"{corr(fold(rebuilds['sebastianr'][7:]), fold(ts[7:])):.2f}",
        "variance_factor": f"{spec['sebastianr']['df'] / (spec['sebastianr']['df'] - 2):.0f}",
        "df": int(spec["sebastianr"]["df"])})

    # 3. what the RPS could not see: the variance level inside the AdaGaussMC forecasts
    lvl = {"team": variance_level(lr, their_sigma, starts, ends), "paper": variance_level(lr, paper_sigma, starts, ends)}
    rps_paper = score(ada_table1, target_of["adagaussmc"])
    lines = ["| volatilities | RPS | realised / forecast variance | forecast below realised | QLIKE |", "|---|---|---|---|---|",
             f"| AdaGaussMC, as submitted | {score(team['adagaussmc'], target_of['adagaussmc']):.5f} | | | |",
             f"| the team's volatility file, rank counting | {score(rebuilds['adagaussmc'], target_of['adagaussmc']):.5f} | "
             f"{lvl['team']['ratio']:.2f} | {lvl['team']['too_low']:.0%} | {lvl['team']['qlike']:.3f} |",
             f"| AdaVol as published, same input | {rps_paper:.5f} | {lvl['paper']['ratio']:.2f} | "
             f"{lvl['paper']['too_low']:.0%} | {lvl['paper']['qlike']:.3f} |"]
    (TABLES / "m6_variance_level.md").write_text(
        "\n".join(lines) + f"\n\n: Two sets of AdaVol volatilities in M6: the RPS over the 12 periods, and the forecast "
        f"variance of the four-week return ($20\\sigma^2$ at the submission date) against the realised sum of squared "
        f"daily returns, periods 1 to {lvl['team']['periods']}, 99 assets. {{#tbl-m6-variance-level}}\n", encoding="utf-8")
    v["adagaussmc"].update({
        "rps_paper": f"{rps_paper:.4f}", "corr_paper": f"{corr(ada_table1, team['adagaussmc']):.2f}",
        "ratio_team": f"{lvl['team']['ratio']:.2f}", "ratio_paper": f"{lvl['paper']['ratio']:.2f}",
        "too_low_team": f"{100 * lvl['team']['too_low']:.0f}", "too_low_paper": f"{100 * lvl['paper']['too_low']:.0f}",
        "level_periods": lvl["team"]["periods"],
        "stock_corr_raw": f"{_mean_stock_corr(prices[ada_symbols[:50]]):.2f}",
        "stock_corr_demeaned": f"{_mean_stock_corr(None, lr.iloc[:, :50]):.2f}"})
    worst = int(monthly["adagaussmc"]["corr"].idxmin())                # the submission that is not reproduced
    others = classes.drop(index=worst)
    v["adagaussmc"]["by_class"] = {
        **{f"corr_{k.replace(' ', '_')}": f"{classes.loc[worst, ('corr', k)]:.2f}" for k in kinds},
        **{f"corr_{k.replace(' ', '_')}_other_min": f"{others[('corr', k)].min():.2f}" for k in kinds},
        **{f"rank_{k.replace(' ', '_')}": f"{classes.loc[worst, ('rank', k)]:.2f}" for k in ranked},
        **{f"rank_{k.replace(' ', '_')}_other_min": f"{others[('rank', k)].min():.2f}" for k in ranked}}

    # 4. the teams' own code for submission 12, if the R Markdown file has been run
    own_code = own_code_results(submissions, teams)
    if own_code is not None:
        lines = ["| team | assets | correlation with the submission | with the direction removed | mean absolute difference |",
                 "|---|---|---|---|---|"]
        for key, r in own_code.iterrows():
            lines.append(f"| {r['team']} | {r['assets']} | {r['corr']:.3f} | {r['corr_folded']:.3f} | {r['gap']:.4f} |")
            v[key].update({"own_code_corr": f"{r['corr']:.3f}", "own_code_corr_folded": f"{r['corr_folded']:.3f}",
                           "own_code_assets": int(r["assets"])})
        (TABLES / "m6_own_code.md").write_text(
            "\n".join(lines) + "\n\n: The teams' published R code run for the 12th submission and compared with what "
            "they submitted. {#tbl-m6-own-code}\n", encoding="utf-8")

    # 5. Hypothesis 7: the organisers' calibration curve, reproduced for their sample and for the teams they left out
    h7 = spec["hypothesis7"]
    rng7 = np.random.default_rng([cfg["seed"], 7])                     # its own stream: this section moves no other number
    everyone = leaderboard_teams(submissions, symbols)
    outcome = np.array(targets)                                        # (12, 100, 5)
    board = pd.Series({t: score(p, targets) for t, p in everyone.items()}).sort_values()
    bench, tol = score(np.full((12, 100, 5), 0.2), targets), 1e-9
    groups = {"beat the benchmark": [t for t in board.index if board[t] < bench - tol],
              "worse than the benchmark": [t for t in board.index if board[t] > bench + tol]}
    n_flat = len(board) - sum(len(g) for g in groups.values())
    pooled = {name: np.array([everyone[t] for t in ids]).transpose(1, 0, 2, 3) for name, ids in groups.items()}   # (12, teams, 100, 5)
    curves = {name: calibration_curve(p, outcome[:, None], h7["bin_width"]) for name, p in pooled.items()}
    slopes = pd.Series({t: calibration_slope(p, outcome) for t, p in everyone.items()})
    ours = {}
    lines = ["| | teams | calibration slope | 90% interval | mean distance from 0.2 | probabilities above 0.35 |", "|---|---|---|---|---|---|"]
    v["h7"] = {"n_teams": len(board), "n_flat": n_flat}
    for key, (name, ids) in zip(("winners", "losers"), groups.items()):
        p = pooled[name]
        lo, hi = slope_interval(p, outcome[:, None], h7["n_resamples"], rng7)
        moved = p[np.abs(p - 0.2) > 1e-9]                              # probabilities that are not exactly 0.2
        team_slopes = slopes[ids]
        lines.append(f"| {name} | {len(ids)} | {calibration_slope(p, outcome[:, None]):.2f} | {lo:.2f} to {hi:.2f} | "
                     f"{np.abs(p - 0.2).mean():.3f} | {np.mean(moved > 0.35):.1%} |")
        c = curves[name]
        v["h7"][key] = {
            "n": len(ids), "slope": f"{calibration_slope(p, outcome[:, None]):.2f}", "slope_lo": f"{lo:.2f}", "slope_hi": f"{hi:.2f}",
            "distance": f"{np.abs(p - 0.2).mean():.3f}", "share_010_030": f"{100 * np.mean((moved > 0.10) & (moved <= 0.30)):.0f}",
            "share_above_035": f"{100 * np.mean(moved > 0.35):.1f}", "share_above_050": f"{100 * np.mean(moved > 0.50):.1f}",
            "median_team_slope": f"{team_slopes.median():.2f}", "teams_below_1": int((team_slopes < 1).sum()),
            "max_team_slope": f"{team_slopes.max():.2f}",
            "low_stated": f"{c['stated'].iloc[0]:.2f}", "low_came_true": f"{c['came_true'].iloc[0]:.2f}",
            "stated_030_035": f"{c.loc['(0.30, 0.35]', 'stated']:.2f}", "came_true_030_035": f"{c.loc['(0.30, 0.35]', 'came_true']:.2f}",
            "stated_045_050": f"{c.loc['(0.45, 0.50]', 'stated']:.2f}", "came_true_045_050": f"{c.loc['(0.45, 0.50]', 'came_true']:.2f}",
            "high_stated": f"{c['stated'].iloc[-1]:.2f}", "high_came_true": f"{c['came_true'].iloc[-1]:.2f}"}
    for key, t in teams.items():
        p = everyone[t["id"]]
        lo, hi = slope_interval(p, outcome, h7["n_resamples"], rng7)
        place = int((board < board[t["id"]] - tol).sum()) + 1
        ours[t["label"]] = (t["id"], lo, hi)
        lines.append(f"| {t['label']} (place {place}) | 1 | {slopes[t['id']]:.2f} | {lo:.2f} to {hi:.2f} | "
                     f"{np.abs(p - 0.2).mean():.3f} | {np.mean(p[np.abs(p - 0.2) > 1e-9] > 0.35):.1%} |")
        v[key].update({"place": place, "slope": f"{slopes[t['id']]:.2f}", "slope_lo": f"{lo:.2f}", "slope_hi": f"{hi:.2f}"})
    (TABLES / "m6_calibration.md").write_text(
        "\n".join(lines) + f"\n\n: The organisers' test of Hypothesis 7 by group, and for the three rebuilt methods. "
        f"The slope is that of the realised frequency on the stated probability, both measured from 0.2: 1 is calibrated, "
        f"below 1 the probabilities are too extreme. Intervals from resampling the 12 periods. The share above 0.35 is "
        f"among the probabilities that are not exactly 0.2; {n_flat} further teams submitted 0.2 throughout. "
        "{#tbl-m6-calibration}\n", encoding="utf-8")
    names = list(curves)
    lines = ["| stated probability | " + " | ".join(f"{n}: stated | came true | count" for n in names) + " |", "|---" * (1 + 3 * len(names)) + "|"]
    for b in curves[names[0]].index.union(curves[names[1]].index):
        cell = lambda c: f"{c.loc[b, 'stated']:.3f} | {c.loc[b, 'came_true']:.3f} | {int(c.loc[b, 'n']):,}" if b in c.index else " | | "
        lines.append(f"| {b} | " + " | ".join(cell(curves[n]) for n in names) + " |")
    (TABLES / "m6_calibration_curve.md").write_text(
        "\n".join(lines) + "\n\n: The calibration curve of @fig-m6-calibration bin by bin: mean stated probability, share "
        "that came true and number of probabilities, all five fifths, 100 assets and 12 periods pooled. "
        "{#tbl-m6-calibration-curve}\n", encoding="utf-8")
    _calibration_figures(curves, slopes, groups, ours, h7["bin_width"])

    # a common factor on every volatility: the AdaGaussMC forecast for the last submission, as it is and doubled
    f = h7["scale_factor"]
    vol12 = vol_on_date[-1]
    as_is = rank_frequencies(vol12, setup, h7["n_sims"], np.random.default_rng([cfg["seed"], 8]))
    scaled = rank_frequencies(f * vol12, {"mu": setup["mu"], "vxx_pool": f * setup["vxx_pool"]}, h7["n_sims"],
                              np.random.default_rng([cfg["seed"], 8]))
    last = target_of["adagaussmc"][-1]
    v["h7"]["scale"] = {"factor": f"{f:g}", "variance_factor": f"{f * f:g}", "max_change": f"{np.abs(as_is - scaled).max():.3f}",
                        "mean_change": f"{np.abs(as_is - scaled).mean():.4f}",
                        "rps_as_is": f"{rps(as_is, last).mean():.4f}", "rps_scaled": f"{rps(scaled, last).mean():.4f}"}

    update_variables("m6", v)
    for name in ("m6_leaderboard", "m6_replication", "m6_variance_level", "m6_adagaussmc_by_class", "m6_adagaussmc_shift",
                 "m6_calibration"):
        print((TABLES / f"{name}.md").read_text(encoding="utf-8"))


def _mean_stock_corr(prices: pd.DataFrame | None, returns: pd.DataFrame | None = None) -> float:
    """Average pairwise correlation of daily returns of the 50 stocks, 2015 to 2021."""
    r = np.log(prices).diff() if returns is None else returns
    c = r.loc["2015":"2021"].corr().to_numpy()
    return float(c[~np.eye(len(c), dtype=bool)].mean())


if __name__ == "__main__":
    main()
