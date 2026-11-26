# Runs SebastianR's own R code (external/sebrad_M6) and saves the probabilities. His script is set to the
# period starting 9 Jan 2023, i.e. his 12th submission. Nothing is copied: his files are read and executed.
# Usage, from the project root:  Rscript notebooks/r/run_sebastianr_month12.R <output csv>   (about 10 minutes,
# plus about 7 minutes once for the price download)
#
# Three things differ from what he ran in January 2023, none of them a change to his method:
#   1. his code reads the list of M6 assets from a private path; it is pointed at our copy of that list;
#   2. it was written for data.table as of 2023; version 1.18 changed a function it uses (frollapply),
#      so the caller must put data.table 1.17 first on the library path (the R Markdown file does that);
#   3. the prices are downloaded from Yahoo today: three M6 assets and about a quarter of his extra
#      tickers no longer exist there, and past prices have been re-adjusted since.
out <- normalizePath(commandArgs(trailingOnly = TRUE)[1], mustWork = FALSE)
universe <- read.csv("external/jmgvilar_M6competition/data/M6_Universe.csv", fileEncoding = "UTF-8-BOM")
universe$symbol[universe$symbol == "EG"] <- "RE"                    # Everest Re traded as RE in 2022
universe_file <- gsub("\\\\", "/", tempfile(fileext = ".csv"))
write.csv(universe, universe_file, row.names = FALSE)

setwd("external/sebrad_M6")
if (!all(file.exists(c("m6_daily_data.qs", "m6_weekly_data.qs", "stocks_weekly_data.qs", "etf_weekly_data.qs"))))
    source("fetch_data.r")                                          # his own download script
suppressMessages({library(data.table); library(matrixcalc); library(splines); library(mvtnorm); library(ISOweek); library(qs); library(Matrix)})
cat("data.table version in use:", as.character(packageVersion("data.table")), "\n")
util <- readLines("R/util.r")
i <- grep("M6_Universe_META.csv", util, fixed = TRUE); stopifnot(length(i) == 1)
util[i] <- sprintf('  m6univ <- fread("%s")', universe_file)        # difference 1
eval(parse(text = util), envir = globalenv())
main <- readLines("generate_rank_probabilities.r")
main <- main[!grepl('source("R/util.r")', main, fixed = TRUE)]      # already loaded above
cat("period in the published script:", grep("^test_start", main, value = TRUE), "\n")
eval(parse(text = main), envir = globalenv())                       # writes rank_probabilites.csv in his folder
file.copy("rank_probabilites.csv", out, overwrite = TRUE)
