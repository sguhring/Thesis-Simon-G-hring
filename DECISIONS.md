# Decisions log

One entry per design choice that a reader of the manuscript could question. Status is
`open`, `decided` or `revisit`. The data chapter quotes this file.

## 1. Research question and structure (decided, 7 Oct 2026)

**Question** (fixed with Nicolò, 16 Sep 2026): Which models get volatility right? Overconfidence in
machine-learning and GARCH forecasts of stock return variance.

**Structure**: M6 first, then transfer.

1. M6 finding: forecasters were overconfident (Makridakis et al. 2025, Hypothesis 7), but the models
   behind the submissions could not be identified.
2. Model representation: reimplement 2-4 documented top-M6 methods plus the classic benchmarks
   (naive, GARCH, GJR) and HAR on realised variance.
3. M6 replication: score the reimplementations with the organisers' RPS/IR code against the 163-team
   leaderboard; redraw the overconfidence (calibration) curve with the identified models added.
4. Transfer: same models on VOLARE, 40 stocks, 2015-2026, where intraday realised variance is observed,
   so under-estimation can be tested directly (Mincer-Zarnowitz, coverage, MSIS, QLIKE) and by regime.
5. Results and discussion.

**Why**: the professor's framing is calibration, not accuracy. M6 gives an external yardstick and a
documented overconfidence result; VOLARE gives the realised variance that M6 lacks.

## 2. Target variance (decided, 12 Oct 2026)

VOLARE `rv5_ss` is open-to-close (09:30 to 16:05). Returns are close-to-close. Options:

- (a) target = rv5_ss + overnight^2, where overnight = log(open_t / close_{t-1}) from Yahoo.
- (b) target = rv5_ss only, and models forecast open-to-close variance.

**Decision: (a).** Evidence in `notebooks/decisions_2_3.ipynb`, checks 1 and 2.

- Size: mean squared daily return divided by the mean target is 0.99 under (a) and 1.63 under (b);
  by stock, (b) is between 1.20 and 1.98 for every one of the 40. Under (b) a model that is exactly
  right about close-to-close variance would appear to over-forecast by about 60 percent, so the test
  of "too little variance" would measure the missing hours, not the model.
- Cost: the overnight term is one squared return per day, so (a) is noisier. It is about 12 percent
  of the target on a typical day, 1 percent of days carry roughly half of all overnight variance, and
  the log target's standard deviation rises from (b) to (a). Scores that are robust to single large
  days (QLIKE, interval scores) are used; plain squared error is reported only as a robustness column.
- Dividends: the overnight return is measured from the ex-dividend previous close (close minus
  dividend). Without this, the 1,465 ex-dividend nights (1.2 percent of rows) show a median squared
  overnight move 2.5 times a normal night (3.8e-5 against 1.6e-5); with it they match normal nights.
  Total overnight variance changes by 0.3 percent. `config.yaml`: `dividend_adjust_overnight: true`.

## 3. After-close earnings days (decided, 12 Oct 2026)

459 stock-days where the VOLARE close (16:05) differs from the official close (16:00) by more than
1 percent; the flag is exactly that rule and all cases are after-close earnings releases (the ten
largest: NFLX, AMZN, CRM reporting days, e.g. NFLX 19 Apr 2022, 16:00 to 16:05 move -20 percent).
The jump lands in the last five minutes of the VOLARE window and therefore in that day's `rv5_ss`.

**Decision: replace `rv5_ss` by `medrv5` on the flagged days.** Evidence in
`notebooks/decisions_2_3.ipynb`, checks 3 to 6, and the comparison below.

- Attribution: the 16:00 to 16:05 move belongs to the next day's close-to-close return, and under
  decision 2(a) it already enters the target through the next overnight term (the five-minute move
  and the next overnight move have the same sign on nearly all flagged days and are strongly
  correlated). Keeping it in day 0 counts the same news twice.
- Which replacement: day-0 level as a multiple of the stock's normal `rv5_ss`, median over the 459
  days. `rv5_ss` 6.0; `bv5_ss` 3.2 (so bipower variation does not remove the jump, contrary to the
  earlier note); `rv5_ss` minus the squared five-minute move 2.2, and on 79 days that squared move
  exceeds the whole day's `rv5_ss` because subsampling smears the jump, so the subtraction is
  ill-defined; `medrv5` 1.6, next to the 1.5 of the two trading days before the announcement.
- Cost: on ordinary days `medrv5` is 93 percent of `rv5_ss`, so the replaced days run about 7 percent
  low. It touches 459 of 117,280 rows (0.4 percent) and the target's overall size is unchanged
  (squared return over target 1.006 against 0.990 before).
- Day +1 stays as it is in all variants: it is the market's reaction during trading hours.
- The earnings flag is kept as a feature (`earnings_afterclose`) and as a dummy for the regime and
  robustness tables. `config.yaml`: `earnings_days: medrv5`; `keep` and `bv5` remain available for
  the robustness column.

## 4. Forecast origins and horizons (decided)

Monthly origins from 2 Jan 2018 to Aug 2026 (about 104), re-estimation at every origin on an expanding
window, hyperparameters tuned only on data before the origin. Horizons 1 and 20 days. 20 days
matches the M6 window so the same RPS and interval scores apply in both settings.

## 5. Regimes (decided, revisit after exploration)

Calendar regimes listed in `config.yaml` plus VIX terciles over test days. Calendar windows are fixed
before any model is run so they cannot be tuned to results.

## 6. Which M6 methods to reimplement (open)

Candidates with a published description in the IJF M6 special issue (vol. 41, issue 4, 2025):

1. de Vilmarest & Werge, adaptive volatility (AdaVol) for probabilistic forecasting. Team AdaGaussMC,
   5th forecasting, 7th overall. pp. 1514-1520; free preprint arXiv 2303.01855; code
   https://github.com/nicklaswerge/AdaVol. Method: GARCH-type variance recursion with parameters
   updated online by projected AdaGrad (QML loss); returns independent Gaussian with class-specific
   mean; quintile probabilities by Monte Carlo; weights by SGD on expected IR. Daily prices only.
   -> Directly a variance model, so it sits next to GARCH(1,1) in every table. First pick.
2. Vilar, quasi-average predictions and regression to the trend. 5th overall. pp. 1505-1513
   (ScienceDirect S0169207024001341). Method: shrink predictions toward asset-class and temporal
   averages; low-variability forecasts. -> The "do not be overconfident" strategy made explicit; a
   natural foil to the ML models. Second pick.
3. Staněk, hypernetworks and adversarial portfolios. 1st duathlon, 4th forecasting. arXiv 2407.20352.
   Meta-learning: a hypernetwork generates the parameters of a base time-series model, validated on
   M4. -> Heavy to reimplement, no variance model at its core. Optional third, drop first.
4. Catlin, AutoTS, won the investment challenge, pp. 1485-1493. -> AutoML library wrapper; little
   to represent as a model. Not used.
- Supporting: Makridakis, Spiliotis & Michailidis, Avoiding overconfidence (pp. 1395-1403,
  S016920702400102X): symmetric quintile probabilities as a shrinkage benchmark.

The official repo has evaluation code and all submissions, but no team code. Pick methods whose
forecasting step produces a return distribution per asset (so variance and quantiles can be read off),
not only quintile probabilities.

**Team code found (7 Oct 2026), cloned to `external/` (git-ignored, own licences):**

| Repo | Team / rank | Licence | What is there |
|---|---|---|---|
| nicklaswerge/AdaVol | de Vilmarest & Werge, 5th forecasting | GPL-3.0 | One notebook: the online QML GARCH(p,q) recursion (`adavol`) with projected-gradient updates, demo on S&P 500. The M6 pipeline (Gaussian MC, RPS optimisation, portfolio) is NOT included; rebuild from the paper. |
| jmgvilar/M6competition | Vilar, team db21f28b, 5th overall | MIT | Full reproducibility notebook + data; produces the paper's Figures 1-5 (quintile histograms, RPS by strategy, returns, IR). Method fully runnable. |
| sebrad/M6 | SebastianR, 3rd forecasting track | none | R: linear models for the weekly conditional mean, bootstrap covariance from daily data, multivariate t(4) Monte Carlo, rank counting. The cleanest "distribution -> quintile probabilities" pipeline; no licence, so reimplement, do not copy. |
| stanek-fi/M6 | Staněk, 1st duathlon | none | Full R/torch code, unrefactored. Readme states the quintile predictions "predominantly model volatility" and carry little directional information: cite this. |
| aleksei-mashlakov/m6_competition | 16th forecasting | MIT | LightGBM multiclass on 20-day rank with isotonic recalibration. Candidate ML representative with code. |

Validation plan: (1) run Vilar's notebook and check its RPS series against team db21f28b in
`ijf_summary_leaderboard.xlsx`; (2) run `adavol` on one M6 asset and compare the fitted path with
arch's GARCH(1,1); (3) use sebrad's bootstrap-covariance + t Monte Carlo as the common
"distribution -> ranks" step for every model in the M6 setting.

**AdaVol rebuilt from the papers and checked (12 Oct 2026).** Code: `src/thesis/models/adavol.py`.
Checks: `notebooks/adavol_vs_authors.py`, `notebooks/adavol_m6_check.py`.

