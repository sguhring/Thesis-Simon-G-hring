| model | QLIKE, 1 day | rel. GARCH | MSE | QLIKE, 20 days | rel. GARCH | MSE |
|---|---|---|---|---|---|---|
| naive | 0.481 | 1.116 | 2.12 | 0.382 | 1.276 | 239.42 |
| GARCH(1,1) | 0.431 | 1.000 | 1.96 | 0.300 | 1.000 | 186.18 |
| GJR(1,1,1) | 0.436 | 1.011 | 1.99 | 0.304 | 1.017 | 192.56 |
| AdaVol | 0.460 | 1.067 | 2.02 | 0.371 | 1.237 | 174.58 |
| HAR | 0.375 | 0.870 | 1.92 | 0.280 | 0.935 | 158.05 |
| HAR pooled | 0.374 | 0.869 | 1.91 | 0.276 | 0.922 | 154.31 |
| LightGBM | 0.340 | 0.789 | 1.91 | 0.308 | 1.028 | 175.80 |
| LightGBM ratio | 0.348 | 0.807 | 1.98 | 0.329 | 1.098 | 1391.94 |
| SebastianR | 0.741 | 1.720 | 2.48 | 0.497 | 1.658 | 297.26 |
| SebastianR, rescaled | 0.665 | 1.544 | 2.21 | 0.454 | 1.514 | 185.76 |

: Accuracy of the variance forecasts on the 40 stocks. QLIKE and MSE (times one million) are the mean over stocks of the per-stock mean over origins; the middle column divides QLIKE by that of GARCH(1,1), so below one beats it. {#tbl-scores}
