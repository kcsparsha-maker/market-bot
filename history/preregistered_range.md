# Pre-registered: day-range predictor (written 2026-12-20, before any results)

Goal: at the 9:30 open, give a band for where today's HIGH and LOW will land. No direction call.

Model (fixed before testing):
- ER (expected range, %) = average of the last 10 daily (High-Low)/prior Close. Variant B: blend with VIX/sqrt(252) (SPY, QQQ only).
- Up room U = (High-Open)/Open, down room D = (Open-Low)/Open, each divided by ER.
- Bands = quantiles of U/ER and D/ER fit on TRAIN (2010-2019). 50% band uses the 50th pct of each side, 80% band the 80th.
Test: 2020-01-01 to 2026-12-18, untouched by fitting. Tickers: SPY, QQQ, NVDA, TSLA, AAPL, MU.
Pass if: in TEST, the 80% band holds BOTH the high and the low on 60-75% of days (both-sides coverage of two
independent 80% sides ~64%) and each side's coverage is within 75-85%; and ER predicts the range better than
a flat 1-year average range (lower mean absolute error). Report misses honestly; it is a range guide, not a call.

## Result (2026-12-20), test 2020-01-01..2026-12-18, 1,751 days each
Per-side 80% coverage: 78-83% on all six (PASS). Both-sides at 80%: SPY 59, QQQ 59, NVDA 61, TSLA 60, AAPL 62, MU 60
(PASS for 4, SPY/QQQ 1 pt under the 60% bar: borderline FAIL). ER beat the flat 1-yr range on all six (MAE e.g. SPY
0.47% vs 0.61%). Variant B (VIX blend) was not better; using ER. Status: CANDIDATE, range guide only, no direction.
