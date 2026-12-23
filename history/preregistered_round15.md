# Round 15, written down BEFORE testing (2026-12-12): do the overnight selloff tiers work on single stocks?

Stocks (never used in any test): NVDA, AAPL, MSFT, AMZN, META, GOOGL, TSLA, AVGO. yfinance daily, auto-adjusted.
Window: 2013-01-01 to 2026-12-11 (the tiers were searched on SPY 1994-2013, so this is sealed for them).
Score: stock's next open > its close. Base = that stock's next-open-higher rate on all days in the window.

- R15-A Market signal: SPY's own tier fires (signals.at_close rules, frozen) -> each stock's next open higher.
  Reported per tier. Stocks move with SPY overnight, so this mostly restates SPY's edge: descriptive, no pass/fail,
  but it answers "when the SPY signal fires, how did NVDA do?".
- R15-B Stock's own selloff, same frozen rule with the -2% day scaled to the stock's volatility
  (-2% / SPY 20-day stdev x stock 20-day stdev, i.e. a drop of the same size in that stock's own terms):
  3+ down closes OR RSI-2 < 10 OR that scaled drop OR VIX +20%. Tiers: + above own 200-day; + calm range or VIX > 19.
  Pass (per tier): next-open-higher above base in at least 6 of 8 stocks AND at least 3 of 8 individually p < 0.05.
Also reported: average close-to-open % (before costs) so the size of the edge is visible.
