| model | QLIKE, 1 day | rel. GARCH | MSE | QLIKE, 20 days | rel. GARCH | MSE |
|---|---|---|---|---|---|---|
| HAR, median | 0.447 | 1.038 | 1.97 | 0.332 | 1.110 | 161.19 |
| HAR pooled, median | 0.443 | 1.028 | 1.96 | 0.323 | 1.078 | 159.22 |
| LightGBM, median | 0.395 | 0.916 | 1.97 | 0.347 | 1.160 | 173.85 |
| LightGBM ratio, median | 0.402 | 0.932 | 1.97 | 0.362 | 1.209 | 697.57 |

: The rows that forecast the median: the same models as in @tbl-scores without the variance correction of the log-scale forecast. {#tbl-scores-median}