- With the notebook's three implementation choices switched on, the rebuild reproduces the authors'
  parameter paths on the S&P 500 (19,183 days, 1950-2026) to 4e-15.
- The (S&P 500 demo) notebook departs from Table 1 of the paper in three places: the initialisation, which estimate
  feeds the variance forecast (theta_{t-1} instead of theta_t), and the projection (off by one in the
  threshold, so it lands inside the constraint set). Only the initialisation matters: beta after ten
  years is 0.69 with the notebook's and 0.30 with Table 1's; at the end of the sample 0.82 and 0.79.
- Cause: with the published learning rate 0.1 the first steps move each parameter by 0.1, so the path
  depends on the first few returns for thousands of days. Starting 1, 5 or 21 days later moves beta at
  the end of 1959 from 0.30 to 0.54, 0.79, 0.43. A learning rate of 0.03 removes most of this.
- 40 stocks, one day ahead, from 2018: mean QLIKE 0.475 (notebook version), 0.473 (Table 1), 0.451
  (Table 1 with learning rate 0.03); GARCH(1,1) fitted once on the whole sample 0.425. The two versions'
  variance forecasts differ by 2 percent on average, so the choice between them is immaterial here.
- M6: the scoring code reproduces the leaderboard RPS of team b1002bc9 (AdaGaussMC) exactly, 0.15692.
  The forecasting step as the paper describes it (independent assets) gives 0.1582 and probabilities
  that correlate 0.32 with the team's submissions. With a 250-day correlation matrix: 0.1561 and 0.76.
  The submissions were not produced with independent assets and cannot be reproduced exactly from the
  paper. For the RPS the dependence assumption matters about forty times more than the AdaVol version.
  [Superseded 25 Nov 2026, next block: the submissions were independent Gaussians, on market-demeaned
  returns. The 0.32 came from modelling raw returns; the correlation matrix partly stood in for the
  demeaning.]

