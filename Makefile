# Pipeline, one target per artefact. `make all` rebuilds everything that is out of date.
PY = python
export PYTHONPATH := src

all: panel features forecasts scores figures volare-results

m6-data:
	$(PY) -m thesis.data.download_m6

forecasts: data/processed/forecasts.parquet
data/processed/forecasts.parquet: data/processed/features.parquet config.yaml src/thesis/models/*.py src/thesis/evaluate/rolling.py
	$(PY) -m thesis.evaluate.rolling

scores: data/processed/scores.parquet
data/processed/scores.parquet: data/processed/forecasts.parquet src/thesis/evaluate/run_scores.py src/thesis/evaluate/scores.py
	$(PY) -m thesis.evaluate.run_scores

panel: data/processed/panel.parquet
data/processed/panel.parquet: config.yaml src/thesis/data/build_panel.py data/raw/volare/realized_variance_stocks.csv data/raw/yahoo_prices.csv data/flags/volare_afterhours_flags.csv
	$(PY) -m thesis.data.build_panel

features: data/processed/features.parquet
data/processed/features.parquet: data/processed/panel.parquet src/thesis/features.py
	$(PY) -m thesis.features

figures: manuscript/figures/fig_ladder.pdf
manuscript/figures/fig_ladder.pdf: data/processed/scores.parquet src/thesis/evaluate/figures.py src/thesis/evaluate/style.py
	$(PY) -m thesis.evaluate.figures

# Chapters 6 and 7: captioned tables, the variance-ratio test (decision 17) and the text numbers
volare-results: manuscript/tables/variance_ratio.md
manuscript/tables/variance_ratio.md: data/processed/scores.parquet config.yaml src/thesis/evaluate/volare_results.py src/thesis/evaluate/figures.py src/thesis/evaluate/scores.py
	$(PY) -m thesis.evaluate.volare_results

# Chapter 5: needs the teams' repositories in external/ (decision 6) and the organisers' M6 files
m6-replication: manuscript/tables/m6_replication.md
manuscript/tables/m6_replication.md: config.yaml src/thesis/evaluate/m6_replication.py src/thesis/evaluate/scores.py src/thesis/models/adavol.py
	$(PY) -m thesis.evaluate.m6_replication

test:
	$(PY) -m pytest -q

manuscript:
	cd manuscript && quarto render

.PHONY: all m6-data m6-replication volare-results panel features forecasts scores figures test manuscript
