# Round 61 — the other side of the month-end rebalancing flow: bonds (written 2026-12-13, before results)

The live month-end rule (round 7; 3x version in round 45): when stocks LAG bonds by 1.68%+ month-to-date, pension
rebalancing buys stocks in the last 3 sessions (SPY up 70%). The mirror (round 7): when stocks BEAT bonds by 3.2%+,
the last 3 sessions were weak for stocks (SPY -0.26% avg). The flow should go INTO bonds then, never tested.
Signal at the close 4 sessions before month end (same as monthend.py): SPY minus TLT total return since the prior
month's last close >= +3.2%. Hold from that close to the month's last close.
M1 (PRIMARY): TLT (real, adjusted) per trade, 2002-08 .. 2026-11.
PASS M1: mean > 0 with one-sided p < 0.05, > 0 in 2002-2013 and 2014-2026.
M2 (information): SPXU (3x inverse S&P) on the same windows.
Account (if M1 passes): add TMF (3x bonds) on these windows to the live 3x system (E4 + pre-holiday), 2013-26 real
prices. Keep only if CAGR rises and the worst drop is not more than 3 points worse.

## Results (2026-12-13)
M1 TLT when stocks beat bonds 3.2%+: n99, up 67%, +0.532%/window (all month-ends +0.359%), 2002-13 +0.651%,
2014-26 +0.425%, p < 0.0001 -> PASS. M2 info: SPXU same windows +0.589% (55% up).
Account: live system $4,048 (20.5%/yr, -34%) -> + TMF on M1 windows $6,853 (25.2%/yr, -33%) -> KEEP (candidate).
Robustness (information, data not used above): S&P TR vs VUSTX 1988-2002 (before TLT existed): beat 3.2%+ n42 up 83%
+1.07%; neutral n89 up 81% +0.81%; lagged n43 up 91% +0.90% (any 3 sessions +0.11%). 2002-26 VUSTX: +0.71/+0.41/+0.66%.
-> the bond month-end rise is broad (likely bond-index duration extension buying), not only after stocks beat bonds.

## Addendum R61-B (written after seeing the per-window numbers above, before any account result for it)
B: TMF on EVERY month-end window (last 3 sessions), not only M1 months. Account test vs "live + M1": keep B instead of
M1 only if 2013-26 CAGR is higher AND the worst drop is not more than 3 points worse. Information: 2002-2012 with
simulated 3x bonds (3x TLT daily, 1%/yr drag) and simulated 3x stocks (round 46-B method).

## R61-B results (2026-12-13)
2013-26 real: live $4,048 20.5% -34% | + TMF M1 months $6,853 25.2% -33% | + TMF every month-end $7,308 25.7% -29%
-> rule met: use B (every month-end). TMF windows alone: $818, 7.5%/yr, worst -24%; up every year 2009-2025, 2026 -15%.
2002-12 simulated (information): live 12.2%/yr -44% -> + B 26.8%/yr -41% (bond drag 1%/yr) / 26.4% -41% (4%/yr).
Wired into lever3x paper account + bot alerts (3:50 heads-up 4 sessions before month end; sell reminder on the last
session; 12:50 on 1:00 pm early-close days). CANDIDATE.
