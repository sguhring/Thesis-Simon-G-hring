# %% [markdown]
# # AdaVol in M6: the team's own code against our rebuild
#
# Team AdaGaussMC (id b1002bc9, 5th in forecasting) published its M6 code in June 2024 at
# gitlab.com/JdeVilmarest/m6-ijf: `Scripts/main.R` (data, probabilities, portfolio), `Scripts/adavol.ipynb`
# (the volatility step), its data files and the 12 submissions. The repository has no licence, so nothing
# is copied here: the notebook's functions are executed from the cloned file, and the R steps are rebuilt
# from reading `main.R` and `utils.R`.
#
# What this file shows (DECISIONS.md entry 6, block of 25 Nov 2026):
# 1. the input: daily log returns minus that day's mean return of the 50 stocks, in decimal units;
# 2. their AdaVol recursion is ours, but a constant in their gradient makes the estimates depend on units;
# 3. their recipe (4-sd cut, zero returns out, (p, q) search) rebuilds their volatility file exactly;
# 4. that file gives back their submissions, and the AdaVol version barely moves the RPS;
# 5. read as variance forecasts, their volatilities were on the low side in M6 too.
#
# Run it as a script (`.venv\Scripts\python notebooks/adavol_m6_repo_check.py`, about ten minutes on 16
# cores) or cell by cell in VS Code. Section 3 runs in parallel with joblib, which needs no main guard.
# It needs the team's repository:
# `git clone https://gitlab.com/JdeVilmarest/m6-ijf external/JdeVilmarest_m6-ijf`

# %%
from __future__ import annotations

import json
import os
import warnings

import numpy as np
import pandas as pd
import scipy.stats
from joblib import Parallel, delayed

from thesis.evaluate.scores import m6_quintile_targets, qlike, rps
from thesis.models.adavol import adavol
from thesis.paths import EXTERNAL, RAW_M6, load_config

REPO = EXTERNAL / "JdeVilmarest_m6-ijf"
TEAM_NOTEBOOK = REPO / "Scripts" / "adavol.ipynb"
TEAM = "b1002bc9"
LEADERBOARD_RPS = 0.15692      # sheet "Global" of ijf_summary_leaderboard.xlsx, team AdaGaussMC_STU
RANKS = ["Rank1", "Rank2", "Rank3", "Rank4", "Rank5"]
# the organisers' period ends; each period starts 28 days earlier (as in notebooks/adavol_m6_check.py)
ENDS = pd.to_datetime(["2022-04-01", "2022-04-29", "2022-05-27", "2022-06-24", "2022-07-22", "2022-08-19",
                       "2022-09-16", "2022-10-14", "2022-11-11", "2022-12-09", "2023-01-06", "2023-02-03"])
STARTS = ENDS - pd.Timedelta(days=28)
LABELS = [f"{k} Submission" for k in ("1st", "2nd", "3rd", "4th", "5th", "6th", "7th", "8th", "9th", "10th", "11th", "12th")]
N_SIMS = 100_000
N_JOBS = max(1, (os.cpu_count() or 2) - 1)
rng = np.random.default_rng(load_config()["seed"])


def load_team_functions() -> dict:
    """The function cells of the team's notebook, executed from the cloned file.

    The notebook was written for Python 3.9, NumPy 1 and pandas 1. Three adjustments let it run on NumPy 2,
    none of which changes a number: a one-element array is stored through a slice, and np.alltrue and
    np.NaN (removed in NumPy 2) are restored as aliases.
    """
    cells = json.loads(TEAM_NOTEBOOK.read_text(encoding="utf-8"))["cells"]
    source = "\n\n".join("".join(c["source"]) for c in cells
                         if c["cell_type"] == "code" and "".join(c["source"]).lstrip().startswith(("def ", "# https")))
    for old, new in (("sigma2_hat[0] = gamma2_hat*", "sigma2_hat[:1] = gamma2_hat*"),
                     ("sigma2[t+1] = gamma2_hat*", "sigma2[t+1:t+2] = gamma2_hat*")):
        assert source.count(old) == 1, "the team's notebook has changed; re-check this loader"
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


