# Test suite (2026-12-12T02:12-05:00)

Rules are chosen on the first 60% of days and judged on the last 40% (unseen). 'Survives' = still
significant after correcting for the number of tests (Benjamini-Hochberg, 10% FDR).

## SPX  (2022-03-30 to 2026-12-11, test from 2024-12-18)

### A. Level touches (test set): bounce % vs random, break-run % vs random

| level | touches | bounce % | random | p | breaks | break ran % | random | p |
|---|---|---|---|---|---|---|---|---|
| OR15-Low | 280 | 45.0 | 43.5 | 0.6092 | 140 | 45.7 | 45.1 | 0.8858 |
| S1 | 208 | 42.8 | 41.3 | 0.6686 | 106 | 39.6 | 43.1 | 0.4663 |
| Cam-L4 | 195 | 41.5 | 41.4 | 0.9697 | 103 | 36.9 | 43.1 | 0.2056 |
| PDL | 195 | 41.5 | 41.0 | 0.8798 | 105 | 42.9 | 43.3 | 0.9246 |
| Midnight-Open | 280 | 41.4 | 39.9 | 0.6035 | 146 | 43.2 | 42.3 | 0.8408 |
| London-Low | 291 | 40.9 | 41.5 | 0.8424 | 159 | 44.0 | 43.2 | 0.8327 |
| London-High | 287 | 40.8 | 37.5 | 0.2528 | 152 | 31.6 | 40.0 | 0.0339 |
| OR15-High | 268 | 39.9 | 34.9 | 0.0813 | 149 | 32.2 | 37.9 | 0.1554 |
| Asia-Low | 273 | 39.6 | 41.2 | 0.573 | 149 | 38.9 | 43.1 | 0.3018 |
| 5d-Low | 96 | 39.6 | 41.1 | 0.7555 | 50 | 40.0 | 42.9 | 0.675 |
| Asia-High | 264 | 39.4 | 38.2 | 0.6785 | 140 | 39.3 | 40.7 | 0.7319 |
| Pivot | 255 | 39.2 | 39.8 | 0.8588 | 135 | 48.1 | 42.2 | 0.1586 |
| R2 | 106 | 38.7 | 35.4 | 0.4831 | 41 | 14.6 | 38.2 | 0.0019 |
| 5d-POC | 155 | 38.7 | 39.6 | 0.8234 | 82 | 43.9 | 42.2 | 0.7539 |
| SMA20 | 94 | 38.3 | 39.4 | 0.8201 | 53 | 30.2 | 42.0 | 0.0824 |
| SMA50 | 58 | 37.9 | 39.3 | 0.8289 | 32 | 46.9 | 41.3 | 0.5187 |
| pVWAP | 230 | 37.8 | 39.8 | 0.5395 | 126 | 46.8 | 42.2 | 0.2967 |
| ON-Low | 271 | 37.6 | 43.5 | 0.0522 | 154 | 37.0 | 45.1 | 0.0434 |
| Cam-H3 | 258 | 37.6 | 37.7 | 0.9738 | 131 | 45.0 | 40.7 | 0.3102 |
| ON-High | 278 | 36.7 | 34.9 | 0.5199 | 148 | 31.1 | 37.9 | 0.0891 |
| Cam-L3 | 249 | 36.5 | 41.0 | 0.154 | 133 | 37.6 | 43.0 | 0.2047 |
| Round | 530 | 36.4 | 39.1 | 0.2102 | 290 | 36.6 | 41.4 | 0.0964 |
| PW-Low | 94 | 36.2 | 40.0 | 0.4491 | 55 | 27.3 | 41.8 | 0.0288 |
| S2 | 127 | 34.6 | 42.1 | 0.0906 | 73 | 42.5 | 43.5 | 0.8557 |
| Cam-H4 | 194 | 34.5 | 36.8 | 0.5196 | 110 | 29.1 | 39.4 | 0.0273 |
| PDC | 272 | 33.8 | 39.9 | 0.0408 | 163 | 36.2 | 42.2 | 0.1195 |
| R1 | 217 | 33.2 | 36.7 | 0.2791 | 118 | 27.1 | 39.5 | 0.0059 |
| PDH | 218 | 31.7 | 37.4 | 0.0781 | 125 | 35.2 | 40.1 | 0.2671 |
| PW-High | 108 | 30.6 | 38.5 | 0.0886 | 57 | 31.6 | 40.9 | 0.1518 |
| 5d-High | 118 | 28.8 | 37.2 | 0.0597 | 60 | 30.0 | 40.0 | 0.1126 |

