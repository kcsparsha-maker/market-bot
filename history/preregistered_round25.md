# Round 25, written down BEFORE testing (2026-12-12): new angles on intraday direction

Rounds 22-24: "the morning trend continues" is ~52-53% everywhere. This round tries 3 different mechanisms.
Markets: 8 indices + 16 stocks (round 23 set), 5-minute, definitions as in round 22.

- R25-1  Exhaustion fade (uses our tested size idea): at noon (T150), if today's range so far >= 1.2 ATR and price is in
         the top 15% of it -> DOWN to the close; bottom 15% -> UP to the close.
- R25-2  Relative strength (stocks only): rel = stock z(T90) - SPX z(T90) same day. rel >= +1.0 -> stock UP from 11:00 to
         the close; rel <= -1.0 -> DOWN.
- R25-3  Same-time-of-day habit (Heston-Korajczyk-Sadka 2010 style): call the sign of the market's average last-30-min
         return over the previous 20 sessions -> today's last-30-min direction.

Pass per test: pooled one-sided p < 0.01, p < 0.05 in BOTH halves (2015-20, 2021-26), BH 10% across the 3 tests, right in
>= 60% of markets with 10+ calls, average move > +2 bp. CLEAR EDGE: pass AND pooled hit >= 57% AND move >= +5 bp.
