# Round 19, written down BEFORE testing (2026-12-12): is the 8am open forecast right for single stocks?

Data: Dukascopy 5m stock CFDs NVDA, TSLA, AAPL, MSFT (2017-2026), index overnight from SPX/NDX 5m files.
Stock ATR = 14-day average true range from the stock's own regular-session bars.

R19-1 Audit (no fitting): the bot's CURRENT recipe for stocks = index-futures overnight features (NDX for NVDA/TSLA/AAPL/
  MSFT, like NQ=F) divided by the STOCK's ATR %, round-8 weights. Compare with the stock's actual first-30 range in its
  own ATR. Report correlation and median(actual / forecast). Flag "unreliable" if median ratio is outside 0.85-1.15
  or correlation < 0.30.
R19-2 Fix: stock version = log(actual) on [log(current-recipe forecast), log(prev-day range / ATR),
  |stock gap at the open| / ATR, Monday], pooled over the 4 stocks, fit 2017-2021, test 2022-2026 (gap proxy: the 9:30
  open, since live the bot will use the stock's own pre-market price at 9:25).
  Pass: test correlation >= 0.35 on at least 3 of 4 stocks AND median(actual/forecast) within 0.9-1.1 on at least 3 of 4
  AND first-30 tag odds (same method as wick_calib) within 3 points of reality on 2022-2026 pooled.
R19-3 Gap fill for stocks (descriptive + check): share of gaps that touch the prior close within 60 minutes, by gap
  size in stock ATR, vs the mirror level, 2017-2021 vs 2022-2026. Used only if the two periods agree within 5 points.
