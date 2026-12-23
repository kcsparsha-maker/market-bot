# Round 2 results (SPY 1994-01-03 to 2026-12-18, test from 2013-10-09)

Pass = right direction AND p<0.05 on both train and test AND survives the multiple-testing correction.

| id | idea | outcome | train: up% (base) | test: up% (base) | test avg move vs normal (bp) | pass |
|---|---|---|---|---|---|---|
| H1 | Turn of month (last day + first 3) | 9:30-4:00 | 53.8 (51.7) n=951 | 54.3 (53.8) n=633 | 5.3 vs 1.9 | no |
| H1 | Turn of month (last day + first 3) | close-close | 55.4 (53.1) n=951 | 54.2 (54.6) n=633 | 5.8 vs 5.1 | no |
| H2 | Day before a market holiday | 9:30-4:00 | 52.3 (51.7) n=174 | 57.3 (53.8) n=124 | 8.2 vs 1.9 | no |
| H2 | Day before a market holiday | close-close | 52.9 (53.1) n=174 | 62.9 (54.6) n=124 | 11.5 vs 5.1 | no |
| H3 | After 3+ down closes in a row | 9:30-4:00 | 54.7 (51.7) n=448 | 54.7 (53.8) n=276 | 9.2 vs 1.9 | no |
| H3 | After 3+ down closes in a row | close-close | 61.4 (53.1) n=448 | 60.5 (54.6) n=276 | 23.9 vs 5.1 | no |
| H4 | RSI(2) below 10 | 9:30-4:00 | 56.1 (51.7) n=503 | 56.9 (53.8) n=313 | 10.7 vs 1.9 | no |
| H4 | RSI(2) below 10 | close-close | 59.8 (53.1) n=503 | 60.4 (54.6) n=313 | 30.8 vs 5.1 | no |
| H5 | RSI(2) above 90 | 9:30-4:00 | 52.4 (51.7) n=839 | 52.4 (53.8) n=601 | 1.8 vs 1.9 | no |
| H5 | RSI(2) above 90 | close-close | 50.8 (53.1) n=839 | 53.1 (54.6) n=601 | 3.1 vs 5.1 | no |
| H6 | Yesterday fell 2%+ | 9:30-4:00 | 54.9 (51.7) n=235 | 57.5 (53.8) n=106 | 15.1 vs 1.9 | no |
| H6 | Yesterday fell 2%+ | close-close | 56.2 (53.1) n=235 | 60.4 (54.6) n=106 | 40.2 vs 5.1 | no |
| H7 | VIX closed above 30 | 9:30-4:00 | 54.7 (51.7) n=545 | 54.1 (53.8) n=159 | 18.8 vs 1.9 | no |
| H7 | VIX closed above 30 | close-close | 54.7 (53.1) n=545 | 54.7 (54.6) n=159 | 31.3 vs 5.1 | no |
| H8 | VIX jumped 20%+ yesterday | 9:30-4:00 | 63.0 (51.7) n=46 | 59.5 (53.8) n=79 | 9.1 vs 1.9 | no |
| H8 | VIX jumped 20%+ yesterday | close-close | 71.7 (53.1) n=46 | 58.2 (54.6) n=79 | 21.8 vs 5.1 | no |
| H9 | Week after monthly options expiration | 9:30-4:00 | 49.9 (51.7) n=1130 | 53.3 (53.8) n=753 | 3.6 vs 1.9 | no |
| H9 | Week after monthly options expiration | close-close | 52.0 (53.1) n=1130 | 56.3 (54.6) n=753 | 8.9 vs 5.1 | no |
| H10 | Washout: below 200-day avg and at a 10-day low | 9:30-4:00 | 54.5 (51.7) n=336 | 52.8 (53.8) n=142 | 11.6 vs 1.9 | no |
| H10 | Washout: below 200-day avg and at a 10-day low | close-close | 56.8 (53.1) n=336 | 52.8 (54.6) n=142 | 32.6 vs 5.1 | no |
| H11 | New 20-day closing high yesterday | 9:30-4:00 | 52.0 (51.7) n=906 | 52.2 (53.8) n=735 | 3.1 vs 1.9 | no |
| H11 | New 20-day closing high yesterday | close-close | 48.2 (53.1) n=906 | 51.6 (54.6) n=735 | 4.2 vs 5.1 | no |
| H12 | Mid-month (trading days 9-15) | 9:30-4:00 | 52.0 (51.7) n=1659 | 54.2 (53.8) n=1112 | 1.3 vs 1.9 | no |
| H12 | Mid-month (trading days 9-15) | close-close | 52.9 (53.1) n=1659 | 53.4 (54.6) n=1112 | 1.5 vs 5.1 | no |

## Combined survivors, 9:30-4:00: none

## Combined survivors, close-close: none