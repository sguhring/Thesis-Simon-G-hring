"""Tables, figures and text numbers of chapters 7 and 8: the VOLARE results (decision 17).

The centre is the test of M6's Hypothesis 7 as it is worded, "forecasts will have smaller variance
than observed in the data" (decision 16). On VOLARE the variance is observed, so the statement can be
checked directly with the variance ratio

    ratio = realised h-day variance / forecast h-day variance.

If the forecast is the conditional mean of the realised variance, the ratio has mean one. Above one
the forecast variance was too small (overconfident in the organisers' wording), below one too large.
The test averages the ratio across the 40 stocks at each origin and tests the mean of that series
against one with Newey-West standard errors, the same construction as the Diebold-Mariano test of
decision 13. The same test is applied to the coverage of the return intervals.

Reads   data/processed/forecasts.parquet, realised.parquet, scores.parquet
Writes  manuscript/tables/scores_volare_main.md, scores_volare_median.md, dm_volare_main.md
        manuscript/tables/variance_ratio.md, variance_ratio_robust.md, variance_ratio_regime.md
        manuscript/tables/coverage_test.md, overconfidence_summary.md
        manuscript/figures/fig_variance_ratio.{pdf,png}, fig_variance_ratio_regime.{pdf,png}
        manuscript/_variables.yml, section `volare`
Run:    python -m thesis.evaluate.volare_results      (after run_scores and figures)
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from matplotlib import pyplot as plt
from matplotlib.colors import Normalize

from thesis.evaluate.figures import (HAC_LAGS, LABEL, LADDER, MAIN, MODEL_ORDER, daily_mean_loss,
                                     mean_across_stocks, regime_of, vix_tercile_of)
from thesis.evaluate.m6_replication import update_variables
from thesis.evaluate.run_scores import row_scores
from thesis.evaluate.scores import diebold_mariano, mean_test
from thesis.evaluate.style import (AXIS, BLUE, FIG_W, INK, MUTED, SURFACE, diverging_cmap,
                                   oklab_lightness, save, use_style, value_grid)
from thesis.paths import FIGURES, FORECASTS, REALISED, SCORES, TABLES, load_config

M6_ROWS = ["sebrad", "sebrad_scaled"]
PRIMARY = MAIN + M6_ROWS                                  # the rows of the main text
MEDIAN = [m for m in MODEL_ORDER if m.endswith("_median")]
BENCHMARKS = ["garch", "har_pooled"]
CRITICAL = 1.96                                           # two-sided 5 percent level


# ---------- data ----------

def load_rows(cfg: dict) -> pd.DataFrame:
    """One row per scored forecast, with the variance ratio and its squared-return version."""
    d = row_scores(pd.read_parquet(FORECASTS), pd.read_parquet(REALISED), cfg)
    return add_ratios(d)


def add_ratios(d: pd.DataFrame) -> pd.DataFrame:
    d = d.copy()
    d["ratio"] = d["rv_h"] / d["var"]                     # realised over forecast variance
    d["z2"] = d["ret_h"] ** 2 / d["var"]                  # the same with the squared return as truth
    return d


def outside_window(origins: pd.Series, start, end, horizon: int) -> pd.Series:
    """True for origins whose forecast window does not touch [start, end].

    A forecast made h trading days before the window already covers its first day, so those origins
    are dropped as well. Used to ask how much of a result is one episode."""
    days = np.sort(pd.unique(origins))
    first = int(np.searchsorted(days, np.datetime64(pd.Timestamp(start))))
    last = int(np.searchsorted(days, np.datetime64(pd.Timestamp(end)), side="right")) - 1
    dropped = days[max(first - horizon, 0): last + 1]
    return ~origins.isin(dropped)


# ---------- the tests ----------

def variance_ratio(d: pd.DataFrame, lags: int = HAC_LAGS) -> pd.DataFrame:
    """Mean variance ratio per model and horizon, tested against one (decision 17).

    The series tested is the cross-sectional mean ratio per origin. Next to it: how many stocks have
    a mean ratio above one, the ratio of the average realised to the average forecast variance per
    stock (weights days by their level instead of equally), the median ratio (the typical day), and
    the squared-return version, which needs no realised-variance measure at all."""
    rows = []
    for (model, h), g in d.groupby(["model", "horizon"], observed=True):
        t = mean_test(g.groupby("origin")["ratio"].mean().to_numpy(), lags, null=1.0)
        z = mean_test(g.groupby("origin")["z2"].mean().to_numpy(), lags, null=1.0)
        s = g.groupby("symbol")
        rows.append({"model": model, "horizon": h, "ratio": t["mean"], "lo": t["lo"], "hi": t["hi"],
                     "t": t["stat"], "n_origins": t["n"],
                     "stocks_above": int((s["ratio"].mean() > 1.0).sum()), "n_stocks": s.ngroups,
                     "ratio_of_means": float((s["rv_h"].mean() / s["var"].mean()).mean()),
                     "median": float(g["ratio"].median()), "z2": z["mean"], "z2_t": z["stat"]})
    return pd.DataFrame(rows)


def coverage_test(d: pd.DataFrame, levels: list[float], lags: int = HAC_LAGS) -> pd.DataFrame:
    """Empirical minus nominal coverage per model, horizon and level, with the HAC t statistic of the
    cross-sectional mean hit rate per origin against the nominal level."""
    rows = []
    for (model, h), g in d.groupby(["model", "horizon"], observed=True):
        for lv in levels:
            tag = int(round(lv * 100))
            t = mean_test(g.groupby("origin")[f"cov{tag}"].mean().to_numpy(), lags, null=lv)
            rows.append({"model": model, "horizon": h, "level": tag, "coverage": t["mean"],
                         "error_pp": 100.0 * (t["mean"] - lv), "t": t["stat"]})
    return pd.DataFrame(rows)


def ceilings(d: pd.DataFrame, start, end) -> pd.DataFrame:
    """The highest forecast before an episode and during it, as annualised volatility in percent.
    A model whose highest and 99th-percentile forecasts in the episode coincide has hit a ceiling."""
    ann = lambda v, h: float(np.sqrt(252.0 * v / h) * 100.0)
    a, b = pd.Timestamp(start), pd.Timestamp(end)
    rows = []
    for (model, h), g in d.groupby(["model", "horizon"], observed=True):
        pre, epi = g[g["origin"] < a], g[(g["origin"] >= a) & (g["origin"] <= b)]
        rows.append({"model": model, "horizon": h, "pre_max": ann(pre["var"].max(), h),
                     "max": ann(epi["var"].max(), h), "q99": ann(epi["var"].quantile(0.99), h),
                     "realised_max": ann(epi["rv_h"].max(), h)})
    return pd.DataFrame(rows)


# ---------- figures ----------

def fig_variance_ratio(vr: pd.DataFrame, cfg: dict) -> list:
    """The variance ratio with its 95 percent HAC interval, every model row, both horizons."""
    fig, axes = plt.subplots(1, 2, figsize=(FIG_W, 3.8), layout="constrained", sharey=True, sharex=True)
    y = np.arange(len(MODEL_ORDER))[::-1]
    for ax, h in zip(axes, cfg["horizons"]):
        t = vr[vr["horizon"] == h].set_index("model").reindex(MODEL_ORDER)
        r, lo, hi = t["ratio"].to_numpy(), t["lo"].to_numpy(), t["hi"].to_numpy()
        ax.errorbar(r, y, xerr=[r - lo, hi - r], fmt="none", ecolor=MUTED, elinewidth=0.9, capsize=1.6, zorder=2)
        sig = np.abs(t["t"].to_numpy()) > CRITICAL
        ax.plot(r[sig], y[sig], "o", ms=5, color=BLUE, markeredgecolor=SURFACE, mew=1.0, zorder=3,
                linestyle="none", label="differs from one at 5%")
        ax.plot(r[~sig], y[~sig], "o", ms=5, markerfacecolor=SURFACE, markeredgecolor=BLUE, mew=1.2,
                zorder=3, linestyle="none", label="does not")
        ax.axvline(1.0, color=AXIS, lw=0.9, zorder=1)
        ax.set_title(f"horizon {h} day" + ("s" if h > 1 else ""), loc="left")
        ax.set_xlabel("realised / forecast variance")
        value_grid(ax)
    axes[0].set_yticks(y)
    axes[0].set_yticklabels([LABEL[m] for m in MODEL_ORDER])
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncols=2, handletextpad=0.2, columnspacing=1.4)
    fig.suptitle("Right of one, the forecast variance was smaller than the variance observed",
                 x=0.0, ha="left", fontsize=9, color=INK)
    return save(fig, "fig_variance_ratio", FIGURES)


def ratio_by(d: pd.DataFrame, cfg: dict) -> dict:
    """Variance ratio by calendar regime and by VIX tercile (decision 10 aggregation)."""
    d = d[d["model"].isin(PRIMARY)].copy()
    d["regime"], reg_names = regime_of(d["origin"], cfg)
    d["vix"], vix_names, cuts = vix_tercile_of(d["origin"], cfg)
    out = {}
    for key, names in (("regime", reg_names), ("vix", vix_names)):
        out[key] = mean_across_stocks(d, ["model", "horizon", key], "ratio").unstack(key).reindex(columns=names)
    out["cuts"] = cuts
    return out


def fig_variance_ratio_regime(by: dict, cfg: dict) -> list:
    """Model by regime: red where the forecast variance was too small, blue where it was too large.
    Colour is on the log of the ratio, so twice too small and twice too large are equally strong,
    and saturates at `colour_limit`; the printed numbers are exact."""
    limit = float(cfg["evaluation"]["variance_ratio"]["colour_limit"])
    rows = [m for m in PRIMARY if m != "sebrad_scaled"]
    norm, cmap = Normalize(-np.log(limit), np.log(limit)), diverging_cmap()
    panels = [("regime", "calendar regime"), ("vix", "VIX tercile")]
    widths = [by["regime"].shape[1], by["vix"].shape[1]]
    fig, axes = plt.subplots(2, 2, figsize=(FIG_W, 4.9), layout="constrained", gridspec_kw={"width_ratios": widths})
    for row, h in enumerate(cfg["horizons"]):
        for col, (key, nice) in enumerate(panels):
            ax = axes[row, col]
            t = by[key].xs(h, level="horizon").reindex(rows)
            values = t.to_numpy()
            ax.imshow(np.log(values), cmap=cmap, norm=norm, aspect="auto")
            for i in range(values.shape[0]):
                for j in range(values.shape[1]):
                    fill = tuple(float(c) for c in cmap(norm(np.log(values[i, j])))[:3])
                    ax.text(j, i, f"{values[i, j]:.2f}", ha="center", va="center", fontsize=6.2,
                            color="#ffffff" if oklab_lightness(fill) < 0.62 else INK)
            ax.set_xticks(range(values.shape[1]))
            ax.set_xticklabels([str(n).replace("_", " ").replace("VIX ", "") for n in t.columns], rotation=30, ha="right")
            ax.set_yticks(range(len(rows)))
            ax.set_yticklabels([LABEL[m] for m in rows] if col == 0 else [""] * len(rows))
            ax.set_title(f"horizon {h}: {nice}", loc="left", fontsize=7.5)
            ax.set_xticks(np.arange(values.shape[1] + 1) - 0.5, minor=True)
            ax.set_yticks(np.arange(values.shape[0] + 1) - 0.5, minor=True)
            ax.grid(which="minor", color=SURFACE, linewidth=1.4)
            ax.tick_params(length=0)
            ax.tick_params(which="minor", length=0)
            for sp in ax.spines.values():
                sp.set_visible(False)
    cb = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), ax=axes, shrink=0.5, aspect=26, pad=0.015,
                      ticks=[-np.log(limit), 0.0, np.log(limit)])
    cb.ax.set_yticklabels(["forecast\ntoo large", "equal", "forecast\ntoo small"], fontsize=6.5)
    cb.outline.set_visible(False)
    fig.suptitle(f"Realised over forecast variance. Colour saturates at a factor of {limit:g}",
                 x=0.0, ha="left", fontsize=9, color=INK)
    return save(fig, "fig_variance_ratio_regime", FIGURES)


# ---------- tables ----------

def _md(header: list[str], rows: list[list[str]], caption: str, label: str) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(lines) + f"\n\n: {caption} {{#{label}}}\n"


def _signed(x: float, nd: int = 1) -> str:
    """Signed number without a negative zero."""
    return f"{x + 0.0 if round(x, nd) != 0 else 0.0:+.{nd}f}"


def _star(value: float, t: float, nd: int = 2) -> str:
    return f"{value:.{nd}f}" + ("*" if abs(t) > CRITICAL else "")


def write_tables(table: pd.DataFrame, vr: pd.DataFrame, vr_out: pd.DataFrame, cov: pd.DataFrame,
                 dm: pd.DataFrame, by: dict, cfg: dict) -> list:
    hs = cfg["horizons"]
    days = lambda h: f"{h} day" + ("s" if h > 1 else "")
    sc = table.set_index(["model", "horizon"])
    v = vr.set_index(["model", "horizon"])
    vo = vr_out.set_index(["model", "horizon"])
    c = cov.set_index(["model", "horizon", "level"])
    out = {}

    def scores_rows(models):
        return [[LABEL[m]] + [x for h in hs for x in (f"{sc.loc[(m, h), 'qlike']:.3f}",
                                                       f"{sc.loc[(m, h), 'qlike_rel_garch']:.3f}",
                                                       f"{1e6 * sc.loc[(m, h), 'mse']:.2f}")] for m in models]
    head = ["model"] + [x for h in hs for x in (f"QLIKE, {days(h)}", "rel. GARCH", "MSE")]
    out["scores_volare_main"] = _md(
        head, scores_rows(PRIMARY),
        "Accuracy of the variance forecasts on the 40 stocks. QLIKE and MSE (times one million) are the "
        "mean over stocks of the per-stock mean over origins; the middle column divides QLIKE by that of "
        "GARCH(1,1), so below one beats it.", "tbl-scores")
    out["scores_volare_median"] = _md(
        head, scores_rows(MEDIAN),
        "The rows that forecast the median: the same models as in @tbl-scores without the variance "
        "correction of the log-scale forecast.", "tbl-scores-median")

    d = dm.set_index(["model", "horizon"])
    cell = lambda x: "--" if pd.isna(x) else f"{x:+.2f}"
    out["dm_volare_main"] = _md(
        ["model"] + [f"vs {LABEL[b]}, {days(h)}" for h in hs for b in BENCHMARKS],
        [[LABEL[m]] + [cell(d.loc[(m, h), b]) for h in hs for b in BENCHMARKS] for m in MODEL_ORDER],
        f"Diebold-Mariano statistics on QLIKE: the cross-sectional mean loss difference per origin with "
        f"Newey-West standard errors ({HAC_LAGS} lags). Negative: the row beats the benchmark; beyond "
        f"{CRITICAL} in absolute value the difference is significant at 5 percent.", "tbl-dm")

    out["variance_ratio"] = _md(
        ["model"] + [x for h in hs for x in (f"ratio, {days(h)}", "95% interval", "t", "stocks above 1")],
        [[LABEL[m]] + [x for h in hs for x in (f"{v.loc[(m, h), 'ratio']:.2f}",
                                                f"{v.loc[(m, h), 'lo']:.2f} to {v.loc[(m, h), 'hi']:.2f}",
                                                f"{v.loc[(m, h), 't']:+.1f}",
                                                f"{v.loc[(m, h), 'stocks_above']} of {v.loc[(m, h), 'n_stocks']}")]
         for m in MODEL_ORDER],
        "The test of the hypothesis as stated. Ratio: realised over forecast variance, averaged across "
        "stocks at each origin and then over origins; above one the forecast variance was smaller than "
        f"the variance observed. Interval and t statistic (against one) with Newey-West standard errors, {HAC_LAGS} lags.",
        "tbl-variance-ratio")

    out["variance_ratio_robust"] = _md(
        ["model"] + [x for h in hs for x in (f"ratio of averages, {days(h)}", "median ratio", "squared return", "t")],
        [[LABEL[m]] + [x for h in hs for x in (f"{v.loc[(m, h), 'ratio_of_means']:.2f}", f"{v.loc[(m, h), 'median']:.2f}",
                                                f"{v.loc[(m, h), 'z2']:.2f}", f"{v.loc[(m, h), 'z2_t']:+.1f}")]
         for m in MODEL_ORDER],
        "Three other readings of the variance ratio. Ratio of averages: average realised over average "
        "forecast variance per stock, then the mean over stocks. Median ratio: the typical forecast. "
        "Squared return: the squared realised return in place of the realised variance, with its t "
        "statistic against one.", "tbl-variance-ratio-robust")

    reg = by["regime"]
    rows = [m for m in PRIMARY]
    out["variance_ratio_regime"] = _md(
        ["model", "horizon"] + [str(n).replace("_", " ") for n in reg.columns],
        [[LABEL[m], str(h)] + [f"{x:.2f}" for x in reg.loc[(m, h)].to_numpy()] for h in hs for m in rows],
        "Realised over forecast variance by calendar regime (mean over stocks of the per-stock mean).",
        "tbl-variance-ratio-regime")

    levels = [int(round(lv * 100)) for lv in cfg["evaluation"]["interval_levels"]]
    out["coverage_test"] = _md(
        ["model"] + [f"{lv}%, {days(h)}" for h in hs for lv in levels],
        [[LABEL[m]] + [f"{_signed(c.loc[(m, h, lv), 'error_pp'])} ({_signed(c.loc[(m, h, lv), 't'])})" for h in hs for lv in levels]
         for m in MODEL_ORDER],
        "Empirical minus nominal coverage of the central return intervals in percentage points, with the "
        f"t statistic of the difference in brackets (Newey-West, {HAC_LAGS} lags). Negative: the interval "
        "is too narrow.", "tbl-coverage-test")

    out["overconfidence_summary"] = _md(
        ["model"] + [x for h in hs for x in (f"variance ratio, {days(h)}", "outside covid", "MZ slope", "95% coverage")],
        [[LABEL[m]] + [x for h in hs for x in (_star(v.loc[(m, h), "ratio"], v.loc[(m, h), "t"]),
                                                _star(vo.loc[(m, h), "ratio"], vo.loc[(m, h), "t"]),
                                                f"{sc.loc[(m, h), 'mz_beta']:.2f}",
                                                _star(100 * c.loc[(m, h, 95), "coverage"], c.loc[(m, h, 95), "t"], 1))]
         for m in MODEL_ORDER],
        "Which models are overconfident, and when. Variance ratio: realised over forecast variance, over "
        "the whole test period and with every origin dropped whose forecast window touches the covid "
        "regime. MZ slope: Mincer-Zarnowitz slope on log variance. An asterisk marks a ratio different "
        "from one, or a coverage different from 95 percent, at the 5 percent level.", "tbl-overconfidence")

    paths = []
    for name, text in out.items():
        p = TABLES / f"{name}.md"
        p.write_text(text, encoding="utf-8")
        paths.append(p)
    return paths


# ---------- text numbers ----------

def _date(ts) -> str:
    ts = pd.Timestamp(ts)
    return f"{ts.day} {ts:%B %Y}"


def variables(d: pd.DataFrame, table: pd.DataFrame, vr: pd.DataFrame, vr_out: pd.DataFrame, cov: pd.DataFrame,
              dm: pd.DataFrame, by: dict, cfg: dict) -> dict:
    hs = cfg["horizons"]
    covid = cfg["regimes"]["covid"]
    a, b = pd.Timestamp(covid["start"]), pd.Timestamp(covid["end"])
    sc, v, vo = (x.set_index(["model", "horizon"]) for x in (table, vr, vr_out))
    c, dmi = cov.set_index(["model", "horizon", "level"]), dm.set_index(["model", "horizon"])
    ceil = ceilings(d, a, b).set_index(["model", "horizon"])
    daily = daily_mean_loss(d)
    out = {"n_stocks": int(d["symbol"].nunique()), "n_models": int(d["model"].nunique()),
           "n_forecasts": f"{len(d):,}", "first_origin": _date(d["origin"].min()),
           "last_origin": _date(d["origin"].max()), "hac_lags": HAC_LAGS}

    one = d[(d["model"] == "garch") & (d["horizon"] == hs[0])]
    regime, names = regime_of(one["origin"], cfg)
    counts = one.assign(regime=regime).groupby("regime")["origin"].nunique()
    out["regime_days"] = {n: int(counts.get(n, 0)) for n in names}
    out["test_days"] = int(one["origin"].nunique())
    out["vix_cut_low"], out["vix_cut_high"] = (f"{x:.1f}" for x in by["cuts"])

    for h in hs:
        block = {"n_origins": f"{int(v.loc[('garch', h), 'n_origins']):,}",
                 "n_origins_outside_covid": f"{int(vo.loc[('garch', h), 'n_origins']):,}"}
        for m in MODEL_ORDER:
            r, ro, s = v.loc[(m, h)], vo.loc[(m, h)], sc.loc[(m, h)]
            rec = {"qlike": f"{s['qlike']:.3f}", "qlike_rel": f"{s['qlike_rel_garch']:.3f}",
                   "mse": f"{1e6 * s['mse']:.1f}", "log_ratio": f"{s['log_ratio']:+.2f}",
                   "mz_beta": f"{s['mz_beta']:.2f}",
                   "ratio": f"{r['ratio']:.2f}", "ratio_lo": f"{r['lo']:.2f}", "ratio_hi": f"{r['hi']:.2f}",
                   "ratio_t": f"{r['t']:.1f}", "ratio_pct": f"{abs(100 * (r['ratio'] - 1)):.0f}",
                   "stocks_above": int(r["stocks_above"]), "ratio_of_means": f"{r['ratio_of_means']:.2f}",
                   "median_ratio": f"{r['median']:.2f}", "z2": f"{r['z2']:.2f}", "z2_t": f"{r['z2_t']:.1f}",
                   "ratio_outside": f"{ro['ratio']:.2f}", "ratio_outside_t": f"{ro['t']:.1f}",
                   "ceiling_pre": f"{ceil.loc[(m, h), 'pre_max']:.0f}", "ceiling_max": f"{ceil.loc[(m, h), 'max']:.0f}",
                   "ceiling_q99": f"{ceil.loc[(m, h), 'q99']:.0f}"}
            for lv in (90, 95, 99):
                rec[f"cov{lv}"] = f"{100 * c.loc[(m, h, lv), 'coverage']:.1f}"
                rec[f"cov{lv}_err"] = f"{abs(c.loc[(m, h, lv), 'error_pp']):.1f}"
                rec[f"cov{lv}_t"] = f"{c.loc[(m, h, lv), 't']:.1f}"
            for bm in BENCHMARKS:
                if m != bm:
                    rec[f"dm_{bm}"] = f"{dmi.loc[(m, h), bm]:+.2f}"
            g = d[(d["model"] == m) & (d["horizon"] == h)]
            tenth = g["ratio"].groupby(pd.qcut(g["var"], 10, labels=False)).mean()
            rec["decile_low"], rec["decile_high"] = f"{tenth.iloc[0]:.2f}", f"{tenth.iloc[-1]:.2f}"
            if m in PRIMARY:
                rec["regime"] = {str(k): f"{x:.2f}" for k, x in by["regime"].loc[(m, h)].items()}
                rec["vix"] = {str(k).replace("VIX ", ""): f"{x:.2f}" for k, x in by["vix"].loc[(m, h)].items()}
            block[m] = rec
        block["realised_max"] = f"{ceil.loc[('garch', h), 'realised_max']:.0f}"
        rel = sc.xs(h, level="horizon")["qlike_rel_garch"]
        block["ladder"] = {"pooling": f"{rel['har_pooled'] - rel['har']:+.3f}",
                           "nonlinearity": f"{rel['lgbm'] - rel['har_pooled']:+.3f}"}
        own = v.xs(h, level="horizon").reindex([m for m in MODEL_ORDER if m not in M6_ROWS])
        mean_rows = own.drop(index=MEDIAN)
        block["own"] = {"ratio_min": f"{mean_rows['ratio'].min():.2f}", "ratio_max": f"{mean_rows['ratio'].max():.2f}",
                        "pct_min": f"{100 * (mean_rows['ratio'].min() - 1):.0f}",
                        "pct_max": f"{100 * (mean_rows['ratio'].max() - 1):.0f}",
                        "t_min": f"{mean_rows['t'].min():.1f}", "t_max": f"{mean_rows['t'].max():.1f}",
                        "n_rows": int(len(mean_rows)), "n_significant": int((mean_rows["t"] > CRITICAL).sum()),
                        "median_ratio_min": f"{own.loc[MEDIAN, 'ratio'].min():.2f}",
                        "median_ratio_max": f"{own.loc[MEDIAN, 'ratio'].max():.2f}",
                        "median_t_min": f"{own.loc[MEDIAN, 't'].min():.1f}",
                        "median_n_significant": int((own.loc[MEDIAN, "t"] > CRITICAL).sum()),
                        "typical_min": f"{mean_rows['median'].min():.2f}", "typical_max": f"{mean_rows['median'].max():.2f}"}
        vo_own = vo.xs(h, level="horizon").reindex(mean_rows.index)
        block["own"].update({"outside_min": f"{vo_own['ratio'].min():.2f}", "outside_max": f"{vo_own['ratio'].max():.2f}",
                             "outside_n_significant": int((vo_own["t"] > CRITICAL).sum())})

        wide = daily.xs(h, level="horizon")
        cum = {}
        for m, bm in (("lgbm", "garch"), ("lgbm", "har_pooled"), ("har_pooled", "garch"), ("lgbm_ratio", "lgbm")):
            s = (wide[bm] - wide[m]).dropna().cumsum()
            cum[f"{m}_vs_{bm}"] = {"before_covid": f"{s[s.index < a].iloc[-1]:+.1f}", "end_covid": f"{s[s.index <= b].iloc[-1]:+.1f}",
                                   "low": f"{s.min():+.1f}", "low_date": _date(s.idxmin()), "final": f"{s.iloc[-1]:+.1f}"}
        block["cumulative"] = cum

        g = d[(d["horizon"] == h) & d["model"].isin(["garch", "har_pooled", "lgbm", "lgbm_ratio"])]
        month = g.groupby([g["origin"].dt.to_period("M"), "model"], observed=True)["ratio"].mean().unstack()
        block["month"] = {f"m{p.year}_{p.month:02d}": {m: f"{month.loc[p, m]:.2f}" for m in month.columns}
                          for p in pd.period_range("2020-02", "2020-04", freq="M")}
        out[f"h{h}"] = block

    # the volatility path of figure fig_volatility_path: cross-sectional mean annualised volatility, one day
    ann = lambda x: np.sqrt(252.0 * x) * 100.0
    g = d[d["horizon"] == hs[0]]
    truth = g[g["model"] == "garch"].assign(x=lambda t: ann(t["rv_h"])).groupby("origin")["x"].mean()
    path = {"realised_peak": f"{truth.max():.0f}", "realised_peak_date": _date(truth.idxmax())}
    for m in ("garch", "har_pooled", "lgbm"):
        s = g[g["model"] == m].assign(x=lambda t: ann(t["var"])).groupby("origin")["x"].mean()
        path[f"{m}_peak"] = f"{s[(s.index >= a) & (s.index <= b)].max():.0f}"
    out["path"] = path

    # the ratio target's largest forecast (20 days)
    h = hs[-1]
    g = d[(d["model"] == "lgbm_ratio") & (d["horizon"] == h)]
    top = g.loc[g["var"].idxmax()]
    share = float(cfg["evaluation"]["variance_ratio"]["top_share"])
    big = g["var"] > g["var"].quantile(1.0 - share)
    err = (g["var"] - g["rv_h"]) ** 2
    out["ratio_target"] = {"symbol": str(top["symbol"]), "date": _date(top["origin"]),
                           "forecast_vol": f"{np.sqrt(252.0 * top['var'] / h) * 100:.0f}",
                           "realised_vol": f"{np.sqrt(252.0 * top['rv_h'] / h) * 100:.0f}",
                           "top_share_pct": f"{100 * share:g}", "mse_share_pct": f"{100 * err[big].sum() / err.sum():.0f}",
                           "top_in_april_2020_pct": f"{100 * (g.loc[big, 'origin'].dt.to_period('M') == pd.Period('2020-04')).mean():.0f}"}
    return out


# ---------- run ----------

def dm_frame(d: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    daily = daily_mean_loss(d)
    rows = []
    for h in cfg["horizons"]:
        wide = daily.xs(h, level="horizon")
        for m in MODEL_ORDER:
            rec = {"model": m, "horizon": h}
            for bm in BENCHMARKS:
                pair = wide[[m, bm]].dropna()
                rec[bm] = np.nan if m == bm else diebold_mariano(pair[m].to_numpy(), pair[bm].to_numpy(), HAC_LAGS)["stat"]
            rows.append(rec)
    return pd.DataFrame(rows)


def main() -> None:
    cfg = load_config()
    use_style()
    d = load_rows(cfg)
    table = pd.read_parquet(SCORES)
    covid = cfg["regimes"]["covid"]
    vr = variance_ratio(d)
    keep = pd.concat([outside_window(g["origin"], covid["start"], covid["end"], h)
                      for h, g in d.groupby("horizon")]).reindex(d.index)
    vr_out = variance_ratio(d[keep])
    cov = coverage_test(d, cfg["evaluation"]["interval_levels"])
    dm = dm_frame(d, cfg)
    by = ratio_by(d, cfg)
    written = fig_variance_ratio(vr, cfg) + fig_variance_ratio_regime(by, cfg)
    written += write_tables(table, vr, vr_out, cov, dm, by, cfg)
    update_variables("volare", variables(d, table, vr, vr_out, cov, dm, by, cfg))
    for name in ("variance_ratio", "overconfidence_summary", "coverage_test"):
        print((TABLES / f"{name}.md").read_text(encoding="utf-8"))
    for p in written:
        print("saved", p)


if __name__ == "__main__":
    main()
