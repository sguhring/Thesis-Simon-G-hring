| model | vs GARCH(1,1), 1 day | vs HAR pooled, 1 day | vs GARCH(1,1), 20 days | vs HAR pooled, 20 days |
|---|---|---|---|---|
| naive | +6.08 | +11.86 | +5.48 | +8.29 |
| GARCH(1,1) | -- | +11.16 | -- | +3.45 |
| GJR(1,1,1) | +1.47 | +11.78 | +1.05 | +3.69 |
| AdaVol | +1.44 | +4.18 | +1.44 | +2.06 |
| HAR | -10.94 | +0.21 | -1.53 | +0.49 |
| HAR, median | +1.87 | +10.64 | +1.04 | +2.09 |
| HAR pooled | -11.16 | -- | -3.45 | -- |
| HAR pooled, median | +1.47 | +11.32 | +0.90 | +2.24 |
| LightGBM | -11.53 | -6.02 | +0.47 | +2.34 |
| LightGBM, median | -3.59 | +2.47 | +1.45 | +2.50 |
| LightGBM ratio | -9.23 | -3.70 | +1.30 | +2.64 |
| LightGBM ratio, median | -2.64 | +2.92 | +1.77 | +2.75 |
| SebastianR | +5.60 | +6.61 | +5.07 | +5.28 |
| SebastianR, rescaled | +1.72 | +2.14 | +1.57 | +1.87 |

: Diebold-Mariano statistics on QLIKE: the cross-sectional mean loss difference per origin with Newey-West standard errors (20 lags). Negative: the row beats the benchmark; beyond 1.96 in absolute value the difference is significant at 5 percent. {#tbl-dm}
