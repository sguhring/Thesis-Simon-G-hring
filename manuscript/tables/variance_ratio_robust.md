| model | ratio of averages, 1 day | median ratio | squared return | t | ratio of averages, 20 days | median ratio | squared return | t |
|---|---|---|---|---|---|---|---|---|
| naive | 1.00 | 0.73 | 1.23 | +5.5 | 1.01 | 0.98 | 1.36 | +2.6 |
| GARCH(1,1) | 1.04 | 0.68 | 1.15 | +4.4 | 1.06 | 0.83 | 1.13 | +1.0 |
| GJR(1,1,1) | 1.03 | 0.70 | 1.17 | +5.3 | 1.08 | 0.86 | 1.18 | +1.3 |
| AdaVol | 1.18 | 0.68 | 1.19 | +3.4 | 1.27 | 0.86 | 1.23 | +1.4 |
| HAR | 1.23 | 0.77 | 1.23 | +7.7 | 1.18 | 0.85 | 1.18 | +1.2 |
| HAR, median | 1.52 | 0.95 | 1.53 | +14.2 | 1.41 | 1.01 | 1.41 | +2.4 |
| HAR pooled | 1.21 | 0.76 | 1.22 | +7.6 | 1.12 | 0.81 | 1.15 | +1.0 |
| HAR pooled, median | 1.50 | 0.95 | 1.51 | +14.1 | 1.35 | 0.97 | 1.37 | +2.2 |
| LightGBM | 1.19 | 0.77 | 1.19 | +7.0 | 1.11 | 0.82 | 1.19 | +1.2 |
| LightGBM, median | 1.46 | 0.93 | 1.46 | +13.5 | 1.38 | 0.99 | 1.41 | +2.3 |
| LightGBM ratio | 1.09 | 0.76 | 1.19 | +6.4 | 0.80 | 0.80 | 1.16 | +1.1 |
| LightGBM ratio, median | 1.36 | 0.94 | 1.46 | +13.0 | 1.03 | 0.96 | 1.37 | +2.2 |
| SebastianR | 0.56 | 0.29 | 0.62 | -4.5 | 0.56 | 0.39 | 0.59 | -4.7 |
| SebastianR, rescaled | 1.13 | 0.59 | 1.24 | +1.4 | 1.13 | 0.78 | 1.18 | +1.0 |

: Three other readings of the variance ratio. Ratio of averages: average realised over average forecast variance per stock, then the mean over stocks. Median ratio: the typical forecast. Squared return: the squared realised return in place of the realised variance, with its t statistic against one. {#tbl-variance-ratio-robust}
