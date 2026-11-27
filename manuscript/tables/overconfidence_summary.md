| model | variance ratio, 1 day | outside covid | MZ slope | 95% coverage | variance ratio, 20 days | outside covid | MZ slope | 95% coverage |
|---|---|---|---|---|---|---|---|---|
| naive | 1.20* | 1.19* | 0.77 | 93.7* | 1.39* | 1.27* | 0.65 | 92.1* |
| GARCH(1,1) | 1.11* | 1.09* | 0.83 | 94.3* | 1.17 | 1.04 | 0.78 | 93.8 |
| GJR(1,1,1) | 1.13* | 1.11* | 0.82 | 94.2* | 1.21* | 1.09* | 0.76 | 93.6* |
| AdaVol | 1.15* | 1.09* | 0.95 | 94.0* | 1.30 | 1.10* | 0.91 | 93.8 |
| HAR | 1.20* | 1.18* | 0.97 | 93.6* | 1.20 | 1.06 | 0.93 | 94.1 |
| HAR, median | 1.48* | 1.46* | 0.98 | 91.4* | 1.44* | 1.27* | 0.95 | 92.2* |
| HAR pooled | 1.19* | 1.17* | 0.98 | 93.7* | 1.16 | 1.03 | 0.96 | 94.4 |
| HAR pooled, median | 1.47* | 1.45* | 0.98 | 91.5* | 1.39* | 1.23* | 0.97 | 92.5* |
| LightGBM | 1.16* | 1.14* | 1.00 | 93.8* | 1.21 | 1.06 | 0.93 | 94.1 |
| LightGBM, median | 1.41* | 1.39* | 1.01 | 91.7* | 1.44* | 1.26* | 1.00 | 92.2* |
| LightGBM ratio | 1.15* | 1.15* | 0.94 | 93.9* | 1.18 | 1.04 | 0.73 | 94.2 |
| LightGBM ratio, median | 1.41* | 1.40* | 0.95 | 91.8* | 1.41* | 1.25* | 0.78 | 92.4* |
| SebastianR | 0.62* | 0.51* | 0.77 | 97.5* | 0.65* | 0.51* | 0.75 | 98.3* |
| SebastianR, rescaled | 1.23 | 1.01 | 0.77 | 94.0 | 1.30 | 1.02 | 0.75 | 94.3 |

: Which models are overconfident, and when. Variance ratio: realised over forecast variance, over the whole test period and with every origin dropped whose forecast window touches the covid regime. MZ slope: Mincer-Zarnowitz slope on log variance. An asterisk marks a ratio different from one, or a coverage different from 95 percent, at the 5 percent level. {#tbl-overconfidence}
