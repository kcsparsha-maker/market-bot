# Round 18, written down BEFORE testing (2026-12-12): published multi-day dip rule (Connors & Alvarez 2008)

Rule (as published, nothing tuned): at the close, fund above its 200-day average AND RSI(2) < 5 -> buy at that close;
sell at the first close above the 5-day average (cap 10 trading days). Funds: SPY, QQQ, IWM, DIA (yfinance, adjusted).
Out of sample = after publication: 2009-01-01 to 2026-12-11, split 2009-2017 and 2018-2026.
Baseline: for each trade, the same fund's return over the same number of days starting on a random day that was also
above the 200-day average (drift-matched), 200 draws averaged.

Pass: on SPY, win rate above baseline win rate AND average return above baseline in BOTH halves, with one-sided
p < 0.05 for the win rate in each half; and win rate above baseline on at least 3 of 4 funds in 2018-2026.
Report: trades per week, win rate, average % per trade, average days held, worst trade.
