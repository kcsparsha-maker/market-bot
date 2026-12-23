# Round 22, written down BEFORE testing (2026-12-12): "does the morning tell the direction of the rest of the day?"

The user asked: based on how the market opens, which way will it go for the rest of the day? Round 10 (rule search,
10:00->4:00) and round 20 (opening-range breaks) found nothing that passed. This round tests NEW families, every
threshold fixed below before any of these numbers were computed.

Data: Dukascopy 5-minute bars. US indices SPX, NDX (2015-2026), DOW (2015-2026), RUT (2018-2026); foreign DAX, CAC,
FTSE, NIKKEI (own cash clocks, as in round 11); stocks NVDA, TSLA, AAPL, MSFT (2017-2026). Full sessions only.
z(t) = (price at time t - yesterday's close) / ATR14 (through yesterday). Checkpoints: T60 = open+60 min (10:30 ET),
T90 = open+90 (11:00), T150 = open+150 (12:00), L30 = close-30 min (3:30 ET). Target = sign(close - price at checkpoint)
(the rest-of-day direction from that moment). Right = close on the called side. Expected = the market's own up-rate for
that target in that period, matched to the side called (drift-matched). p = one-sided normal approximation.

## Primary tests (frozen)
- R22-1  Last half hour (published "intraday momentum", Gao et al. 2018 / Baltussen et al. 2021): at L30 call
         sign(z(L30)) when |z(L30)| >= 0.75 -> direction of the last 30 minutes.
- R22-2a/b/c  Morning continuation to the close: at T60 / T90 / T150, |z| >= 0.6 -> call the side of z.
- R22-3a/b  Average-price side: at T90 / T150, d = (price - session average price so far (TWAP of 5-min closes)) / ATR;
         d >= +0.15 -> UP to the close, d <= -0.15 -> DOWN to the close.
- R22-4  All four US indices agree at T90: SPX, NDX, DOW, RUT all have z(T90) the same sign with |z| >= 0.4 each ->
         continuation to the close (scored on each index).
- R22-5a/b  Model: numpy GBM (depth 2, 150 trees, lr 0.05, min_leaf 80) at T60 and at T150, trained on SPX+NDX
         2015-2020 only, inputs = z at every checkpoint so far, range so far / ATR, position in today's range, TWAP gap,
         gap at open, first-30 range, overnight inputs from open_days_full (gap_atr, on_range_atr, on_pos, prev_ret,
         prev_range_atr, prev_clv, atr_pct, dow). Calls only when the model is >= 56% sure. Scored sealed on
         SPX/NDX 2021-2026 and on DOW/RUT 2021-2026 (never used to fit).
- R22-6  Stocks: R22-2b (T90, |own z| >= 0.6, continuation to close) on NVDA, TSLA, AAPL, MSFT.

## Pass (all required), per test
1. 2021-2026 (sealed half): hit rate above expected on SPX AND NDX (R22-6: on 3 of 4 stocks).
2. Pooled over every market where it can run (2015-2026), one-sided p < 0.01, AND Benjamini-Hochberg significant at
   10% across the 11 primary tests.
3. Average move in the called direction > +2 bp (about one round-trip cost on an index ETF).
4. Also right (above expected) in the 2015-2020 half pooled.
"CLEAR EDGE" tier (what the user wants): pass AND pooled 2021-2026 hit rate >= 55% AND fires >= 0.5 times a week per index.
A pass goes to live tracking as a CANDIDATE, not to "confident".

## Descriptive (learning only, no pass/fail)
- Continuation rate to the close by |z| bin (0-0.3, 0.3-0.6, 0.6-1, 1-1.5, 1.5+) at each checkpoint, SPX+NDX.
- Same for the last half hour by |z(L30)| bin.
- How R22-1/2 behave on Fed days and on days the 8am forecast said "wild".