### B. Break rules (324 combos). Median test R across all combos: 0.01

- **Best on train (avg R):** 1 candles, buffer 0.0 ATR, stop 0.1 ATR, target 1atr, midday → train 0.2R; **test 0.037R vs random 0.111R** (n=1977, p vs random 0.5005)
- **Best on train (edge vs random):** 3 candles, buffer 0.03 ATR, stop 0.25 ATR, target 1atr, first_hour → train 0.038R; **test 0.016R vs random -0.015R** (n=1540, p vs random 0.695)
- **Bot's current rule:** 2 candles, buffer 0.03 ATR, stop 0.25 ATR, target next, all → train 0.022R; **test 0.024R vs random 0.044R** (n=4418, p vs random 0.5416)

### C. Opening-range breakout, best on train: 15-min range, 2 candle, stop mid, target close → train 0.242R, **test 0.103R/trade, 36.5% winners** (n=491, p=0.1899)

### E. Intraday momentum (test)

- First 30 min (from prior close) → last 30 min same direction: 46.7% vs chance 49.9% (p=0.1646)
- 9:30-10:00 → rest of day same direction: 51.4% vs chance 50.2% (p=0.5794)
- Big 9:30-10:00 moves (top 30%) → rest of day: 53.4% vs chance 50.0% (p=0.4162)
- (train: 50.7% / 51.3% / 54.4%)

### F. Filters (test set)

- breaks_current_rule | VIX>20: yes -0.028R (n=1057) vs no 0.04R (n=3361), p=0.0109  [train: yes -0.012R vs no 0.041R, p=0.0104]
- breaks_current_rule | correction/rally: yes 0.04R (n=1699) vs no 0.014R (n=2719), p=0.2573  [train: yes 0.021R vs no 0.022R, p=0.9546]
- breaks_current_rule | top_risk>=60: yes -0.017R (n=1948) vs no 0.056R (n=2470), p=0.0014  [train: yes 0.021R vs no 0.023R, p=0.9301]
- breaks_current_rule | dist_HIGH+: yes 0.028R (n=3967) vs no -0.009R (n=451), p=0.2923  [train: yes 0.013R vs no 0.04R, p=0.2041]
- breaks_current_rule | big_gap(>0.5ATR): yes -0.015R (n=1052) vs no 0.036R (n=3366), p=0.0614  [train: yes 0.144R vs no -0.006R, p=0.0]
- breaks_current_rule | prev_day_wide(>1.2ATR): yes -0.052R (n=819) vs no 0.042R (n=3599), p=0.0021  [train: yes -0.04R vs no 0.033R, p=0.0095]
- breaks_random_levels | VIX>20: yes 0.041R (n=211) vs no 0.046R (n=531), p=0.9472  [train: yes 0.022R vs no 0.08R, p=0.2534]
- breaks_random_levels | correction/rally: yes 0.028R (n=302) vs no 0.056R (n=440), p=0.6508  [train: yes 0.089R vs no 0.036R, p=0.2707]
- breaks_random_levels | top_risk>=60: yes 0.033R (n=356) vs no 0.055R (n=386), p=0.7256  [train: yes 0.074R vs no 0.05R, p=0.6329]
- breaks_random_levels | dist_HIGH+: yes 0.055R (n=682) vs no -0.077R (n=60), p=0.2004  [train: yes 0.061R vs no 0.054R, p=0.9005]
- breaks_random_levels | big_gap(>0.5ATR): yes 0.147R (n=237) vs no -0.004R (n=505), p=0.042  [train: yes 0.11R vs no 0.041R, p=0.1933]
- breaks_random_levels | prev_day_wide(>1.2ATR): yes 0.004R (n=159) vs no 0.055R (n=583), p=0.486  [train: yes -0.051R vs no 0.086R, p=0.0228]
- orb_best | VIX>20: yes -0.067R (n=120) vs no 0.158R (n=371), p=0.1695  [train: yes 0.358R vs no 0.177R, p=0.3109]
- orb_best | correction/rally: yes -0.005R (n=189) vs no 0.17R (n=302), p=0.2574  [train: yes 0.351R vs no 0.165R, p=0.2798]
- orb_best | top_risk>=60: yes 0.031R (n=212) vs no 0.157R (n=279), p=0.4138  [train: yes 0.328R vs no 0.194R, p=0.4239]
- orb_best | dist_HIGH+: yes 0.112R (n=437) vs no 0.029R (n=54), p=0.7139  [train: yes 0.31R vs no 0.097R, p=0.1895]
- orb_best | big_gap(>0.5ATR): yes 0.064R (n=131) vs no 0.117R (n=360), p=0.7562  [train: yes 0.423R vs no 0.191R, p=0.2648]
- orb_best | prev_day_wide(>1.2ATR): yes -0.085R (n=89) vs no 0.144R (n=402), p=0.2011  [train: yes -0.014R vs no 0.295R, p=0.0866]