**AdaVol's M6 code found and checked (25 Nov 2026).** gitlab.com/JdeVilmarest/m6-ijf (June 2024, no
licence; cloned to `external/JdeVilmarest_m6-ijf`): `Scripts/main.R`, `utils.R`, `adavol.ipynb`, the data,
and the 12 submissions (identical to the organisers' file for b1002bc9). Checks:
`notebooks/adavol_m6_repo_check.py` (M6: input, recursion, volatility file, submissions, variance level)
and `notebooks/adavol_m6_on_volare.py` (the VOLARE table below); both run the team's notebook from
`external/`, nothing is copied.

What was actually run:

1. Input: each asset's daily log return minus the equal-weighted mean return of the 50 stocks that day.
   Ranks are unchanged by a common shift, so this strips the common factor before the assets are
   treated as independent. (`main.R` builds a class-demeaned `logret_norm2` but writes `logret_norm` to
   `logret_norm2.csv`; a constant per asset, immaterial.)
2. `adavol.ipynb`, per asset, in raw decimal units: drop returns with |r| >= 4 sd (whole-sample sd) and
   zero returns; start theta at 0.1 per alpha, 0.9 per beta, scaled to sum 1 (on the boundary); choose
   (p, q) in {1..5}^2 by the highest D'Agostino normality p-value of x_t / sigma_{t+1|t} (shifted a day:
   the divisor already contains x_t^2); forecast with theta_t, as Table 1 (the demo used theta_{t-1}).
   The gradient denominator is 2 sigma^4 + 1e-8; on decimal returns 1e-8 is as large as 2 sigma^4, so
   the estimates depend on the units (on their input IVV ends at alpha 0.12, beta 0.82 in decimal units
   and 0.21, 0.73 in percent; mean |log ratio| of the variance paths 0.08 to 0.30). For p >= 2 the
   first p-1 forecasts index past the start and read the last returns of the sample. Only 7 of 100
   assets get (1, 1); 72 get a different order if the returns are in percent.
   Check: the notebook's recipe rebuilds `sigma_norm2_opt.csv` to 1e-13 on every asset and day. With the
   eps neutralised (returns in percent) `thesis.models.adavol` reproduces the notebook's theta path to
   1e-6 or better (AMZN 1e-9, SHY 1e-7, IVV 1e-6; x0 = first return, theta0 = (0.1, 0.9),
   forecast_with = "updated", the notebook's projection).
3. `main.R`: independent N(class mean of 4-week demeaned returns over 2015 to Dec 2020, 20 sigma^2);
   VXX bootstrapped from its own 4-week returns; probabilities by Adam on the expected RPS (1,000 steps
   of 100 draws), columns rescaled to mean 0.2. A correlation matrix enters only the portfolio weights.
   Check: from their sigma file, submission 12 (the repo's state) is rebuilt with correlation 0.998
   (mean |dp| 0.003); plain Monte Carlo rank frequencies give 0.993. All 12: 0.95, RPS 0.1570 to 0.1571
   depending on the simulation, against 0.15692 (the file's order choice and cut-off use data to Jan 2023,
   hence the earlier gaps).
   Month by month (`notebooks/m6_methods_tutorial.ipynb`, 26 Nov): nine of twelve submissions above 0.95;
   submission 11 is not reproduced (0.67). There the stocks' probabilities still follow the file's
   volatilities (rank correlation 0.99), the funds' do not (0.37), and the submission differs from the
   team's own 10th and 12th (0.58, 0.60): the funds were handled differently that month, cause unknown.
   Ruled out (26 Nov): a shifted, alphabetical or reversed fund order; volatilities from another date;
   raw or differently demeaned fund returns; odd data near the date; and the monthly re-run of the
   recipe (on data up to 9 Dec 2022 it gives the file's volatilities, rank correlation 0.99). The
   repository is a single commit of June 2024 and its script only produces submission 12.
   Its RPS is within 0.0015 of the rebuild's.
   By asset class (26 Nov, `by_class` in `evaluate/m6_replication.py`, table
   `manuscript/tables/m6_adagaussmc_by_class.md`, appendix): in submission 11 the rebuild correlates
   0.84 with the stocks, 0.48 with the 37 equity funds, 0.68 with the 9 bond funds and 0.98 with the 3
   commodity funds. The rank correlation between the submitted probability of an extreme fifth and the
   file's volatility is 0.99 for the stocks, 0.48 for the equity funds and 0.03 for the bond funds; in
   the other eleven submissions it is never below 0.89, 0.89 and 0.82. So the difference is in the
   equity and bond funds, and the stocks' lower correlation is a knock-on of ranking all 100 assets
   together (their ordering is intact). Within the equity funds the US sector funds (XLK, XLF, XLY,
   XLI, XLB, ...) were submitted with far more weight at the ends than their volatilities imply and
   several European funds with less; IVV is unchanged. What was done instead is still unknown.
   **Cause found (logged 8 Dec 2026).** In submission 11 the returns of assets 58 to 99 in the team's
   order (EWJ to XLB: 42 funds, all but the first seven and VXX) were paired with the market mean of
   the next trading day, r_{i,t-1} - m_t. The misalignment removes the common factor badly and
   inflates the demeaned variance of those funds (median factor 2.3 with the published AdaVol,
   range 0.8 to 14). Found in another session, which reports that the team's recipe on the shifted
   input lifts the correlation with the submission from 0.675 to 0.989; that figure was not re-run
   here. Checked independently here on 8 Dec with two approximations (one-off scripts, not in the
   repo): published AdaVol (Table 1) on the shifted input, 0.571 -> 0.894 (submissions 10 and 12
   with the same model: 0.931, 0.935); the team's volatility file with the 42 funds rescaled by the
   Table 1 ratio shifted/unshifted, 0.675 -> 0.944 (equity funds 0.48 -> 0.93, bond funds 0.69 ->
   0.90, stocks 0.84 -> 0.97). The exact range and direction fit best: led instead of lagged 0.903;
   assets 57-99 0.933; 59-99 0.931; 58-98 0.908; all funds 51-99 0.691; commodity funds left
   unshifted 0.942. The earlier "ruled out: a shifted fund order" concerned the order of the assets,
   not the dates. Consistent with the RPS: a variance error common to a group of assets is barely
   visible in the score (team 0.1569, rebuild 0.1553 for that period). **In the pipeline since 8 Dec 2026.** `config.yaml` m6.replication.adagaussmc.shift (submission 11,
   assets 58 to 99, one day). `m6_replication.py` builds the shifted input (`shifted_input`), runs the
   team's own recipe on the 42 funds by executing the notebook's functions from `external/`
   (`_team_recipe`; one unshifted asset is recomputed as a control and must give back the team's file
   to 1e-10) and caches the result in `data/processed/m6_adagaussmc_sigma_shift_s11_a58-99_l1.csv`
   (five minutes, once). Result with the team's full recipe: correlation 0.962 (file: 0.674); stocks
   0.983, equity funds 0.943, bond funds 0.971, commodity funds 0.985; variance of the 42 funds 2.3
   times the file's at the median, up to 9 times; the same on data cut at 9 Dec 2022 (0.962) and
   with the team's optimiser instead of rank counting (0.964). RPS of that period: team 0.1569,
   rebuild from the file 0.1553, with the shift 0.1578. The 0.989 reported by the other session is
   not reproduced; the remaining gap is in a few funds (IEVL.L, INDA, XLF, MVEU.L, SPMV.L, XLK), so
   its exact specification may differ from the one here and should be compared. The market mean is
   taken from the price history in Vilar's repository (against the team's `prices.rds`: median
   absolute difference 3e-8, 99th percentile 5e-4). Design choice: the rebuild in every table stays
   the method as published (0.67 for that period); the shift is a separate check, written to
   `m6_adagaussmc_shift.md` and `m6.adagaussmc.shift.*`, because it is an inference about a slip, not
   part of the team's method. Chapter 5 and the appendix note are updated to it. Not updated: the two
   notebooks, which still say "cause unknown".

Against the paper (arXiv 2303.01855 v2, 3 Jun 2024; sections 1 to 5.1 read). Consistent: Algorithm 1,
independent Gaussians fixed at the submission date (sec. 4.1), VXX from the empirical distribution of its
past returns, Adam on the expected RPS with mini-batches of 100 and step O(1/sqrt(k)) (sec. 4.2),
correlations only for the investment decision. Not in the paper: the market demeaning (sec. 4.1 says
AdaVol runs on class-demeaned returns), the 4-sd filter, dropping zero returns, the (p, q) search, the
M6 starting values, the column rescale to 0.2. So the paper alone cannot reproduce the submissions; the
repo can. All of it ran in real time, so the team's M6 scores carry no look-ahead. Look-ahead arises
only when the recipe is replayed on past data, as on VOLARE below.

In M6 the AdaVol version does not matter, the input does: on their demeaned input every variant scores
RPS 0.1569 to 0.1571, within simulation noise of each other (Table 1 as in our module: 0.1569,
correlation 0.90 with the submissions).

On VOLARE it matters a great deal. 40 stocks, one day ahead from 2018-01-02, cut-off and order search on
pre-2018 data only (decision 4):

| AdaVol variant | QLIKE | QLIKE covid | realised / forecast | days forecast < realised |
|---|---|---|---|---|
| Table 1 (current row) | 0.459 | 1.11 | 1.18 | 28% |
| M6 notebook, (1, 1), decimal returns | 0.435 | 0.65 | 1.14 | 29% |
| same, returns in percent (eps inert) | 0.462 | 1.14 | 1.18 | 28% |
| + drop \|r\| >= 4 sd | 0.604 | 2.89 | 1.70 | 43% |
| + (p, q) search = the M6 recipe | 0.607 | 2.94 | 1.69 | 43% |
| exactly the notebook (whole-sample cut-off and order; look-ahead) | 0.498 | 1.42 | 1.46 | 36% |

The eps gain is an accident of units (it shrinks the gradient in calm periods, so the parameters learn
from turbulent days) and points the same way as the smaller learning rate above. The 4-sd filter keeps
crash days out of the recursion and makes the forecast under-estimate the variance, whichever cut-off is
used. It cannot be seen in the M6 score, which is the thesis's argument in one example.

The submitted volatilities were on the low side in M6 too. Periods 1 to 11 (the data end on 6 Jan 2023),
99 assets, forecast 20 sigma^2 at the submission date against the realised sum of squared demeaned daily
returns: their volatility file gives realised/forecast 1.10, forecast too low in 42% of asset-periods,
QLIKE 0.267; Table 1 on the same input 0.90, 36%, 0.288. For periods 1 to 10 the file's order and
cut-off use data to Jan 2023, so this is close to, not exactly, what the team had live. Ten percent too
low in a year without a crash, and the RPS cannot register it.

**Proposal for Nicolò (25 Nov 2026; status: proposed, awaiting his answer).** One AdaVol throughout: the
published algorithm (Table 1), i.e. the current `adavol` row, in every VOLARE table, figure and test,
and in the M6 chapter (there every variant scores the same). The team's variant appears once, in a side
table generated by the pipeline into `manuscript/tables` (every manuscript number is generated): the
one-day-ahead ladder on VOLARE (Table 1, + the gradient constant, + the 4-sd cut, + the (p, q) search),
with the cut-off and the order re-estimated monthly on the expanding window like every other model's
parameters (decision 10), cited in one paragraph: the cut is harmless for ranking and makes the
volatility forecast too low. Why not a full second row: it would let a choice made for ranking stand for
the method, and the side table carries the evidence without a 20-day forecast for general (p, q) or
calibration scores. Subtracting the stocks' daily mean is not an AdaVol choice; it belongs to the common
"distribution -> ranks" step of the M6 pipeline (Milestone 2, item 1).

**The replication as a module and a chapter (26 Nov 2026).** `src/thesis/evaluate/m6_replication.py`
(`make m6-replication`, about five minutes, tests in `tests/test_m6_replication.py`) rebuilds the three
methods at the 12 dates and writes every table, the figure and every number quoted in chapter 5
(`manuscript/tables/m6_*.md`, `fig_m6_replication`, `_variables.yml` section `m6`, quoted with the
`var` shortcode). Settings in `config.yaml` under `m6.replication`. `notebooks/m6_methods_tutorial.ipynb`
is the step-by-step version of the same checks. A rebuild is judged by the correlation of the 500
probabilities per period with the submission (same forecast?) and by the RPS of both (same
performance?); the correlation is the stricter test. The shading in the figure marks the periods the
released code belongs to: SebastianR states submissions 8 to 12 in his README; AdaGaussMC's data files
end at submission 12 (our reading, not a statement of the team); Vilar names none.

The teams' own R code was also run for submission 12 (`notebooks/m6_original_code_month12.Rmd`, which
calls `notebooks/r/run_adagaussmc_month12.R` and `run_sebastianr_month12.R`; results in
`outputs/m6_original_code/`, read by the module into `m6_own_code.md`). AdaGaussMC's `main.R` gives the
submission back at correlation 0.998 (it sets no seed). SebastianR's code runs after three adjustments
that are not changes of method (his private path to the universe file; data.table 1.17, because 1.18
changed `frollapply`; `qs` from a dated CRAN snapshot) and on prices downloaded today (97 of 100 M6
assets, 565 of 732 and 335 of 431 extra tickers): correlation 0.98, 0.995 with the direction removed,
0.82 for the direction alone. SebastianR's direction is small and worth nothing over the year: his
submissions with the direction averaged out score 0.1566 against 0.1565, with single periods moved by
up to 0.004 either way; this is why the rebuild without his mean model matches his score.

**Vilar checked against the team's submissions (12 Oct 2026).** Check: `notebooks/vilar_m6_check.py`.
The notebook redraws the paper's figures on its own date grid and does not output the submissions, so
its forecasting rule (cell 9) was applied at the 12 M6 submission dates. The "mixed" rule (half the
asset's own quintile frequencies, half its class's) correlates 0.975 with what team db21f28b submitted,
0.995 for submissions 10-12, and scores 0.15705 against the team's 0.15729 (reproduced exactly from
the submissions). Submissions 1-9 fit a slightly lower weight on the asset's own history (about 0.4),
so the rule was still being adjusted early in the competition. Checked again on 26 Nov by
executing the team's own notebook cells (MIT licence) from the clone, which is at the remote's HEAD:
its 20-day grid falls exactly on the 12 submission dates, its "mixed" output differs from our rebuild
by at most 2e-4 in any probability, and it gives the same correlations month by month (0.96 to 0.98
for submissions 1-9, 0.995 to 0.996 for 10-12). The method yields quintile
probabilities only, no variance, so it enters the M6 chapter and not the VOLARE tests.

**SebastianR checked against the team's submissions (12 Oct 2026).** Check: `notebooks/sebrad_m6_check.py`.
The published code is the final version, used for submissions 8-12. Its covariance, sampling and rank
steps were rebuilt with the mean set to zero (the mean model, a stack of linear models on weekly data
for several hundred extra tickers, was not): three-year sample covariance of daily log returns,
bootstrapped; multivariate t(4) with that matrix unscaled, so the simulated variance is twice the
sample variance; rank counting. Correlation with what team 7cb34dbb submitted: 0.99 for submissions
8-12 and 0.97 for 1-7 (the first submission is the outlier, 0.88); with the direction folded out 1.00
and 0.98. RPS of the rebuild 0.1562 to 0.1564 depending on the simulation run, against the team's
0.15649 (reproduced exactly). The team's forecasts carry little direction (mean |Rank5 - Rank1| 0.02),
so a zero-mean model with a historical covariance reaches the top of the forecasting leaderboard.
A common scale factor cannot change ranks, so the doubling of the variance is invisible in M6 and only
testable on VOLARE.

**SebastianR's simulation design as in his code (decided 7 Dec 2026).** `config.yaml` m6.replication
.sebastianr is now `resamples: 10000, draws_per_resample: 1`, the design of the published script; it was
1,000 x 10, chosen for speed. Reason: one departure fewer to defend, and the speed argument does not
hold. Timed on submission 12: 47 s for 10,000 x 1 against 49 s for 1,000 x 10 (the random draws, not
the covariances, take the time). The two designs give the same forecast: correlation 0.997, mean
absolute difference in a probability 0.0043, largest 0.018; two runs of the old design with different
seeds differ by 0.997, 0.0046, 0.022. After `make m6-replication` (16 minutes): rebuild RPS 0.15634
(was 0.15646; team 0.15649), correlation with the submissions 0.980 overall and 0.993 for submissions
8 to 12, both unchanged; the calibration table (`m6_calibration.md`) is unchanged. The AdaGaussMC
columns move in the fourth decimal because the module draws from one random stream. The only
departure left from the author's code is the zero mean (and clipping in place of `nearPD`).
`notebooks/m6_methods_tutorial.ipynb` still uses 1,000 x 10 and its comment "a tenth of the time" is
not borne out by the timing above; to correct when the notebook is next run. Its numbers are not used
in the manuscript.