team = load_team_functions()


# %% [markdown]
# ## 1. The input and the submissions
#
# `main.R` builds `logret_norm`: each asset's daily log return minus the mean log return of the 50 stocks
# that day. Ranks do not change when the same amount is subtracted from every asset, so this removes the
# common market movement before the assets are treated as independent. It then builds a class-demeaned
# `logret_norm2` but writes `logret_norm` to `logret_norm2.csv` (a constant per asset, immaterial).
# The paper (arXiv 2303.01855 v2, sec. 4.1) mentions only the class demeaning.

# %%
lr = pd.read_csv(REPO / "data" / "logret_norm2.csv", index_col=0, parse_dates=True)
their_sigma = pd.read_csv(REPO / "data" / "sigma_norm2_opt.csv", index_col=0, parse_dates=True)
symbols = list(lr.columns)
dates = lr.index
X = lr.to_numpy()
assert list(their_sigma.columns) == symbols
print(f"1. input file: {lr.shape[1]} assets, {dates[0].date()} to {dates[-1].date()} (the start of period 12)")
print(f"   mean of the 50 stocks' returns on each day: largest |value| {np.abs(lr.iloc[:, :50].mean(axis=1)).max():.1e}"
      " -> market-demeaned returns")
print(f"   median daily sd {lr.std().median():.4f}: decimal log returns, not percent")

official = pd.read_csv(RAW_M6 / "assets_m6.csv", parse_dates=["date"])
official = official.pivot(index="date", columns="symbol", values="price").sort_index().ffill()[symbols]
targets = [m6_quintile_targets((official.loc[s:e].iloc[-1] / official.loc[s:e].iloc[0] - 1).to_numpy())
           for s, e in zip(STARTS, ENDS)]
organisers = pd.read_csv(RAW_M6 / "ijf_submissions.csv")
organisers = organisers[organisers["Team"] == TEAM]
team_probs = [organisers[organisers["Evaluation"] == lab].set_index("Symbol").loc[symbols, RANKS].to_numpy()
              for lab in LABELS]
repo_probs = [pd.read_csv(REPO / "submissions" / f"submission{k}.csv").set_index("ID")
              .rename(index={"FB": "META"}).loc[symbols, RANKS].to_numpy() for k in range(1, 13)]


def score(probs: list[np.ndarray]) -> float:
    return float(np.mean([rps(p, t).mean() for p, t in zip(probs, targets)]))


gap = max(np.abs(a - b).max() for a, b in zip(repo_probs, team_probs))
print(f"   the repository's 12 submissions against the organisers' file: largest difference {gap:.1e}")
print(f"   the team's RPS from its submissions {score(team_probs):.5f}, leaderboard {LEADERBOARD_RPS}")
assert gap == 0 and abs(score(team_probs) - LEADERBOARD_RPS) < 5e-6


# %% [markdown]
# ## 2. Their recursion against `thesis.models.adavol`
#
# The notebook's `adavol` is the published recursion with four settings of its own: the first return
# initialises the mean and the variance, theta starts at (0.1, 0.9) (on the boundary sum = 1), the
# forecast uses the updated estimate theta_t (as Table 1; the S&P 500 demo used theta_{t-1}), and the
# projection is the circulated gist. With those settings switched on, our module must give the same
# parameter path, except for one more departure: the notebook divides the gradient by 2 sigma^4 + 1e-8
# instead of 2 sigma^4. In decimal units sigma^4 is about 1e-8, so the constant is not small; in percent
# units it is inert. AdaVol is otherwise unit-free, so the decimal and percent runs should agree.