## NDX  (2022-03-30 to 2026-12-11, test from 2024-12-18)

### A. Level touches (test set): bounce % vs random, break-run % vs random

| level | touches | bounce % | random | p | breaks | break ran % | random | p |
|---|---|---|---|---|---|---|---|---|
| 5d-Low | 88 | 44.3 | 39.5 | 0.3535 | 48 | 43.8 | 41.6 | 0.7628 |
| 5d-POC | 149 | 43.0 | 38.7 | 0.2914 | 73 | 41.1 | 37.2 | 0.4893 |
| Round | 575 | 41.7 | 38.7 | 0.1349 | 290 | 39.3 | 37.8 | 0.5881 |
| S1 | 195 | 41.5 | 39.5 | 0.5628 | 103 | 46.6 | 40.7 | 0.2231 |
| R1 | 215 | 41.4 | 37.9 | 0.2861 | 103 | 37.9 | 34.7 | 0.4943 |
| PW-Low | 92 | 41.3 | 38.9 | 0.6332 | 52 | 38.5 | 39.1 | 0.9238 |
| Cam-L4 | 190 | 41.1 | 39.5 | 0.6598 | 99 | 38.4 | 40.7 | 0.6402 |
| Cam-L3 | 237 | 40.9 | 39.3 | 0.6125 | 122 | 43.4 | 39.9 | 0.4258 |
| OR15-High | 282 | 40.8 | 37.0 | 0.1921 | 149 | 30.2 | 30.4 | 0.958 |
| S2 | 135 | 40.7 | 39.6 | 0.7905 | 72 | 38.9 | 41.4 | 0.6645 |
| SMA20 | 87 | 40.2 | 38.8 | 0.7894 | 45 | 42.2 | 38.6 | 0.6154 |
| ON-Low | 262 | 40.1 | 40.3 | 0.9409 | 140 | 43.6 | 44.6 | 0.8156 |
| London-Low | 286 | 39.9 | 39.5 | 0.8947 | 153 | 41.8 | 41.1 | 0.8601 |
| Asia-High | 271 | 39.9 | 38.4 | 0.6244 | 141 | 35.5 | 36.4 | 0.8126 |
| PW-High | 111 | 39.6 | 38.4 | 0.7858 | 55 | 29.1 | 36.1 | 0.2817 |
| OR15-Low | 296 | 39.5 | 40.3 | 0.786 | 156 | 41.0 | 44.6 | 0.3756 |
| Cam-H4 | 180 | 38.3 | 37.8 | 0.8931 | 96 | 31.2 | 33.9 | 0.5781 |
| pVWAP | 231 | 38.1 | 38.9 | 0.8055 | 129 | 37.2 | 38.1 | 0.8388 |
| PDL | 175 | 37.1 | 39.4 | 0.5372 | 101 | 50.5 | 40.8 | 0.0467 |
| Cam-H3 | 244 | 36.5 | 38.2 | 0.586 | 127 | 42.5 | 36.4 | 0.1529 |
| Midnight-Open | 272 | 36.0 | 38.8 | 0.3426 | 156 | 41.0 | 38.0 | 0.4393 |
| PDC | 249 | 35.7 | 38.9 | 0.2997 | 143 | 31.5 | 38.9 | 0.068 |
| 5d-High | 124 | 35.5 | 38.1 | 0.5549 | 62 | 29.0 | 35.4 | 0.2929 |
| PDH | 210 | 35.2 | 38.1 | 0.3873 | 113 | 31.0 | 35.7 | 0.2983 |
| London-High | 285 | 34.7 | 37.9 | 0.269 | 155 | 31.0 | 34.3 | 0.3786 |
| ON-High | 271 | 33.9 | 37.0 | 0.2935 | 141 | 24.8 | 30.4 | 0.1499 |
| R2 | 131 | 33.6 | 37.5 | 0.3545 | 61 | 29.5 | 32.7 | 0.5929 |
| Asia-Low | 268 | 33.6 | 39.3 | 0.0538 | 162 | 45.7 | 40.6 | 0.1899 |
| Pivot | 234 | 33.3 | 38.9 | 0.0798 | 138 | 34.1 | 38.6 | 0.2727 |
| SMA50 | 46 | 32.6 | 38.6 | 0.4043 | 26 | 38.5 | 37.5 | 0.9173 |