**The two price sources agree (checked 7 Dec 2026).** The rebuilt forecasts (SebastianR, Vilar) read
the long history in Vilar's repository (`external/jmgvilar_M6competition/data/AdjClose.csv.gz`, adjusted
closes from Yahoo Finance per its README, 2000 to Oct 2023), because the organisers' `assets_m6.csv`
covers only 31 Jan 2022 to 17 Feb 2023; outcomes and scores use the organisers' file alone. On the 273
days and 100 assets both cover, daily log returns agree: median absolute difference 1.6e-6, 99th
percentile 1.0e-4, largest 0.020; correlation per asset median 1.0000, lowest IEAA.L 0.974, EWL 0.992,
SEGA.L 0.997. Price levels differ (median ratio 1.011, 42 percent of prices within 1 percent), as
expected of dividend-adjusted series downloaded on different dates; the methods use returns only. To
state in the data chapter (M6 universe). One-off check, not yet a script.

Further public code in the forecasting top 10 (not cloned): danielweitzenfeld/m6_public, 1st place,
Bayesian dynamic factor model in PyMC with a Student-t scale per asset driven by last week's
volatility and an earnings dummy; no licence. miguel-data-sc/FinQBoost, 2nd place, boosting straight to
quintile probabilities, no variance.

Open: which AdaVol the thesis reports (Table 1 as published; learning rate tuned on pre-origin data as
a robustness row; since 25 Nov the proposal above: Table 1 throughout, the team's variant in one side
table). The common
"distribution -> ranks" step must carry correlation, or, as AdaGaussMC did, work on returns with the
common factor removed; `notebooks/adavol_m6_check.py` still uses class-demeaned raw returns.

## 7. Bloomberg (decided)

Not a dependency. All models run on VOLARE + Yahoo. Implied volatility, if it arrives, becomes one
extra feature block and one robustness table.

## 8. What gets cut first if time runs short (decided)

1. Neural network with distributional output. 2. Fourth M6 method. 3. VIX-tercile split (keep calendar
regimes). The M6 replication chapter is now core and is not cut.

## 9. Target variable, by horizon and setting (decided, 12 Oct 2026)

The daily truth is fixed by decisions 2 and 3: `rv_target_t = intraday_t + o_t^2`, with `intraday_t` =
`rv5_ss` (or `medrv5` on the 459 after-close earnings days) and `o_t` the dividend-adjusted overnight
return. Everything below derives from it. Built by `src/thesis/features.py`.

**VOLARE setting (40 stocks, 2015-2026).**

- `y_h1  = log( rv_target_{t+1} )`: the log of tomorrow's variance.
- `y_h20 = log( mean of rv_target over t+1 .. t+20 )`: the log of the *average daily* variance over the
  next 20 trading days, as in the HAR literature (Corsi 2009; Christensen et al. 2023). Not the sum.
- The variance of the 20-day cumulative return, which the interval and coverage scores need, is the
  sum of the daily variances, i.e. 20 times the average (daily returns are treated as uncorrelated;
  the cross term was measured at +0.1 percent of the stick). So a model forecasts the average and the
  scoring code multiplies by h before building return intervals.
- Models work on the log scale because the variance spans four orders of magnitude. A model that
  forecasts the log must state how it returns to the variance scale: the plain exponential gives the
  conditional median of the variance, which is below its mean, and the gap grows with forecast
  uncertainty. Each model records its retransformation (none, or the residual-variance correction
  exp(mu + s^2/2)) in the forecast table's `model` name, because this is one of the candidate causes of
  machine-learning overconfidence (hypothesis on the training objective).

**M6 setting (100 assets, 2022-2023).** No intraday data, so the truth for the 20-day window is the sum
of squared daily log returns over the window (close-to-close, from the organisers' price file). This
is a noisier proxy than VOLARE's, which is why the M6 chapter carries the external yardstick (RPS,
calibration curve) and the VOLARE chapter carries the variance inference.

**Scoring.** Accuracy losses (QLIKE, MSE) compare the variance forecast with the realised variance on
the variance scale, never on the log scale (Patton 2011). Calibration scores (coverage, interval
score, PIT) compare return quantiles derived from the variance forecast with the realised h-day return.

## 10. Benchmark model specifications and the forecast schedule (decided provisionally, 16 Nov 2026)

Set when the benchmark models and the rolling-origin driver were written (`src/thesis/models/`,
`src/thesis/evaluate/rolling.py`). Each point is a choice Nicolò may want to change; none is costly to
change because every model writes the same table and the driver reruns in minutes.

**Forecast schedule (the reading of decision 4).** Parameters are re-estimated at the first trading
day of every month from January 2018 (104 fit origins, expanding window). Between two fit origins the
parameters are held fixed and a forecast is issued on every trading day with the data up to that day.
So the test set has about 2,170 one-day forecasts per stock and model, not 104, and the regime
windows hold enough days to be read (the covid window has about 95, not 5). The 20-day forecasts of
consecutive days overlap, so their errors are correlated and every test on them uses HAC standard
errors (Mincer-Zarnowitz; Diebold-Mariano when added). The table records both dates: `origin` (the
day the forecast is made) and `fit_origin`. Rationale: Hewamalage, Ackermann & Bergmeir (2023) and
the course notes in `notes/ffds_course_assessment.md`; it is how a forecaster would run these models.

**`var` is the variance of the h-day cumulative return**, the sum of the h daily variance forecasts,
as the contract in `models/base.py` says. The realised counterpart is the sum of `rv_target` over the
h days (`realised.parquet`). This is h times the average of decision 9, so QLIKE, which is invariant
to a common scale, is unchanged by the choice; it matters only for the return intervals, which need
the cumulative variance.

**Naive**: the mean of `rv_target` over the last 22 trading days, times h.

**GARCH(1,1) and GJR-GARCH(1,1,1)**: `arch`, constant mean, Student-t innovations with the degrees
of freedom estimated, maximum likelihood on returns in percent. One-day quantiles are analytic. The
20-day variance is the analytic sum of the daily forecasts; the 20-day return quantiles come from
2,000 simulated paths of the fitted model (`config.evaluation.n_sims`, seeded), because the sum of
twenty t shocks with changing variance has no closed form. Analytic variance and simulated quantiles
differ by Monte Carlo error only.

**HAR** (Corsi 2009): OLS of `y_h` on the 1-, 5- and 22-day averages of log `rv_target`, one
regression per stock and horizon, on the rows whose target is fully observed at the fit origin
(t + h <= fit origin). Two rows are written from the same fit: `har` = h exp(mu + s^2/2), the
conditional mean under normal residuals, and `har_median` = h exp(mu), so the retransformation gap of
decision 9 is visible in every table.

**AdaVol**: WW Table 1 as published (theta0 = (0.05, 0.90), eta = 0.1), one online pass per stock, no
re-estimation. The h-day variance is the closed-form sum of the GARCH recursion with theta frozen at
the origin. Which AdaVol the thesis reports is still the open point of entry 6; the config holds the
choice.

**Return shape for variance-only models** (naive, HAR, AdaVol): normal, `config.models.<m>.dist`. This
is the authors' choice for AdaVol (de Vilmarest & Werge 2025) and the simplest for the others; it
means the calibration comparison against the GARCH-t rows mixes two effects, the variance forecast and
the tail shape. To separate them a later run sets every model to the same shape (all normal, or all t
with a common df) as a robustness table. Open.

**Aggregation of scores**: per stock and horizon, the mean over forecast days; then the mean across
the 40 stocks (`run_scores.py`). The pooled regression (Mincer-Zarnowitz) uses all rows with HAC
standard errors. QLIKE is also reported relative to GARCH(1,1), the Hansen & Lunde (2005) yardstick.

## 11. The machine-learning representative: LightGBM (decided provisionally, 16 Nov 2026)

