# Round 66 (written 2026-12-20 BEFORE results): two Instagram methods (bpt.nq reels) as testable rules

## G. GEX walls ("call wall = ceiling, put wall = floor, above the gamma flip walls hold, below they break")
Data: SPY same-day-expiry open interest (history/theta/oi_SPY.pkl, 2022-2026) + SPY daily OHLC (unadjusted).
Call wall = strike with the most call OI between the open and +3%; put wall = most put OI between -3% and the open.
Baseline: the chance a random level at the same distance holds, from the day-range model (U/ER, D/ER empirical
distribution 2010-2019, ER = 10-day avg range). G1 PASS if call-wall "high stays at or under it" beats baseline by
>= 5 points with one-sided p < 0.05 (same for put wall / low). G2 gamma flip (flat IV = prior VIX, Black-Scholes,
0DTE to 4pm): hold rate (both walls) with open above flip minus below flip >= 10 points, p < 0.05.
G3 net drift (signed premium flow): needs trade-by-trade options flow with aggressor side; not in my data -> UNTESTED.

## V. Volume profile ("thin zones price flies, fat zones it chops; P = buyers, b = sellers")
Data: 5-minute bars 2015-2026 (Dukascopy SPX, NDX; NVDA, TSLA stocks). Profile = prior 5 sessions' volume by price
bin (0.1% bins). HVN = bins in the top 30% by volume, LVN = bottom 30% (inside the 5-day range).
V1: |5m bar move| / ATR is >= 15% larger for bars that open in an LVN than in an HVN, in >= 80% of years. PASS/FAIL.
V2: prior-day shape P (POC in top third of day range) vs b (bottom third): next session open->close up rate
P minus b >= 5 points in sealed 2022-2026 AND same sign in 2015-2021.
V3: "price crosses the thin gap fast": when a bar enters an LVN, the next HVN (in that direction) is reached the
same day more often than a same-distance level in the HVN direction is reached normally... kept simple: reach rate
of the next HVN after entering an LVN vs reach rate of the same distance from a random bar (same day, same side).
Pass: >= 5 points better, p < 0.05.
All passes = CANDIDATES only.

## Results (2026-12-20) -- all FAIL, no candidates
G1 call wall: held 78.0% vs 76.2% same-distance baseline (+1.8, p=0.03, needed +5). Put wall 80.4% vs 79.8% (+0.7, p=0.24).
G2 gamma flip: both walls held 57.9% above vs 61.5% below (opposite of the claim).
G3 net drift: untested (no options trade-flow data).
V1 thin vs fat zones: LVN bars moved only +0.7% (SPX), +2.1% (NDX), +5.6% (NVDA), +8.4% (TSLA) more; needed +15% in 80% of years (got 0-1).
V2 P vs b shapes: P-b next-day up -5.5 / +1.3 / -0.5 / -4.3 pts in 2022-26; signs flip between periods.
V3 thin-zone crossing to next fat zone: -0.1 / +0.8 / +0.3 / -0.2 pts vs same-distance baseline.
