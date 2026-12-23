# Round 32, written down BEFORE testing (2026-12-12 14:55 ET): checks with REAL option-derived data

## R32-A  0DTE quiet/loud read re-tested with the real 1-day volatility index (VIX1D, from 2023-04)
Round 28 used VIX (a 30-day index) as a stand-in for 0DTE prices. VIX1D is CBOE's index built from real same-day/next-day
SPX options. Frozen round-28 model (10:00 version, fit 2015-2020, nothing refit) assigns each SPX day a group 1-5.
Implied rest-of-day move IM1 = open x VIX1D(open)/100/sqrt(252) x sqrt(6/6.5). A fair at-the-money straddle costs
about 0.8 x IM1. Seller P&L (in IM1 units) = 0.8 - |close - 10:00 price| / IM1. Days: SPX 2023-04-24 .. 2026-12-11.
Pass: groups 1-2 average seller P&L > 0, groups 4-5 below groups 1-2, difference p < 0.01 (one-sided t-test).
Also reported: all-days average (is 0DTE premium over- or under-priced on average?) and by year.

## R32-B  Real put-selling returns after our signals (CBOE PutWrite index ^PUT, 1996-2026, real SPX option prices)
At each close: (a) SPY dip-buy signal (above 200d, RSI-2 < 5); (b) VIX >= 25; (c) VIX above VIX3M (panic, from 2006).
Outcome: ^PUT return over the next 10 and 20 trading days. Baseline: ^PUT over all 10/20-day windows in the same half.
Signals thinned to >= 10 (20) days apart so samples don't overlap. Halves: 1996-2010, 2011-2026.
Pass per signal/horizon: above baseline in both halves AND pooled one-sided p < 0.05.
Also reported: SPY return over the same windows (put-selling vs owning shares after the signal).
