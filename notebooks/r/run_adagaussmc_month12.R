# Runs team AdaGaussMC's own R script (external/JdeVilmarest_m6-ijf/Scripts/main.R) up to the probability
# forecasts and saves them. The repository's data end on 6 Jan 2023, so this is their 12th submission.
# Nothing is copied from their script: the lines are read from the cloned file and executed.
# Usage, from the project root:  Rscript notebooks/r/run_adagaussmc_month12.R <output csv>   (about 9 minutes)
out <- normalizePath(commandArgs(trailingOnly = TRUE)[1], mustWork = FALSE)
setwd("external/JdeVilmarest_m6-ijf")
src <- readLines("Scripts/main.R")
at <- function(prefix) { i <- which(startsWith(src, prefix)); stopifnot(length(i) == 1); i }
run_lines <- function(a, b) eval(parse(text = src[a:b]), envir = globalenv())

run_lines(1, at("for (useless") + 2)                                # their helpers, prices, returns, realised fifths, dates
run_lines(at("cl <- rep"), at("train <- which"))                    # asset classes and the training window
run_lines(at("logret_norm <- logret"), at("mu <- sapply(1:100"))    # returns minus the market, their 4-week sums
run_lines(at("asset100 <-"), at("asset100 <-"))                     # the pool of past VXX returns
set.seed(1)                                                         # their script sets no seed; this makes the run repeatable
run_lines(at("sigma <- read.csv"), at("df$Rank5 <- p[,5]"))         # volatility file -> probabilities
# the rounding their script applies before writing the submission (its last lines, without the portfolio column)
df[, 2:5] <- 10^-5 * round(df[, 2:5] * 10^5)
df$Rank5 <- 10^-5 * round((1 - rowSums(df[, 2:5])) * 10^5)
cat("data end on", as.character(tail(date, 1)), "\n")
write.csv(df, out, row.names = FALSE)