# %%
print("\n2. their AdaVol vs ours, (p, q) = (1, 1), on their input; and decimal vs percent units of their own code")
print(f"   {'asset':6s}{'ours vs theirs (percent)':>26s}{'their final alpha, beta: decimal':>36s}{'percent':>16s}{'variance gap':>14s}")
for sym in ("AMZN", "IVV", "SHY"):
    x = lr[sym].dropna()
    x = x[x != 0].to_numpy()
    paths = {}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for scale in (1.0, 100.0):
            th, _, _ = team["adavol"](x * scale, np.array([0.1, 0.9]), p=1, q=1)
            paths[scale] = (th.T, team["garch_sigma"](x * scale, th, 1, 1) ** 2 / scale ** 2)
    ours = adavol(100 * x[1:], (0.1, 0.9), x0=100 * x[0], forecast_with="updated", project=team["proj_l1ball"])
    diff = np.abs(np.vstack(((0.1, 0.9), ours.theta)) - paths[100.0][0]).max()
    var_gap = np.abs(np.log(paths[1.0][1] / paths[100.0][1]))[250:].mean()
    print(f"   {sym:6s}{diff:26.1e}{'%.3f %.3f' % tuple(paths[1.0][0][-1]):>36s}{'%.3f %.3f' % tuple(paths[100.0][0][-1]):>16s}"
          f"{var_gap:14.2f}")
print("   (variance gap: mean |log ratio| of the decimal-unit and percent-unit variance paths after 250 days)")


# %% [markdown]
# ## 3. Their recipe rebuilds their volatility file
#
# Notebook cells 7, 25 and 33, per asset: returns with |r| >= 4 sd (whole-file sd) set to missing (cell 7
# is a chained assignment, which pandas 3 silently ignores, so it is done explicitly here); zero and
# missing returns skipped; (p, q) in {1..5}^2 chosen by the highest D'Agostino normality p-value of
# x_t / sigma_{t+1|t} (the divisor is the forecast for the next day, so it already contains x_t^2);
# AdaVol with that order; the variance path recomputed by `garch_sigma`. Run twice, in decimal units (as
# they did) and in percent units, plus the (1, 1) path for comparison.

# %%
def _order_search(nb: dict, x: np.ndarray) -> tuple[int, int]:
    best, order = 0.0, None
    for p in range(1, 6):
        for q in range(1, 6):
            try:
                th, _, _ = nb["adavol"](x, np.r_[np.full(p, 0.1), np.full(q, 0.9)], p=p, q=q, c_lambda=2)
                pv = scipy.stats.normaltest(x / nb["garch_sigma"](x, th, p, q)).pvalue
                if pv > best:
                    best, order = pv, (p, q)
            except Exception:              # the notebook's grid_search skips failing orders the same way
                continue
    return order


def _rebuild_asset(sym: str, col: np.ndarray, scale: float):
    nb = load_team_functions()
    s = pd.Series(col)
    s[s.abs() >= 4 * s.std()] = np.nan
    keep = s.fillna(0).to_numpy() != 0
    x = s.to_numpy()[keep] * scale
    out = {}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        order = _order_search(nb, x)
        for name, (p, q) in (("recipe", order), ("order (1,1)", (1, 1))):
            th, _, _ = nb["adavol"](x, np.r_[np.full(p, 0.1), np.full(q, 0.9)], p=p, q=q, c_lambda=2)
            sig = np.full(len(s), np.nan)
            sig[keep] = nb["garch_sigma"](x, th, p, q) / scale
            out[name] = sig
    return sym, scale, order, out


results = Parallel(n_jobs=N_JOBS)(delayed(_rebuild_asset)(c, lr[c].to_numpy(), sc)
                                  for sc in (1.0, 100.0) for c in symbols)
sigmas, orders = {}, {}
for sym, scale, order, out in results:
    unit = "decimal" if scale == 1.0 else "percent"
    orders[(sym, unit)] = order
    for name, sig in out.items():
        sigmas.setdefault((name, unit), {})[sym] = sig
sigmas = {k: pd.DataFrame(v, index=dates)[symbols] for k, v in sigmas.items()}