`src/thesis/models/lightgbm_model.py`, config `models.lightgbm`. Gradient-boosted trees are the
method that won M5 and the standard ML choice for tabular forecasting (Bergmeir's course, part 2.06);
Christensen et al. (2023) and Zhang et al. (2024) use them for realised variance.

- **Pooled across the 40 stocks** (a global model, Montero-Manso & Hyndman 2020): one model per
  horizon on all stock-days, with the stock's expanding mean of log rv as a feature so the model
  knows each stock's scale. GARCH and HAR are per stock; the pooled HAR row (entry 12) separates the
  pooling gain from the nonlinearity gain.
- **Direct forecasting**: one model for h = 1 and one for h = 20, target `y_h` of decision 9.
- **Two targets, both reported.** `lgbm`: the log level. `lgbm_ratio`: the log ratio to the last 22
  days, prediction added back. A tree's leaves average training targets, so a level model trained
  before a crisis cannot forecast variance above what it has seen (tree saturation); the ratio target
  is stationary and removes that ceiling. The gap between the two rows in the crisis regimes measures
  the mechanism.
- **Number of trees** by early stopping on the last 250 trading days before each fit origin, with an
  h-day gap so no validation target overlaps a training row; the model is then refitted on all
  training rows with that number of trees. The other hyperparameters are frozen in the config
  (learning rate 0.03, 15 leaves, min 100 rows per leaf, 80 percent feature and row subsampling, L2
  1.0), not tuned, so that the ML row is not favoured by a search the classical rows did not get.
  Nothing after the fit origin is used (tested with the no-leakage test of the driver).
- **Retransformation** as for HAR: `*_median` = h exp(mu); the unsuffixed row = h exp(mu + s^2/2) with
  s^2 the validation residual variance (out of sample, unlike HAR's in-sample s^2, because boosted
  trees fit their training rows too closely).
- **Features** (all through day t): log rv averages over 1, 5, 22 days; signed semivariances and the
  quarticity (day t); market realised variance averages; log VIX; yesterday's return and its negative
  part; jump share; weekday; the after-close earnings flag; the expanding mean of log rv.
- **Return shape**: normal, as the other variance-only models (entry 10, open).
- Re-estimated at every monthly fit origin like the other models; one pooled fit takes seconds.

## 12. Pooled HAR, the bridge row between HAR and LightGBM (decided, 16 Nov 2026)

`src/thesis/models/har_pooled.py`, config `models.har_pooled`. The HAR regression of entry 10, fitted
once on all 40 stocks stacked instead of once per stock. Rows `har_pooled` and `har_pooled_median`.

**Why.** The LightGBM-vs-HAR comparison of entry 11 changes two things at once: LightGBM is pooled and
nonlinear, HAR is per stock and linear, so the QLIKE gap (0.789 against 0.870 relative to GARCH at
h = 1) cannot be attributed to either. With the pooled linear row the gap splits into a pooling effect
(`har` -> `har_pooled`) and a nonlinearity effect (`har_pooled` -> `lgbm`), measured on the same data,
the same schedule and the same loss. It also carries the h = 20 result, where `lgbm` (1.028) loses to
`har` (0.935): if the pooled row sits near 1.03 the cost is pooling, if it sits near 0.935 the cost is
the nonlinearity. Pooled linear regression with long lags placed 19th in M5 (Bergmeir's course, part
2.01; `notes/ffds_course_assessment.md` item 4). A global model is a different claim from a nonlinear
one and the model chapter states them separately.

**Stock scale.** Per stock the intercept absorbs each stock's volatility level; one shared intercept
cannot. On the log scale a level difference is an additive shift and the regressors are log rv of the
same stock, so a model with b1 + b5 + b22 = 1 would be exactly scale-free; the fitted sum is below 1
(mean reversion), so some level dependence survives. Two options:

- (a) add the stock's expanding mean of log rv (`log_rv_expanding`) as a fourth regressor;
- (b) stock fixed effects, i.e. 40 intercepts.

**Decision: (a).** It is the feature the pooled LightGBM already receives (entry 11; course item 5), so
the pooled HAR becomes the literal linear counterpart of the LightGBM feature set restricted to the
HAR lags, and the `har_pooled` -> `lgbm` step isolates the functional form. (b) reintroduces 40
stock-specific parameters, so it is no longer the pooled end of the ladder and the pooling effect would
no longer be what the step measures; it stays available as a robustness row (`scale_feature: false`
plus dummies) if a reader asks for it. Parameters along the ladder: `har` 4 per stock (160 in all),
`har_pooled` 5, `lgbm` several hundred trees.

**Everything else follows entry 10 unchanged**, so that `har` and `har_pooled` differ in exactly one
thing: OLS at every monthly fit origin on the rows whose target is fully observed by then
(t + h <= fit origin, now on the global trading-day index of the balanced panel), expanding window, no
hyperparameter tuning (OLS has none to tune, which is also why this row cannot be accused of the
search the classical rows did not get), the in-sample residual variance for the retransformation
(`har_pooled` = h exp(mu + s^2/2), `har_pooled_median` = h exp(mu)) rather than LightGBM's validation
residuals, and a normal return shape. One fit per window and horizon on about 80,000 rows.

**Evidence (16 Nov 2026).** One run, 166 s, `--models har_pooled`; the VOLARE forecast table now holds
twelve model rows (2,089,920 forecasts). QLIKE relative to GARCH(1,1), from
`manuscript/tables/scores_volare.md`:

| horizon | `har` (per stock) | `har_pooled` | `lgbm` | pooling effect | nonlinearity effect |
|---|---|---|---|---|---|
| 1  | 0.870 | 0.869 | 0.789 | -0.001 | **-0.080** |
| 20 | 0.935 | 0.922 | 1.028 | **-0.013** | **+0.106** |

- At h = 1 pooling is worth nothing (0.870 against 0.869): with about 2,170 pre-origin rows per stock
  for four parameters there is no data-scarcity gain to collect, which is the condition under which
  global models pay (Montero-Manso & Hyndman 2020). The entire LightGBM advantage at h = 1 is the
  functional form, not the 40-fold training set.
- At h = 20 the two effects point in opposite directions: pooling helps a little (not significantly,
  see below) and the nonlinearity costs ten times as much as pooling saves. `har_pooled` is the best model in the table at h = 20 on
  QLIKE (0.922) and on MSE (154.3 against 158.0 for `har`, 175.8 for `lgbm`), with five parameters.
  So the h = 20 failure of LightGBM is overfitting of the 20-day target by the trees, not the pooling.
- The pooling step is not statistically significant at either horizon: Diebold-Mariano of
  `har_pooled` against `har` on the cross-sectional mean QLIKE gives +0.21 at h = 1 and +0.49 at
  h = 20 (decision 13), so the honest statement is that pooling buys nothing measurable here, at
  h = 20 included. The nonlinearity step is significant both times and in opposite directions:
  `lgbm` against `har_pooled` is -6.02 at h = 1 and +2.34 at h = 20.
- Pooling also improves the Mincer-Zarnowitz slope, 0.970 -> 0.984 at h = 1 and 0.933 -> 0.960 at
  h = 20, and `har_pooled` has the coverage closest to nominal of any row at h = 20 (0.904 / 0.944 /
  0.979 against 0.90 / 0.95 / 0.99). Sharing one rule across the panel appears to damp the
  stock-specific estimation noise that the per-stock fit carries into the tail of the distribution.
- The fitted rule is stable across the 104 windows: the three HAR lag coefficients sum to 0.897 at
  h = 1 and 0.70 at h = 20 (the mean reversion the single shared intercept cannot absorb is taken up
  by the scale feature), with in-sample residual variance 0.43 and 0.35.

## 13. Results figures and the Diebold-Mariano test (decided, 16 Nov 2026)

`src/thesis/evaluate/figures.py` (figures and the DM table), `src/thesis/evaluate/style.py` (one
palette and one set of matplotlib settings), `evaluate/scores.py` (`diebold_mariano`,
`newey_west_var`). Run with `make figures`. Everything is rebuilt from `forecasts.parquet` and
`scores.parquet`, so no number in the manuscript is typed by hand.

**The Diebold-Mariano construction.** The 20-day forecasts of consecutive origins overlap and the 40
stocks move together, so a test on the pooled 2.1 million rows would be wrong twice over. The loss
difference is therefore averaged across the 40 stocks at each origin first, which leaves one series
of about 2,170 daily differences and takes the cross-sectional dependence out of the problem
altogether; that series is then tested with Newey-West standard errors and 20 lags, the same lag
length decision 10 uses for Mincer-Zarnowitz. The loss is QLIKE. Benchmarks: GARCH(1,1), the Hansen
and Lunde yardstick, and the pooled HAR, the best model in the table. Averaging first is the
conservative reading of the cross-section: it tests whether a model beats another *on the average
stock-day*, not whether it does so for some stock. A per-stock version with a panel correction is a
Milestone 3 robustness row if a reader asks for it.

**What the figures show** (`manuscript/figures/`, PDF for the Quarto PDF and PNG for the docx):

- `fig_ladder` the pooling and nonlinearity steps of entry 12, as deviations from GARCH(1,1).
- `fig_qlike_regime` QLIKE relative to GARCH by calendar regime and VIX tercile, a model-by-regime
  grid, so a heatmap, with the diverging pair centred on the GARCH rule.
- `fig_coverage` empirical minus nominal coverage at the 90, 95 and 99 percent levels.
- `fig_mz_beta` the Mincer-Zarnowitz slope with its 95 percent HAC interval, against the line at one.
- `fig_mz_calibration` mean log realised against mean log forecast by forecast decile, for GARCH,
  pooled HAR and LightGBM, with the 45-degree line.

**Choices inside the figures that a reader could question.** (i) The regime figure shows the eight
primary model rows, not the four `_median` rows, which have their own column in the scores table and
their own panel in `fig_coverage`; (ii) the calibration figure shows three models because a
scatter-type chart with more than three series cannot keep its colours distinguishable under
colour-blind simulation; (iii) the heatmap's colour saturates at the 90th percentile of the
deviations, because one cell (AdaVol in covid, 2.07) would otherwise flatten every other cell, and
the printed numbers stay exact; (iv) every line in `fig_mz_calibration` sits below the 45-degree line
by construction, since the mean of the log is below the log of the mean for a right-skewed variable,
so the figure is read for its slope and for how the gap changes across deciles, not for its level.

**The regime windows do not tile the test period.** 325 of the 2,177 test days fall outside every
window of decision 5: 2 Jan to 14 Feb 2020 (31 days) and 1 Jul 2025 to 31 Aug 2026 (294 days, the
most recent fourteen months). They are shown as a column named `other` rather than dropped. Decision
5 is marked "revisit after exploration" and this is the revision it needs: either extend
`post_2023`/add a window for 2025-26, or state in the manuscript that the regime table covers 85
percent of the test days. To be settled with Nicolò before the results chapter is written.

**Two time-series figures added (16 Nov 2026).** The five figures above all collapse time: four
compare models on a model axis and the regime heatmap buckets 2,177 days into seven windows. Two
line charts restore the time dimension, and one of them changes how the h = 20 result reads.

- `fig_loss_over_time` the cumulative QLIKE saved against a benchmark, origin by origin: the same
  loss difference the Diebold-Mariano test averages, left unaveraged, so a steady climb (a persistent
  edge) can be told from a cliff (one episode). Three pairs, the ones the DM table and entry 12 turn
  on. The axis is the forecast origin, so at h = 20 the damage from an episode begins up to twenty
  trading days before the shaded covid band, which is drawn on origin dates.
- `fig_volatility_path` the cross-sectional mean annualised volatility of the 40 stocks, realised
  against three models' one-day forecasts, over the whole test period and zoomed on covid. The
  "look at the data" figure: at the peak realised volatility reaches about 220 percent a year while
  every model tops out between 100 and 118, LightGBM lowest. (Corrected 27 Nov: this was first
  described as the visual form of a Mincer-Zarnowitz slope below one. It is not. The slope
  conditions on the forecast: below one means high forecasts are followed by less-high outcomes,
  so the forecasts lie too far apart. For GARCH at one day the variance ratio is 1.26 in its lowest
  forecast decile and 0.89 in its highest. The figure shows the level in a crisis.)

**What the cumulative figure shows**, cumulative QLIKE saved against GARCH(1,1) at h = 20:

| pair | 14 Feb 2020 | 31 Mar 2020 | 31 Aug 2026 |
|---|---|---|---|
| LightGBM vs GARCH | -5.9 | -39.8 | -18.2 |
| pooled HAR vs GARCH | +6.1 | +1.9 | +50.6 |
| LightGBM vs pooled HAR | -12.0 | -41.7 | -68.8 |

- LightGBM's whole 20-day deficit against GARCH is one episode: roughly level with GARCH for the
  first two years, then about 34 points lost in six weeks, then a slow recovery of about 25 points
  over the following six years. The headline 1.028 is a six-week event, not a standing weakness, and
  the results chapter should say so rather than leaving the ratio to carry the claim.
- Against the pooled HAR the deficit is not only covid: LightGBM is already behind before it (-12.0)
  and keeps losing ground afterwards, to -68.8. The pooled HAR dips by only four points through covid
  and then climbs steadily. That is the row the ML model actually has to beat.
- At h = 1 the picture is the opposite and reassuring: LightGBM is +43.7 against GARCH before covid,
  gives back about one point during it and ends at +197.5. The one-day advantage is persistent.
- **The ratio target made the crisis worse, not better.** `lgbm_ratio` was introduced in entry 11 to
  remove the tree-saturation ceiling precisely so that a crisis could be forecast (course item 3).
  Through covid it loses about 61 cumulative points against GARCH where the level variant loses about
  28, and it ends at -63.1 against the level variant's -18.2. The mechanism either does not work as
  argued or is dominated by the extra variance the ratio introduces; this needs a direct look at the
  2020 forecasts before entry 11's reasoning can stand in the manuscript. It is also the likely
  source of the h = 20 MSE blow-up (1391.9) already flagged in the scores table.

## 14. Manuscript structure: eight chapters, one Quarto book (decided, 18 Nov 2026)

`manuscript/` is a Quarto book (`_quarto.yml`), one file per chapter, rendered with `make manuscript`
to PDF and docx. Entry 1's order stands (M6 first, then the transfer); what changes is the cut
between chapters.

| chapter | file | what it must argue |
|---|---|---|
| 1 Introduction | `01_introduction.qmd` | the M6 finding, why ranks cannot see variance, the question |
| 2 Background | `02_background.qmd` | target, three model families, accuracy against calibration, M6 |
| 3 Data | `03_data.qmd` | decisions 2, 3, 5; the target is a construction and both choices are tested |
| 4 Methods | `04_methods.qmd` | the forecast-table contract, each model's training loss, ranks step, scores [restructured by entry 18: two stages, ranks step dropped] |
| 5 M6 replicated | `05_m6_replication.qmd` | three methods identified; a doubled variance still tops the leaderboard |
| 6 Accuracy on VOLARE | `06_accuracy_volare.qmd` | the ladder, horizon, DM, the covid episode |
| 7 Calibration on VOLARE | `07_calibration_volare.qmd` | MZ, coverage with interval scores, regimes, the mechanisms |
| 8 Discussion | `08_discussion.qmd` | the two settings together, limitations |
| Appendices | `90_`, `91_`, `92_` | robustness rows, specifications, reproducibility |

**Why these cuts.** (i) The title question is about calibration and the old skeleton listed it as one
line inside "Transfer"; accuracy (which models get volatility right) and calibration (overconfidence)
are different questions and get a chapter each. (ii) There was no background chapter. (iii) "Model
representation" came before "Data", so the models were described before the target they forecast
was defined; now data, then methods. (iv) The mechanisms (tree saturation, log retransformation,
training-loss mismatch, the ratio target) live in chapter 7 where they are tested, so the discussion
stays short. (v) The scale-invariance finding of entry 6 (a common scale factor cannot change ranks,
so M6 cannot see variance overconfidence) is the bridge between the two settings: stated in chapter
1, proved in chapter 5, used in chapter 8.

**Sized to the schedule.** Chapter 5 is written so that its first three sections stand on the three
validation checks that already exist; the distribution-to-ranks module (Milestone 2 item 1) upgrades
the last two sections rather than gating the chapter.

**Mechanics.** Figures are referenced by stem without an extension; `default-image-extension` picks
PDF for the PDF output and PNG for the docx. Tables are included from `manuscript/tables` with the
`include` shortcode, so no number in the manuscript is typed by hand. The scores table should be
split per horizon with a caption and a `tbl-` label by `run_scores.py` before chapter 6 is written.
Front matter (abstract in English and Portuguese, lists of figures and tables) follows the school
template, still to be checked.

## 15. SebastianR's variance model as a VOLARE row (decided provisionally, 23 Nov 2026)

`src/thesis/models/sebrad.py`, registry name `sebrad`, config `models.sebrad`. Entry 6 found that the
team's simulated variance is twice the sample variance and that this "is invisible in M6 and only
testable on VOLARE". This entry runs that test.

**The model, as in the team's code.** s2 is the sample variance of the stock's daily log returns over
the last three calendar years (moves of 40 percent or more dropped). A daily return is s times a t(4)
draw, not rescaled, so its variance is s2 * 4 / (4 - 2) = 2 s2. The h-day return is the sum of h
independent draws, variance 2 h s2. Two rows from the same estimate: `sebrad` as published and
`sebrad_scaled`, the same shape rescaled so its variance is s2. The gap between them is the doubling
alone. Quantiles of the sum of h t(4) draws are simulated once per horizon (they are the same for
every stock and day up to s).

**Departures from the team's code.** The mean is zero (the mean model is not rebuilt; entry 6 shows
the forecasts carry almost no direction). The covariance is not re-estimated on a bootstrap sample of
days for every simulation; that adds parameter uncertainty to the quantiles and leaves the variance
forecast unchanged. Only the stock's own variance is used; the correlations matter for ranks, not
for one stock's variance.

