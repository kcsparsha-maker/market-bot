# Round 2 ideas, written down BEFORE testing (2026-12-12)

Data: SPY daily 1994-2026 (yfinance), ^VIX daily. Each signal is known before 9:30 ET on the day.
Outcomes: (a) open-to-close direction (the user's 9:30 focus), (b) prior close-to-close direction.
Split: train = first 60% of days, test = last 40%. Baseline = up-rate of ALL days in the same split.

A signal "passes" only if it is significant (p < 0.05) in the SAME direction on BOTH train and test,
and survives Benjamini-Hochberg (10%) across every signal x outcome tested here. No thresholds below
are changed after seeing results.

| id | idea | expected |
|---|---|---|
| H1 | Turn of month: last trading day of the month + first 3 of the next | up |
| H2 | Pre-holiday: last trading day before a market holiday | up |
| H3 | After 3+ down closes in a row | up (reversal) |
| H4 | RSI(2) below 10 at yesterday's close | up |
| H5 | RSI(2) above 90 at yesterday's close | down |
| H6 | Yesterday fell 2%+ | up |
| H7 | VIX closed above 30 yesterday | up |
| H8 | VIX rose 20%+ yesterday | up |
| H9 | Week after monthly options expiration (Mon-Fri after the 3rd Friday) | down |
| H10 | Close below 200-day average and below 10-day low (washout) | up |
| H11 | Close at a new 20-day high yesterday | up (momentum) |
| H12 | Mid-month (trading days 9-15 of the month) | down |

Then: combine the survivors into "confident days", report how many days per week that covers,
the hit rate on the test years, and the average gain per confident day before and after a
1-basis-point cost. Economic-surprise test (backtest_econ.py) is reported separately.