rebuilt = sigmas[("recipe", "decimal")]
same_missing = bool((rebuilt.isna() == their_sigma.isna()).all().all())
gap = float(np.abs(np.log(rebuilt / their_sigma)).stack().max())
print(f"\n3. rebuilt volatility file against theirs: same missing days {same_missing}, largest |log ratio| {gap:.1e}")
assert same_missing and gap < 1e-10
dec = pd.Series({s: orders[(s, "decimal")] for s in symbols})
print("   (p, q) chosen in decimal units, most frequent:", dec.value_counts().head(6).to_dict())
print(f"   assets whose order changes when the returns are in percent: "
      f"{sum(orders[(s, 'decimal')] != orders[(s, 'percent')] for s in symbols)} of {len(symbols)}")

# the published algorithm (thesis module, Table 1 settings) on the same input, no cut: for sections 4 and 5
table1 = pd.DataFrame(np.nan, index=dates, columns=symbols)
for c in symbols:
    s = lr[c]
    keep = s.notna() & (s != 0)
    table1.loc[keep, c] = np.sqrt(adavol(s[keep].to_numpy()).sigma2[1:])   # at the date of x[k]: for the next day


# %% [markdown]
# ## 4. From volatilities to the submissions
#
# `main.R`, section 4: a missing volatility is carried forward; at the submission date every asset's 4-week
# log return is N(mu_class, 20 sigma^2), independent across assets, where mu_class is the mean 4-week
# return of the asset's class over 2015 to Dec 2020; VXX is drawn from its own past 4-week returns. The
# probabilities minimise the expected RPS by Adam (1,000 steps of 100 draws; `opt_p_mc` in `utils.R`),
# then each quintile column is rescaled to mean 0.2. The RPS minimiser is the rank-frequency vector, so
# plain Monte Carlo frequencies are shown too. A correlation matrix enters only the portfolio weights.

# %%
cls = np.ones(100, int)
cls[list(range(50, 67)) + list(range(79, 99))] = 2
cls[67:76] = 3
cls[76:79] = 4
cls[99] = 5
first_2021 = dates[dates.year >= 2021][0]
train = (dates >= "2015-01-01") & (dates < first_2021 - pd.Timedelta(days=28))
end = dates.searchsorted(dates + pd.Timedelta(days=28), side="left")   # 4-week forward sums, as main.R
filled, present = np.nan_to_num(X), (~np.isnan(X)).astype(float)
csum = np.vstack([np.zeros(100), filled.cumsum(0)])
ccnt = np.vstack([np.zeros(100), present.cumsum(0)])
rows = np.arange(len(dates))
fwd4 = np.where(ccnt[end] - ccnt[rows] > 0, csum[end] - csum[rows], X)
mu = np.array([np.nanmean(fwd4[train][:, cls == cls[i]]) for i in range(100)])
vxx_pool = fwd4[train, 99]
vxx_pool = vxx_pool[~np.isnan(vxx_pool)]


def carry_forward(sig: pd.DataFrame) -> np.ndarray:
    s = sig.to_numpy().copy()
    for t in range(1, len(s)):
        m = np.isnan(s[t]) & ~np.isnan(X[t])
        s[t, m] = s[t - 1, m]
    return s


def draws(vol: np.ndarray, n: int) -> np.ndarray:
    y = mu + np.sqrt(20) * vol * rng.standard_normal((n, 100))
    y[:, 99] = rng.choice(vxx_pool, n)
    return y


def mean_cum_quintile(y: np.ndarray) -> np.ndarray:
    """Mean over draws of the cumulative one-hot quintile (100 assets: exactly 20 per quintile)."""
    quintile = np.argsort(np.argsort(y, axis=1), axis=1) // 20
    return np.stack([(quintile <= j).mean(0) for j in range(5)], axis=1)


