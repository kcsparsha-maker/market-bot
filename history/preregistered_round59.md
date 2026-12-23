# Round 59 — buy tomorrow-expiring straddles at the open, sell at the close (written 2026-12-13, before results)

Muravyev & Ni (JFE 2020): option returns change sign from day to night. Delta-hedged options lose overnight and earn
during the trading day (options are marked down with calendar time, but most movement happens in trading hours).
A straddle that expires tomorrow, bought at the open and sold at the close, skips the overnight drain. Level 2 (two
bought legs). Not tested before: rounds 35/44 bought same-day (0DTE) options or held overnight.

Data: ThetaData real 5-min quotes of the NEXT expiry (1-3 days away) on the 300 random control days per fund already
downloaded for round 44-B (SPY and QQQ, 2020-2026; random days = no selection bias; signal days excluded because they
are picked by that day's own selloff). ATM = strike with the smallest |call mid - put mid| at entry.
P (PRIMARY): buy call + put at the 9:35 ask, sell both at the 15:55 bid. Fee $0.03 per contract per side.
PASS: mean return > 0 with one-sided p < 0.05 (per day), mean > 0 in 2020-22 and 2023-26, pooled SPY+QQQ.
Information: entry 10:00; exit 12:00; per fund; 1-day vs 3-day (weekend) expiries.

## Results (2026-12-13)
P 9:35->15:55, 600 random days: 28% wins, mean -4.87%, median -10.1% (2020-22 -4.39%, 2023-26 -5.21%), p 1.00.
SPY -5.85%, QQQ -3.90%; 1-day -4.19%, weekend -6.06%; 10:00 entry -5.77%; 9:35->12:00 -1.86%. FAILED.
