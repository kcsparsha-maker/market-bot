# Round 63 — price-action confluence scan on SPY / QQQ / NVDA (written 2026-12-13, before any results)

Goal: find which chart setups a discretionary trader watches actually have an edge, and which confluences improve them.
Data: Dukascopy 5-minute bars, regular hours 09:30-16:00 ET. SPY = S&P 500 index (SPX), QQQ = Nasdaq-100 (NDX), NVDA.
Every setup is decided on a completed 5-minute bar close; entry = next bar's open; exit = 15:55 bar close (same day).
One trade per setup per side per day (first signal only); signals only between 09:45 and 14:30.
Costs: 0.02% per side (SPY/QQQ), 0.04% per side (NVDA).
LEARN = 2017-2021 (look freely). SEALED = 2022-2026-12-11 (scored once).

Setups (each has a long version and a mirrored short version, scored together as one setup, short = minus return):
S1 PDL/PDH sweep-and-reclaim: price trades below the prior-day RTH low, then a bar CLOSES back above it -> long
   (mirror: above PDH then closes back below -> short). "Stop hunt / liquidity grab".
S2 Failed opening-range break: 30-minute OR (09:30-10:00). Price breaks below OR low, then a bar closes back inside -> long.
S3 Opening-range breakout: a bar closes above OR high -> long (classic ORB; baseline).
S4 VWAP reclaim: price was below VWAP at 10:30; later a bar closes above VWAP -> long.
S5 Trend pullback: first hour (09:30-10:30) closes above VWAP and above the open; later a bar's low touches VWAP and
   the bar closes above VWAP -> long.
S6 Fair value gap (ICT): a 3-bar bullish gap (bar3 low > bar1 high) forms; later price trades back into the gap and a bar
   closes above the gap's top -> long.
S7 PDH/PDL breakout and hold: a bar closes above PDH, the next bar also closes above it -> long.

Confluences (each setup re-scored when the condition is true vs false; long side shown, mirrored for shorts):
C1 daily trend: prior close above its 20-day average.  C2 gap in the trade's direction at the open.
C3 relative volume: the signal bar's volume above its 20-day average for that time of day.
C4 ATR room: distance to the day's 15:55 is unknown, so instead: the signal comes before 11:30.
C5 market agreement (NVDA only): the S&P is on the same side of its own VWAP.

PRIMARY (pass = live CANDIDATE, never "confident"):
 For each of the 7 setups: pooled mean return per trade after costs over SPY+QQQ+NVDA, p one-sided clustered by day.
 PASS = SEALED mean > 0 with Benjamini-Hochberg-adjusted p < 0.05 across the 7 setups, LEARN mean > 0, and the
 SEALED mean > 0 on at least 2 of the 3 tickers.
Confluence rule: a confluence counts only if, in SEALED, the setup's mean with the confluence beats without it
 (difference p < 0.05 one-sided, BH across the 7x5 grid) AND it did so in LEARN too.
Information: win rate, average win/loss, plus the same scan on 14 other stocks (AAPL AMD AMZN BA BAC DIS GOOGL INTC
 JPM META(FB) MSFT NFLX TSLA WMT XOM) 2017-2026 as an extra out-of-sample check for anything that passes.

## Results (2026-12-13)
All 7 setups FAILED. SEALED 2022-26 mean per trade after costs: S1 sweep-reclaim -0.094%, S2 failed OR break -0.096%,
S3 ORB -0.008%, S4 VWAP reclaim -0.107%, S5 trend pullback +0.003%, S6 fair value gap -0.050%, S7 break-and-hold
+0.026% (p 0.25). LEARN 2017-21: all 7 negative. Win rates 44-52% with average win = average loss.
No confluence passed BH (best: S7 + S&P agrees for NVDA +0.45 p 0.037 raw, BH 0.64; S1 before 11:30 +0.12 p 0.019 raw,
learn -0.04).

## Addendum R63-B (written after the results above, before running it): trader-style exits
Same signals. Stop = lowest low (long) / highest high (short) of the signal bar and the 2 bars before it; target =
entry + 2 x risk; if both are touched in one bar, count the stop. Otherwise exit 15:55. Result in R (risk units) and in
% after costs. PASS = SEALED mean % > 0 with BH p < 0.05 across 7 setups AND LEARN mean > 0.

## R63-B results (2026-12-13)
All 7 FAILED: SEALED -0.061% .. -0.004% per trade; average R -0.06 .. +0.05 before costs; targets hit 24-32%, stops 53-66%.
