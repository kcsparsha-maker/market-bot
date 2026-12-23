# Round 24, written down BEFORE testing (2026-12-12): WHEN does the morning trend keep going?

Round 22 showed morning continuation is real but small (~53%). Published work (Gao et al. 2018) says intraday trends are
stronger in high-volatility conditions. This round tests 4 conditions, thresholds frozen here, none looked at before.
Markets: SPX, NDX, DOW, RUT, DAX, CAC, FTSE, NIKKEI + the 16 stocks of round 23. Definitions as in round 22.
Base call (as R22-2b): |z(T90)| >= 0.6 -> continuation from 11:00 to the close.

- R24-1  High-volatility days: base call AND today's ATR% (ATR / yesterday's close) >= that market's own 70th
         percentile of ATR% over the prior 252 sessions.
- R24-2  Gap-and-go: |gap at open| >= 0.3 ATR, z(T90) on the same side with |z| >= 0.6, AND price at T90 further in
         the gap direction than the 9:30 open (the gap did not fill back toward yesterday) -> continuation.
- R24-3  Opening drive: the first 30 minutes moved >= 0.4 ATR from the open and ended in the top/bottom 20% of its
         range, AND at T90 price is still beyond the 10:00 price in that direction -> continuation from 11:00.
- R24-4  Wide morning: base call AND range so far at T90 >= 0.8 ATR.

Pass per test: pooled one-sided p < 0.01 in BOTH 2015-2020 and 2021-2026 halves (pooled across markets), BH 10% across
the 4 tests on the all-years pooled p, right in >= 60% of markets with 10+ calls (all years), average move > +2 bp.
CLEAR EDGE: pass AND pooled hit >= 57% AND average move >= +5 bp.
