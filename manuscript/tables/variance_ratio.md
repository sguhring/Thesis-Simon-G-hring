| model | ratio, 1 day | 95% interval | t | stocks above 1 | ratio, 20 days | 95% interval | t | stocks above 1 |
|---|---|---|---|---|---|---|---|---|
| naive | 1.20 | 1.13 to 1.28 | +5.3 | 40 of 40 | 1.39 | 1.15 to 1.62 | +3.3 | 40 of 40 |
| GARCH(1,1) | 1.11 | 1.05 to 1.16 | +3.7 | 36 of 40 | 1.17 | 0.95 to 1.39 | +1.5 | 36 of 40 |
| GJR(1,1,1) | 1.13 | 1.08 to 1.18 | +4.8 | 37 of 40 | 1.21 | 1.00 to 1.43 | +2.0 | 36 of 40 |
| AdaVol | 1.15 | 1.05 to 1.25 | +2.9 | 36 of 40 | 1.30 | 0.99 to 1.62 | +1.9 | 38 of 40 |
| HAR | 1.20 | 1.15 to 1.25 | +7.5 | 40 of 40 | 1.20 | 0.96 to 1.44 | +1.7 | 40 of 40 |
| HAR, median | 1.48 | 1.42 to 1.55 | +14.8 | 40 of 40 | 1.44 | 1.16 to 1.71 | +3.1 | 40 of 40 |
| HAR pooled | 1.19 | 1.14 to 1.24 | +7.3 | 40 of 40 | 1.16 | 0.93 to 1.39 | +1.4 | 38 of 40 |
| HAR pooled, median | 1.47 | 1.41 to 1.53 | +14.8 | 40 of 40 | 1.39 | 1.13 to 1.66 | +2.9 | 40 of 40 |
| LightGBM | 1.16 | 1.11 to 1.21 | +6.2 | 36 of 40 | 1.21 | 0.96 to 1.46 | +1.6 | 38 of 40 |
| LightGBM, median | 1.41 | 1.35 to 1.47 | +13.4 | 40 of 40 | 1.44 | 1.16 to 1.72 | +3.0 | 40 of 40 |
| LightGBM ratio | 1.15 | 1.10 to 1.20 | +5.7 | 40 of 40 | 1.18 | 0.93 to 1.43 | +1.4 | 40 of 40 |
| LightGBM ratio, median | 1.41 | 1.35 to 1.47 | +13.0 | 40 of 40 | 1.41 | 1.13 to 1.69 | +2.8 | 40 of 40 |
| SebastianR | 0.62 | 0.44 to 0.79 | -4.3 | 0 of 40 | 0.65 | 0.45 to 0.85 | -3.4 | 0 of 40 |
| SebastianR, rescaled | 1.23 | 0.89 to 1.58 | +1.3 | 39 of 40 | 1.30 | 0.89 to 1.71 | +1.4 | 39 of 40 |

: The test of the hypothesis as stated. Ratio: realised over forecast variance, averaged across stocks at each origin and then over origins; above one the forecast variance was smaller than the variance observed. Interval and t statistic (against one) with Newey-West standard errors, 20 lags. {#tbl-variance-ratio}