def mc_frequencies(vol: np.ndarray, n: int = N_SIMS, batch: int = 20_000) -> np.ndarray:
    cq = sum(mean_cum_quintile(draws(vol, batch)) for _ in range(n // batch)) / (n // batch)
    return np.diff(np.c_[np.zeros(100), cq], axis=1)


def opt_p_mc(vol: np.ndarray, steps: int = 1000, n_mc: int = 100) -> np.ndarray:
    p = np.full((100, 5), 0.2)
    m, v = np.zeros((100, 4)), np.zeros((100, 4))
    for st in range(1, steps + 1):
        diff = np.cumsum(p, 1) - mean_cum_quintile(draws(vol, n_mc))
        g = 2 / 5 * np.cumsum(diff[:, ::-1], 1)[:, ::-1]
        m = 0.9 * m + 0.1 * g[:, :4]
        v = 0.999 * v + 0.001 * g[:, :4] ** 2
        p[:, :4] -= 1e-2 / np.sqrt(st) * (m / (1 - 0.9 ** st)) / (np.sqrt(v / (1 - 0.999 ** st)) + 1e-8)
        p[:, :4] = np.maximum(p[:, :4], 0)
        p[:, 4] = 1 - p[:, :4].sum(1)
    p[:, :4] *= 0.2 / p[:, :4].mean(0)
    p[:, :4] = np.round(p[:, :4] * 1e5) / 1e5
    p[:, 4] = np.round((1 - p[:, :4].sum(1)) * 1e5) / 1e5
    return p


def against_team(probs: list[np.ndarray]) -> tuple[float, float]:
    a, b = np.concatenate(probs).ravel(), np.concatenate(team_probs).ravel()
    return float(np.corrcoef(a, b)[0, 1]), float(np.corrcoef(probs[-1].ravel(), team_probs[-1].ravel())[0, 1])


sources = {"their volatility file": their_sigma,
           "their recipe, order fixed at (1, 1)": sigmas[("order (1,1)", "decimal")],
           "their recipe, returns in percent": sigmas[("recipe", "percent")],
           "(1, 1), returns in percent": sigmas[("order (1,1)", "percent")],
           "Table 1 (thesis module), no cut": table1}
at_start = dates.searchsorted(STARTS, side="right") - 1
print(f"\n4. probabilities as main.R makes them, against the team's submissions (all 12; and #12, the repository's state)")
print(f"   {'volatilities':38s}{'probabilities':16s}{'RPS':>9s}{'corr':>7s}{'corr #12':>10s}")
print(f"   {'the team, as submitted':54s}{score(team_probs):9.5f}")
for name, sig in sources.items():
    vols = [carry_forward(sig)[r] for r in at_start]
    for how, make in (("MC frequencies", mc_frequencies), ("opt_p_mc", opt_p_mc)):
        probs = [make(v) for v in vols]
        corr, corr12 = against_team(probs)
        print(f"   {name:38s}{how:16s}{score(probs):9.5f}{corr:7.3f}{corr12:10.3f}", flush=True)
print("   For submissions 1-11 the file's order and cut-off use data up to Jan 2023, hence the lower overall correlation.")


# %% [markdown]
# ## 5. Were their volatilities right as variance forecasts?
#
# The RPS cannot tell: a common scale factor does not change ranks. Here the forecast 20 sigma^2 at each
# submission date is compared with the realised sum of squared (market-demeaned) daily returns over the
# period, for periods 1 to 11 (the data end on 6 Jan 2023), 99 assets (VXX excluded). Squared daily
# returns are a noisy proxy (decision 9), but averaged over 1,089 asset-periods the ratio is informative.

# %%
print("\n5. variance level in M6, periods 1-11, 99 assets")
for name in ("their volatility file", "Table 1 (thesis module), no cut"):
    sig = carry_forward(sources[name])
    fc, rv = [], []
    for s, e, r in zip(STARTS[:11], ENDS[:11], at_start[:11]):
        window = (dates > s) & (dates <= e)
        f, real = 20 * sig[r] ** 2, np.nansum(X[window] ** 2, axis=0)
        ok = np.isfinite(f) & (np.arange(100) != 99)
        fc.append(f[ok])
        rv.append(real[ok])
    fc, rv = np.concatenate(fc), np.concatenate(rv)
    print(f"   {name:34s} realised/forecast {rv.mean() / fc.mean():.2f}   forecast too low {np.mean(fc < rv):.0%}"
          f"   QLIKE {qlike(fc, rv).mean():.3f}")