**Result** (`manuscript/tables/scores_volare.md`, 40 stocks, 2018 to 2026):

| row | h | QLIKE rel. GARCH | log(realised / forecast) | cov90 | cov95 | cov99 |
|---|---|---|---|---|---|---|
| `sebrad` | 1 | 1.720 | -1.124 | 0.952 | 0.975 | 0.994 |
| `sebrad_scaled` | 1 | 1.544 | -0.431 | 0.889 | 0.940 | 0.983 |
| `sebrad` | 20 | 1.658 | -0.847 | 0.966 | 0.983 | 0.994 |
| `sebrad_scaled` | 20 | 1.514 | -0.153 | 0.900 | 0.943 | 0.982 |

- Both rows are the worst variance forecasts in the table at both horizons, behind the naive
  22-day average. A three-year window does not move with the volatility state (Mincer-Zarnowitz
  slope 0.75 to 0.77).
- The published row is **under**confident, not overconfident: its 90 percent interval covers 95 to 97
  percent of outcomes and its variance sits about a factor two above the realised one (the log
  ratio falls by log 2 = 0.69 from the scaled to the published row, as it must).
- The scaled row has close to nominal coverage on average while being a poor forecast day by day.
  Coverage alone would call it calibrated; QLIKE and the Mincer-Zarnowitz slope do not. This is the
  "coverage is gameable" point of the course notes with a number on it.