### B. Break rules (324 combos). Median test R across all combos: -0.015

- **Best on train (avg R):** 1 candles, buffer 0.0 ATR, stop 0.1 ATR, target 1atr, first_hour → train 0.15R; **test 0.048R vs random 0.106R** (n=3134, p vs random 0.583)
- **Best on train (edge vs random):** 3 candles, buffer 0.1 ATR, stop 0.1 ATR, target 1atr, first_hour → train 0.052R; **test 0.036R vs random -0.123R** (n=1236, p vs random 0.066)
- **Bot's current rule:** 2 candles, buffer 0.03 ATR, stop 0.25 ATR, target next, all → train 0.007R; **test -0.004R vs random -0.009R** (n=4420, p vs random 0.8709)

### C. Opening-range breakout, best on train: 5-min range, 1 candle, stop mid, target close → train 0.185R, **test 0.037R/trade, 25.2% winners** (n=492, p=0.72)

### E. Intraday momentum (test)

- First 30 min (from prior close) → last 30 min same direction: 49.2% vs chance 50.2% (p=0.6537)
- 9:30-10:00 → rest of day same direction: 53.0% vs chance 50.3% (p=0.2304)
- Big 9:30-10:00 moves (top 30%) → rest of day: 56.1% vs chance 49.9% (p=0.1343)
- (train: 48.4% / 53.7% / 56.9%)

### F. Filters (test set)

- breaks_current_rule | VIX>20: yes -0.052R (n=1035) vs no 0.011R (n=3385), p=0.0183  [train: yes -0.017R vs no 0.021R, p=0.0566]
- breaks_current_rule | correction/rally: yes 0.014R (n=1665) vs no -0.014R (n=2755), p=0.2186  [train: yes -0.003R vs no 0.016R, p=0.3135]
- breaks_current_rule | top_risk>=60: yes -0.041R (n=1894) vs no 0.024R (n=2526), p=0.0032  [train: yes 0.01R vs no 0.006R, p=0.8685]
- breaks_current_rule | dist_HIGH+: yes 0.007R (n=3934) vs no -0.095R (n=486), p=0.0036  [train: yes -0.01R vs no 0.045R, p=0.0049]
- breaks_current_rule | big_gap(>0.5ATR): yes 0.003R (n=1102) vs no -0.006R (n=3318), p=0.7195  [train: yes 0.059R vs no -0.004R, p=0.0081]
- breaks_current_rule | prev_day_wide(>1.2ATR): yes -0.081R (n=777) vs no 0.013R (n=3643), p=0.0024  [train: yes -0.181R vs no 0.038R, p=0.0]
- breaks_random_levels | VIX>20: yes -0.101R (n=198) vs no 0.024R (n=542), p=0.0586  [train: yes 0.105R vs no 0.084R, p=0.6675]
- breaks_random_levels | correction/rally: yes -0.052R (n=277) vs no 0.017R (n=463), p=0.2857  [train: yes 0.131R vs no 0.064R, p=0.1749]
- breaks_random_levels | top_risk>=60: yes -0.039R (n=349) vs no 0.017R (n=391), p=0.3752  [train: yes 0.096R vs no 0.089R, p=0.8805]
- breaks_random_levels | dist_HIGH+: yes -0.01R (n=686) vs no 0.003R (n=54), p=0.892  [train: yes 0.079R vs no 0.118R, p=0.4393]
- breaks_random_levels | big_gap(>0.5ATR): yes 0.136R (n=242) vs no -0.08R (n=498), p=0.0036  [train: yes 0.148R vs no 0.072R, p=0.1811]
- breaks_random_levels | prev_day_wide(>1.2ATR): yes -0.125R (n=171) vs no 0.026R (n=569), p=0.0376  [train: yes -0.125R vs no 0.125R, p=0.0004]
- orb_best | VIX>20: yes -0.122R (n=120) vs no 0.088R (n=372), p=0.3455  [train: yes 0.203R vs no 0.175R, p=0.8819]
- orb_best | correction/rally: yes -0.004R (n=190) vs no 0.062R (n=302), p=0.7591  [train: yes 0.241R vs no 0.146R, p=0.6184]
- orb_best | top_risk>=60: yes 0.084R (n=213) vs no 0.001R (n=279), p=0.6944  [train: yes 0.293R vs no 0.125R, p=0.3905]
- orb_best | dist_HIGH+: yes 0.084R (n=438) vs no -0.346R (n=54), p=0.047  [train: yes 0.122R vs no 0.321R, p=0.3279]
- orb_best | big_gap(>0.5ATR): yes 0.088R (n=146) vs no 0.015R (n=346), p=0.7563  [train: yes 0.142R vs no 0.197R, p=0.7919]
- orb_best | prev_day_wide(>1.2ATR): yes -0.097R (n=88) vs no 0.066R (n=404), p=0.4657  [train: yes -0.447R vs no 0.316R, p=0.0]

