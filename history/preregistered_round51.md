# Round 51 — bet against S&P 500 "longshot" range contracts on Kalshi (written 2026-12-13, before any price data)

Idea: Kalshi (CFTC-regulated; also offered inside some brokerage apps) lists daily contracts "S&P 500 closes between
X and X+25 at 4pm" and tails ("above"/"below"), priced 1-99 cents and paying $1. Betting markets usually overprice
longshots (the favorite-longshot bias). If cheap S&P range contracts win less often than their price says, buying
"No" on them earns a small, steady edge. Contracts cost cents, so $300 works; no options level needed.

Data: Kalshi public API (no account), series KXINX/INX, settled daily 4pm markets Apr 2022 .. Dec 2026, markets with
any volume. Hourly candles: yes bid/ask at the close of the hour.
Snapshot: 12:00 ET (primary), 15:00 ET (secondary).
Costs: buy No at the No ask (= 1 - Yes bid) plus fee 0.07 x P x (1-P) + $0.01 per contract (Kalshi fee formula plus a
1-cent broker commission; conservative). Hold to settlement.

L (primary): every market whose Yes ask <= 0.15 and Yes bid >= 0.02 at 12:00 -> buy No.
Return per contract = (1 if No wins - cost) / cost.
PASS L: mean return > 0 with one-sided p < 0.05 (markets averaged per day first), mean > 0 in both halves
(Apr 2022-Jun 2024 and Jul 2024-Dec 2026).
Secondary (informative): the same at 15:00; calibration table (price bucket vs how often Yes won); buy Yes on
favorites (Yes bid >= 0.80); tails only vs ranges only.
A pass is a live CANDIDATE; Kalshi prices can change regime, so it would be tracked live before trusting it.

## Results (2026-12-13)
22,814 snapshots, 1,079 days (2022-04 .. 2026-12). Longshots were slightly overpriced (5-10c Yes won 6.8% vs priced 7.4%;
10-20c won 12.8% vs 15.0%) but not by enough to beat the fee + spread.
L (buy No on longshots, 12:00, PRIMARY): n2230, win 94.4%, mean -1.56%, H1 -1.94%, H2 -1.39%, p 0.99 -> FAILED.
15:00: -2.45%. Tails-only +1.8% (n47, p 0.24) / +3.1% at 15:00 (n16) - too few, not pre-registered as primary.
F (buy Yes on favorites): -3.1% / -1.1%. FAILED.
