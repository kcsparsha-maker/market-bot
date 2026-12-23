# Round 6, fixed BEFORE running (2026-12-12): walk-forward machine-learning model

- Model: gradient-boosted trees (numpy, ml_walkforward.py). Settings fixed now, never tuned:
  200 trees, learning rate 0.05, depth 3, min 300 rows per leaf, L2 10, 32 quantile bins.
- Rows: every session of SPY, QQQ, IWM, DIA (pooled, ticker id as an input).
- Inputs at today's close: own returns (1/3/5/10 day), RSI(2), down/up streaks, distance from 20/50/200-day
  averages, day range vs ATR, where the close sits in the day's range, today's gap and open-to-close move,
  volume vs 20-day average, ATR %, VIX level / 1-day / 5-day change, VIX vs VIX3M, TLT, HYG, GLD, UUP 1-day
  returns, SPY 1-day return and 200-day distance, next session's weekday, turn-of-month, pre-holiday, month.
- Targets (separate models): next overnight (close -> next open) up?  next day session (9:30 -> 4:00) up?
- Walk-forward: for each year 2004-2026, train on all rows BEFORE that year, predict that year. So every
  prediction is out of sample, as if run live.
- Report at fixed probability cut-offs 0.58 / 0.60 / 0.62 / 0.64 / 0.66 / 0.68 / 0.70:
  nights per week, % right, avg move; for SPY alone and for "best of the 4 tickers each day".
  Windows: 2006-2026 and 2013-10 onward (to compare with the STRONG tier: 70.3% at 0.30/wk on SPY).
- Adopt as a live candidate only if, on 2013-10 onward, some cut-off beats STRONG's success rate at equal or
  higher frequency, or matches 65% at 1+ nights/week.