## D. SPY gaps (1994-01-03 to 2026-12-11, test from 2013-10-04)

| gap (x ATR) | test days | filled same day % | day faded the gap % | any day, same way % | p | train fill % | train fade % (base) |
|---|---|---|---|---|---|---|---|
| -9 to -1 | 71 | 22.5 | 50.7 | 53.8 | 0.5956 | 33.3 | 56.5 (51.7) |
| -1 to -0.5 | 287 | 33.8 | 55.4 | 53.8 | 0.5968 | 40.8 | 51.8 (51.7) |
| -0.5 to -0.2 | 507 | 57.6 | 53.6 | 53.8 | 0.9298 | 63.9 | 51.1 (51.7) |
| -0.2 to 0.2 | 1281 | 87.6 | 50.3 | 53.8 | 0.0104 | 89.9 | 48.9 (51.7) |
| 0.2 to 0.5 | 753 | 54.2 | 45.4 | 46.2 | 0.6846 | 61.6 | 48.9 (48.3) |
| 0.5 to 1 | 362 | 27.9 | 37.6 | 46.2 | 0.001 | 38.4 | 46.1 (48.3) |
| 1 to 9 | 56 | 23.2 | 53.6 | 46.2 | 0.2657 | 20.5 | 38.5 (48.3) |

Overnight direction = day direction (test): 50.5% (p=0.9862)
Weekday up % (test, 0=Mon): {0: np.float64(56.3), 1: np.float64(51.0), 2: np.float64(53.8), 3: np.float64(53.0), 4: np.float64(55.3)}

## Claims that survive the multiple-testing correction

- SPY gap 0.5 to 1 ATR: day faded the gap 37.6% vs 46.2% for any day, filled 27.9% (test, n=362) (p=0.0010)
- breaks_current_rule when top_risk>=60: -0.017R (n=1948) vs otherwise 0.056R (n=2470) (p=0.0014)
- R2: breaks ran on 14.6% vs random 38.2% (test, 41 breaks) (p=0.0019)
- breaks_current_rule when prev_day_wide(>1.2ATR): -0.052R (n=819) vs otherwise 0.042R (n=3599) (p=0.0021)
- breaks_current_rule when prev_day_wide(>1.2ATR): -0.081R (n=777) vs otherwise 0.013R (n=3643) (p=0.0024)
- breaks_current_rule when top_risk>=60: -0.041R (n=1894) vs otherwise 0.024R (n=2526) (p=0.0032)
- breaks_current_rule when dist_HIGH+: 0.007R (n=3934) vs otherwise -0.095R (n=486) (p=0.0036)
- breaks_random_levels when big_gap(>0.5ATR): 0.136R (n=242) vs otherwise -0.08R (n=498) (p=0.0036)

(8 of 174 tested claims survive.)