# Round 16, written down BEFORE testing (2026-12-12): replicate the stock bounce on 12 NEW stocks + count lean nights

R16-1 Replication: the frozen round-15 own-selloff rule (backtest_round15.tiers, unchanged) on 12 big stocks never used:
  JPM, LLY, V, UNH, XOM, COST, NFLX, AMD, ORCL, CRM, ADBE, WMT. Window 2013-2026. Score: next open > close.
  Pass (GOOD and STRONG separately): above that stock's normal rate in at least 8 of 12 AND at least 3 of 12
  individually p < 0.05. If it passes, stocks that beat normal join the "own selloff" list only if their own result
  is above normal (no cherry-picking beyond that, and they are labeled as such).
R16-2 Descriptive: across everything already passed (SPY/QQQ/IWM tiers, stock own-selloff GOOD/STRONG on the passed
  list, month-end buy window), how many distinct nights a week had at least one tested lean, and how often the
  instrument with the call opened higher (2013-2026). No pass/fail: it answers "how many lean days a week?".
