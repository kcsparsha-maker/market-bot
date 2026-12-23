# Round 43, written down BEFORE building these features (2026-12-12): volume, VWAP, volume profile, round numbers,
# option open-interest walls for the round-42 level breaks

Same events, same PUSH outcome, same learn (2015-2021) / sealed (2022-2026) split as round 42. Note: the sealed
years were already used once in round 42, so this round only asks "do the new features ADD to the round-42 model?".
New features (known at the break; Dukascopy volume = activity volume, not exchange volume):
- rvol_break: volume of the 2 break bars / average volume of the same time-of-day bars over the prior 20 days
- rvol_day: today's volume so far / same-time average of prior 20 days
- vwap: signed (price - session VWAP) / ATR
- poc: signed (level - yesterday's volume point-of-control) / ATR; in_va: level inside yesterday's value area (70%)
- round_between: a round number (S&P 50 pts, Nasdaq 100, Dow 500, Russell 25) lies between level and target
- round_dist: signed distance from target to the nearest round number / ATR
Test A: GBM (same settings) with the old + new features vs the round-42 GBM, both trained 2015-2021, top 10% each.
  Pass: sealed push rate of top 10% improves by >= 3 points overall AND on S&P and Nasdaq separately, with a day-
  bootstrap (2000 draws) showing improvement > 0 in >= 95% of draws.
Test B (option walls, SPX/NDX sealed 2022-2026 only, SPY/QQQ same-day-expiry open interest at the open, mapped to the
  index by the previous close ratio): among round-42 STRONG breaks (top 10%), breaks with a "wall" (a strike between
  level and target holding >= 2x the average open interest of the strikes within 1 ATR) push LESS often than those
  without. Pass: difference >= 10 points, one-sided p < 0.05. Otherwise all breaks (descriptive).
Passing features go into the live strong-break alert; otherwise the alert stays as is.