**What it means for the argument.** A method that finished third of 163 in the M6 forecasting track
contains the worst variance model in the comparison and errs on the side of too much variance. So
(i) the M6 score did not reward getting the variance level right, which is the bridge of entry 14
shown rather than argued; and (ii) the overconfidence M6 measured cannot have been a variance-level
overconfidence for this team, which fits the Makridakis, Spiliotis and Michailidis reading that
wide, shrunk distributions score well. Chapter 5 states it, chapter 7 shows the row.

**Figures (27 Nov).** Both rows are now in the coverage figure, the Mincer-Zarnowitz figure and the
Diebold-Mariano table (`MODEL_ORDER` and `LABEL` in `evaluate/figures.py`). They are left out of the
regime heatmap, which keeps the eight primary rows: a row at 1.5 to 1.7 times GARCH in every cell
would stretch the colour scale and flatten the others.

**Open.** Whether they belong in the main table or
in a separate "M6 methods on VOLARE" table with AdaVol is a question for Nicolò; it also answers
part of the open point "a fourth M6 method or that time on VOLARE".

## 16. Narrative: M6's Hypothesis 7 is about variance, its test is about ranks (proposed, 26 Nov 2026)

**Status: proposed, to confirm with Nicolò.** It changes the motivation given in entry 1 and the role
of chapter 5 in entry 14. Chapter 5 is drafted to it; chapters 1, 2 and 8 are not yet changed.
Discussion notebook: `notebooks/m6_hypothesis7_for_supervisor.ipynb`.

**What the organisers wrote** (Makridakis et al. 2025; text copy `literature/m6.txt`, script
`literature/m6_official/ijf_Hypothesis7.R`). Hypothesis 7: "Teams will be measurably overconfident in
the accuracy of their forecasts, on average. Namely, forecasts will be less dispersed and have smaller
variance than observed in the data." The test (their Figure 12) is a calibration curve of the submitted
quintile probabilities in bins of 0.05, all fifths, assets and periods pooled, for "the 38 teams with
RPS less than 0.16". Above 0.3 the realised frequency is below the stated probability, very low
probabilities come true more often than stated, and the hypothesis is accepted.

**What the reproduction shows** (`evaluate/m6_replication.py`, section 5 of `main`; tables
`m6_calibration.md`, `m6_calibration_curve.md`; figures `fig_m6_calibration`, `fig_m6_calibration_teams`).
163 active teams with all 12 submissions; 38 below 0.16, 100 above, 25 with 0.2 throughout. Each curve
is summarised by the least-squares slope of realised frequency on stated probability, both measured
from 0.2 (1 calibrated, below 1 too extreme, 0 no information); intervals from resampling the 12
periods. The slope is our summary, the organisers report only the curve.

- The 38 tested teams: pooled slope 0.77 (0.67 to 0.89). Between 0.10 and 0.30, where 90 percent of
  their probabilities other than 0.2 lie, the curve is on the diagonal; 1.9 percent are above 0.35
  and 0.3 percent above 0.5, and those bend the curve.
- The 100 teams left out: slope 0.06 (0.05 to 0.07); a stated probability of about 1 came true in 21
  percent of the cases. The overconfidence M6 documented is mild where it was tested and severe
  where it was not.
- Team by team, the 38: median slope 0.91, 27 below 1. The three rebuilt methods: Vilar 0.98 (0.86 to
  1.09), SebastianR 0.91 (0.82 to 1.00), AdaGaussMC 1.00 (0.86 to 1.14). Close to calibrated in the
  organisers' sense.
- Every volatility of the AdaGaussMC forecast for period 12 doubled: no probability moves by more
  than 0.023 and the RPS of the period is 0.1577 both times (class means left as they are; with no
  direction the forecasts are identical, which is a unit test).

