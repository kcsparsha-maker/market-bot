# Round 41, written down BEFORE running (2026-12-12): how profitable are 0DTE credit spreads, and which kind?

Real 5-minute ThetaData quotes, SPY and QQQ 0DTE 2020-2026. Sell at the bid, buy at the ask (entry and any early close).
Held positions settle on the ETF's closing price. Result per trade = profit / max risk (width - credit).
Grid (all built before looking): entry 10:00 / 12:00 / 14:00; short strikes at +/- 0.5x, 1.0x, 1.5x the at-the-money
straddle mid; width $2 / $5; shape = iron condor, put credit spread only, call credit spread only; management = hold to
close, take profit when it costs <= 50% of the credit to close, stop when it costs >= 2x the credit to close.
Tests:
- R41-1 (confirmatory): the exact round-35 condor (10:00, 1.0x, $5, condor, hold) on QQQ (never tested).
  Pass: average > 0 with p < 0.05 in both halves (2020-23H1, 2023H2-26).
- R41-2 (search): pick the 5 best grid configs by SPY 2020-01..2023-06 average only (min 150 trades), then score them on
  SPY 2023-07..2026-12 and QQQ 2023-07..2026-12 (new dates; QQQ also a new fund). Pass: average > 0 with day p < 0.01
  (BH 10% over 10 scores) on BOTH, and profit factor > 1.2 on both.
Descriptive only: the whole grid on both funds, by year.
