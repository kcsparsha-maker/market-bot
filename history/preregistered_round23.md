# Round 23, written down BEFORE testing (2026-12-12): follow-ups from round 22 on UNSEEN markets

Round 22: morning continuation passed but small (about 53%). Two clues were seen ONLY on SPX+NDX (descriptive):
- very big mornings (|z| >= 1.5 ATR) kept going to the close 60-68% of the time (n = 72-177, rare);
- in 2021-2026 the US indices REVERSED in the last half hour after a big day (SPX 46%, NDX 45%, DOW 43%, RUT 48% "right"
  for momentum, i.e. ~54-57% for reversal). Seen on all four US indices, so only stocks are unseen for that one.
SPX/NDX are therefore NOT used to judge R23-1/2/3; DOW/RUT 2015-2026 per-market numbers at |z| >= 1.5 have not been
looked at. Stocks: 16 US single stocks (NVDA TSLA AAPL MSFT + 12 new: AMZN FB GOOGL AMD NFLX JPM BA XOM INTC DIS BAC WMT),
Dukascopy 5-minute, 2017-2026, each with its own z (own ATR).

Definitions as in round 22 (z, checkpoints, rest-of-day target, drift-matched expected, one-sided normal p).

## Tests (frozen)
- R23-1  Extreme morning: |z(T60)| >= 1.5 -> continuation from 10:30 to the close.
         Markets: DOW, RUT, DAX, CAC, FTSE, NIKKEI + 16 stocks.
- R23-2  Same at noon: |z(T150)| >= 1.5 -> continuation from T150 to the close. Same markets.
- R23-3  Morning that ends at its extreme: |z(T90)| >= 0.6 AND price at T90 in the top 20% of today's range so far (for
         UP) / bottom 20% (for DOWN) -> continuation from 11:00 to the close. Markets: all 8 indices + 16 stocks
         (new rule, not looked at anywhere).
- R23-4  Late-day reversal (stocks only, 2021-2026): |z(L30)| >= 0.75 -> call the OPPOSITE side for the last 30 min.

## Pass (per test)
- Pooled over its markets: one-sided p < 0.01 and BH-significant at 10% across the 4 tests;
- right (above expected) in at least 60% of its markets with 10+ calls;
- average move in the called direction > +2 bp.
"CLEAR EDGE": pass AND pooled hit >= 57% AND average move >= +5 bp.
Anything passing goes to live tracking as a CANDIDATE only.