**The narrative.** (1) M6 stated a hypothesis about variance. (2) It tested rank probabilities, for
the winners only. (3) A rank probability does not contain the level of the variance (entry 14's
scale-invariance point), so the variance part is untested and could not have been tested with M6
data. (4) Three identified top methods pass the organisers' test with variances that are twice too
large (SebastianR, entry 15), below the realised one (the AdaGaussMC team's variant, entry 6) or
absent (Vilar). (5) The thesis tests the hypothesis as stated on VOLARE, where the variance is
observed: for which models, horizons and regimes is the forecast variance smaller than the realised
one. In one sentence: M6 stated a hypothesis about variance and tested one about ranks; this thesis
tests the one about variance.

**What it changes.** Entry 1 item 1 ("the models behind the submissions could not be identified") is
no longer the gap; the three rebuilt methods were not overconfident in M6's sense, so "we identified
the overconfident models" cannot be written. Entry 1 item 3 and the last sections of entry 14's
chapter 5 (every model of the thesis run through the distribution-to-ranks step and placed on the
leaderboard) become an extension, not a pillar; Milestone 2 item 1 is no longer what the argument
rests on. Chapter 7 is unchanged in content and becomes the test of the hypothesis as stated. To do
if confirmed: rewrite the motivation in chapter 1, add what a calibration curve of rank probabilities
can show to chapter 2, restate the conclusion in chapter 8.

**Care in the wording.** The organisers' finding stands for what it measured. The claim is that the
test leaves the variance statement open, not that the test is wrong. One year of data: single-team
slopes are imprecise, the group results are not.

**Considered and set aside for now.** Splitting each team's distance from 0.2 into direction and
spread (the `fold` and `symmetric` functions), and a cross-sectional Mincer-Zarnowitz slope across
the 40 stocks per origin on VOLARE (do forecasts exaggerate the differences between stocks, the form
of overconfidence a rank probability can register). Both would connect the two settings more tightly;
neither is needed for the narrative above.

## 17. The test of the hypothesis as stated: the variance ratio (proposed, 27 Nov 2026)

**Status: proposed with entry 16, to confirm with Nicolò.** Chapters 6 and 7 are drafted to it.
Code: `evaluate/volare_results.py` (`make volare-results`), `mean_test` in `evaluate/scores.py`,
tests in `tests/test_volare_results.py`, config `evaluation.variance_ratio`.

**The measure.** Entry 16 leaves one statement to test on VOLARE: "forecasts will have smaller
variance than observed in the data". The direct measure is the variance ratio, realised h-day
variance over forecast h-day variance, per stock and origin. If the forecast is the conditional mean
of the realised variance the ratio has mean one; above one the forecast variance was too small
(overconfident in the organisers' wording), below one too large. Mean ratio one is also the
first-order condition of QLIKE, so the test asks about the property the accuracy loss rewards.

**The test.** The ratio is averaged across the 40 stocks at each origin and the mean of that series
is tested against one with Newey-West standard errors, 20 lags: the construction of the
Diebold-Mariano test of entry 13 applied to one series (`mean_test`). The same test is applied to
the coverage of the return intervals (hit rate per origin against the nominal level). Two-sided at 5
percent.

**Why this and not what was already in the table.** `log_ratio`, the mean log of realised over
forecast, is negative for nearly every row because the mean of a log is below the log of the mean; it
answers a question about the median. Coverage answers the question on the return scale but mixes the
variance with the shape of the distribution. The Mincer-Zarnowitz slope is about whether the forecast
moves enough, not about its level. All three stay in chapter 7 next to the ratio.

**Readings reported next to it** (appendix table `variance_ratio_robust.md`): the ratio of the average
realised to the average forecast variance per stock (weights turbulent days more), the median ratio
(the typical forecast), and the squared realised return in place of the realised variance (no
intraday data needed). And the test repeated without every origin whose forecast window touches the
covid regime (`outside_window`), to ask how much of a result is one episode.

**What it shows** (27 Nov; `manuscript/tables/variance_ratio.md`, `overconfidence_summary.md`).

- One day: the ratio is 1.11 (GARCH) to 1.20 (HAR, naive) for the eight mean-forecast rows of the
  thesis, all significant (t 2.9 to 7.5), above one for 36 to 40 of the 40 stocks, in every calendar
  regime, and unchanged without covid. LightGBM, the most accurate row, is at 1.16.
- Twenty days: 1.16 to 1.39, but only the naive forecast and GJR are significant. In the covid regime
  the ratio is 3.1 to 5.2; without the covid origins GARCH, HAR, pooled HAR and both LightGBM rows are
  at 1.03 to 1.06 and not different from one.
- The median ratio at one day is 0.68 to 0.77: the typical forecast is above the outcome and the
  shortfall sits in rare large outcomes. The `_median` rows have a median ratio of 0.93 to 0.95 and a
  mean ratio of 1.41 to 1.48, the largest overconfidence in the table.
- SebastianR as published: 0.62 and 0.65, below one for every stock (entry 15's factor of two against
  outcomes). Rescaled: 1.23, not different from one, 1.01 without covid.
- Mechanisms shown on the forecasts: the LightGBM level model stops at a ceiling at twenty days
  (highest covid forecast 96 percent annualised volatility, 99th percentile 95, GARCH 231); the ratio
  target removes the ceiling and overshoots afterwards (533 percent for BA on 7 Apr 2020 against 88
  realised; April 2020 ratio 0.11; the largest 0.1 percent of its forecasts carry 52 percent of its
  MSE). This answers the open point of entry 13 about `lgbm_ratio`: it did extrapolate, and its covid
  loss is the overshoot on the way down, not a failure to rise.

**Care in the wording.** The mean ratio is sensitive to rare days by design, because a variance is.
The claim at one day is "the forecast variance was too small on average", not "the forecasts were
usually too low"; the median says the opposite and both are reported. At twenty days the claim is
about one episode.

**Open.** MSIS and PIT are still not in the scores run. The correction used for the log-scale models
assumes normal residuals; whether a smearing correction closes the remaining gap is a natural
robustness row. The conformal recalibration of Milestone 3 would say how much of the interval
shortfall is removable.

## 18. Chapter 4 restructured around the two stages (decided, 7 Dec 2026)

*Chapter order changed by entry 19 (8 Dec 2026): the Stage 1 sections are now chapter 4 and the
Stage 2 sections chapter 6. The rules for what goes where below still hold.*

Updates entry 14's row for chapter 4. The methods chapter follows the argument of entries 16 and 17
instead of the model list: why two stages are needed, then each stage in turn. Skeleton in
`manuscript/04_methods.qmd`; the text is being drafted in Word
(`notes/drafts/chapter_template_latex_style.docx`).

| section | content | entries |
|---|---|---|
| 4.1 Two stages to answer the question | Hypothesis 7 as stated against as tested; ranks blind to a common scale when there is no direction; hence two stages | 16 |
| 4.2 Stage 1: the M6 setting | 4.2.1 the competition and its score (RPS, benchmark, investment track left out); 4.2.2 rebuilding the methods; 4.2.3 the test of overconfidence (calibration curve, slope) | 6, 16 |
| 4.3 Stage 2: the forecast design on VOLARE | origins, horizons, targets, monthly refits, no leakage, the forecast table | 4, 9, 10 |
| 4.4 The models | naive, GARCH and GJR, HAR and pooled HAR, LightGBM, AdaVol, SebastianR's variance model | 10, 11, 12, 15 |
| 4.5 Scores on VOLARE | accuracy (QLIKE, MSE); calibration (variance ratio, MZ, coverage, interval score) | 9, 17 |
| 4.6 Tests | Diebold-Mariano and the mean test, Newey-West with 20 lags | 13, 17 |

**Rules for what goes where.**

- A concept is defined where it is first used; later sections refer back. The RPS sits in 4.2.1
  because the rebuild check in 4.2.2 uses it; the calibration curve and slope sit in 4.2.3, after
  the rebuild.
- The M6 methods are split by part. 4.2.2 explains each method from a volatility to five
  probabilities (a building-block table, the simulate-and-count route of AdaGaussMC and SebastianR
  described once, Vilar in full). 4.4 explains only how AdaVol's and SebastianR's variance is
  produced. SebastianR's multivariate t is defined in 4.2.2; 4.4 derives its variance
  (nu/(nu - 2) = 2 at 4 df). AdaVol's recursion waits for 4.4 because it needs GARCH first.
- The procedure of a rebuild is method; what rebuilding found (the match, the code steps missing
  from the papers, submission 11) is a result and stays in chapter 5.
- The M6 assets as data (sources, period, 50 stocks and 50 funds) are described in chapter 3; 4.2.1
  starts from the task.

**Consequences for other chapters, once 4.2, 4.5 and 4.6 are final.**

- Chapter 5 is reordered to mirror 4.2: the leaderboard reproduced, the three methods rebuilt, the
  overconfidence test (with the three teams on the curve folded in), what the ranks cannot see. Its
  definitions (RPS, calibration curve and slope, the two checks, the opening description of each
  method) become references to chapter 4.
- Chapters 6 and 7 hand their definitions to 4.5 and 4.6: QLIKE, Diebold-Mariano with Newey-West,
  the variance-ratio test, Mincer-Zarnowitz.
- Open: the slopes labelled "the three rebuilt methods" in `fig_m6_calibration_teams` and
  `m6_calibration.md` are the slopes of the teams' submissions (`m6_replication.py`,
  `p = everyone[t["id"]]`), not of the rebuilds. Either relabel them "the three teams whose methods
  are rebuilt", or add the slopes of the rebuilt probabilities as a column.

**Dropped from chapter 4.** The section "From a return distribution to quintile probabilities", the
thesis's own models in M6 (Milestone 2 item 1). Under entry 16 it is an extension. If it is built,
its method is the shared route of 4.2.2 and its results an extension of chapter 5; if not, it is
future work in chapter 8.

**Sources noted while drafting.** SebastianR published no paper. The published M6 overview
(makridakis2025m6, IJF 41, p. 1334, Section 5 and footnote 7) names the author, Sebastian
Radlwimmer, describes the method and links github.com/sebrad/M6; the arXiv preprint 2310.13357v1
has no such section. The code's README says it is the version of submissions 8 to 12. The
bibliography entry `sebastianr2023m6` lists only the team name and can name the author. Places in
the forecasting track by RPS: SebastianR 3, AdaGaussMC 5, Vilar 8 (`m6.<team>.place` in
`_variables.yml`); Vilar's "5th" in entry 6 is the overall rank. The preprint's Section 7.2 (the
organisers asked only for brief descriptions, no code) is a candidate citation for why the rebuild
needs code; its section number in the published version is unchecked.

## 19. The manuscript proceeds stage by stage (decided, 8 Dec 2026)

Changes the chapter order of entries 14 and 18. Decided by the author while drafting chapter 4; not
yet put to Nicolò.

**Reason.** The second stage is a response to the first. That ranks ignore a common scale factor is
logic, but it only holds "when the forecasts carry no direction", and whether the top methods carry
one is a finding of the rebuild (SebastianR's direction adds nothing to his score, AdaGaussMC uses
one mean per asset class, Vilar's probabilities are symmetric). With all methods in one chapter
the reader meets the Stage 2 design before the result that motivates it.

**Order.** Each chapter is still either method or result (the supervisor's guide separates the
two); only the order follows the stages.

| chapter | file | content |
|---|---|---|
| 4 Stage 1 methods: the M6 setting | `04_methods_m6.qmd` (was `04_methods.qmd`) | two stages; the competition and its score; rebuilding the methods (SebastianR, AdaGaussMC, Vilar, comparison table, running and checking); the test of overconfidence |
| 5 The M6 competition replicated | `05_m6_replication.qmd` | as before, plus a closing section "Results and implications of the first stage" (`@sec-m6-implications`): three results, two implications, the hand-over to Stage 2 |
| 6 Stage 2 methods: variance forecasts on 40 US stocks | `06_methods_volare.qmd` (new) | forecast design; the models, including the AdaVol recursion and SebastianR's variance; scores; tests |
| 7 Accuracy on 40 US stocks | `07_accuracy_volare.qmd` (was `06_`) | unchanged |
| 8 Is the forecast variance too small? | `08_calibration_volare.qmd` (was `07_`) | unchanged |
| 9 Discussion and conclusion | `09_discussion.qmd` (was `08_`) | unchanged |

Earlier entries, `CLAUDE.md` status paragraphs before 8 Dec and commit messages use the old numbers:
their "chapters 6 and 7" are now 7 and 8, and "chapter 4" is now 4 and 6.

**Done with it.** Chapter references in the text are Quarto cross-references (`@sec-m6`,
`@sec-accuracy`, `@sec-calibration`, `@sec-methods-volare`, `@sec-data`, `@sec-discussion`) in place
of typed numbers, so a later change of order needs no edit. The docx renders with every reference
resolved.

**Consequences.**

- The AdaVol recursion now comes after the M6 results. Chapter 4 describes AdaVol in one sentence
  and points forward to `@sec-adavol`; chapter 5's comparison of the team's variant with the
  published algorithm has to be readable without the recursion.
- Chapter 5 is still to be reordered to mirror chapter 4 and to hand its definitions back to it
  (entry 18); chapters 7 and 8 hand theirs to chapter 6.
- The chapter 4 text is drafted in Word (`notes/drafts/chapter_template_latex_style_SG.docx`); the
  qmd holds the skeleton with the section labels. In the Word draft "Section 4.4" for the AdaVol
  recursion becomes Section 6.2.
- If Nicolò prefers one methods chapter, the two files concatenate back in the order of entry 18.

**Sources read for chapter 4 (8 Dec).** de Vilmarest and Werge, arXiv 2303.01855v2: Section 4.1
says AdaVol is applied to returns minus the class mean, the code subtracts the mean of the 50
stocks; Section 2 shows the best constant forecast is the mean of the outcomes, which justifies
counting draws in place of their Adam optimisation. Vilar, arXiv 2410.08009v1 (now
`literature/2410.08009v1.pdf`; published as IJF 41(4), 2025, 1505-1513, the bib entry
`vilar2024quasi` still lists the preprint): the forecast rule is given in words only; the group
window is "a short period of time" in the paper and 1,000 trading days in the notebook; the paper
states the approach ran "with slightly different parameters in each submission", which supports
the weight of about 0.4 found for submissions 1 to 9 (entry 6).
