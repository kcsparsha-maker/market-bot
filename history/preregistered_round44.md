# Round 44 — new ways to use a tested edge with buy-only options (Level 2, $200-300)

Written 2026-12-12, BEFORE any of these option results were computed.
All fills: buy at the ask, sell at the bid (real ThetaData 5-minute quotes). Fee $0.03/contract/side.
Return per trade = (exit bid - entry ask) / entry ask. p-values: one-sided, trades averaged per day first
(day-clustered), normal approximation. "Halves" = 2022-23 vs 2024-26 unless stated.

## Test A — STRONG level break as a 0DTE trade
Events: the exact Round 42 break definition (2 closes beyond PDH/PDL or 9:30-10:00 range, 10:00-15:00, first per
level), rebuilt with timestamps on SPX (-> SPY options) and NDX (-> QQQ options), 2022-01-01 .. 2026-12-11, days with
a same-day expiry. STRONG = frozen breakscore GBM (trained < 2022) p >= 0.4695.
Entry: at the close of the confirming 5-min bar, buy the 0DTE option in the break direction (call up, put down),
strike nearest the put-call-parity spot (ATM).
Exit (primary, E1 = the model's own rule): sell at the close of the first later bar where the index touches the target
(level +/- 0.5 ATR) or closes back through the level; else at 15:55.
PASS A: STRONG trades, SPY+QQQ pooled: mean > 0 with p < 0.05, mean > 0 in both halves, mean > 0 for each fund.
Secondary (Benjamini-Hochberg across them, informative): A2 one strike OTM; A3 "let winners ride" (after the target
touch, hold until a 5-min close back through the target, else 15:55); A4 invalidation-only exit (close back through
level, else 15:55); A5 entry 5 minutes late; A6 GBM adds value (STRONG mean - other breaks mean > 0).

## Test B — overnight-bounce nights with next-expiry calls
Signal: the live signals.at_close rule (selloff parts H3/H4/H6/H8; tiers BASIC/GOOD/STRONG), computed on each fund's
own daily data, closes 2020-01-02 .. 2026-12-10, SPY and QQQ.
Trade: buy the nearest-expiry call (expiring after today; normally tomorrow) with the first strike at or above the
parity spot, at the ask of the first quote at/after 16:05 if quotes exist then (ETF options trade to 16:15), else the
15:55 quote (noted as a small look-ahead). Sell at the bid at 9:45 next session (primary).
Control: the same trade on 300 random non-signal nights per fund (numpy seed 44).
PASS B: STRONG+GOOD nights, SPY+QQQ pooled: mean > 0 with p < 0.05, mean > 0 in 2020-22 and 2023-26, and signal mean >
control mean (p < 0.05). Secondary: exits 9:35, 10:00, 15:55; BASIC tier; STRONG only.

## Test C — end-of-day strike magnet (pinning)
At 15:00, S = parity spot. M = strike with the largest start-of-day open interest (calls+puts, same-day expiry) within
+/-1% of S. Skip the day if |M - S| < 0.25 x the 15:00 ATM straddle mid. Prediction: the close moves toward M.
C1 (underlying): share of days with sign(close - S) == sign(M - S) > 50%, p < 0.05, both halves, both funds.
C2 (trade): buy the 0DTE option toward M (call if M > S, else put), first strike beyond S toward M, at the 15:00 ask,
sell 15:55 bid. PASS C: C2 mean > 0, p < 0.05, both halves, both funds.
Prior evidence is weak (Cboe 2025: dealer 0DTE gamma hedging is tiny; Whelan 2025 finds no pinning support).

## Test D — buy 0DTE straddles late in the day (exploratory)
ATM straddle bought at 14:00, 15:00 or 15:30 (ask), sold 15:55 (bid). PASS D: any slot mean > 0 with BH-adjusted
p < 0.05, both halves, both funds. Expected to fail (selling at noon was the Round 41 edge).

## Evolution rule
Anything that passes is a live CANDIDATE, never "confident". A rule changed after seeing these results must be
confirmed on data not used here: IWM/DIA options (RUT/DOW breaks) and/or later dates, written down first.

## Results (2026-12-13)
A FAILED: STRONG breaks pushed 60% but ATM 0DTE trades -1.7%/trade (2022-23 +11.5%, 2024-26 -5.7%), p 0.64.
B FAILED: SPY+QQQ STRONG/GOOD nights, next-expiry call 15:55 -> 9:45: +4.0%/trade p 0.24 (SPY +7.8% p 0.065,
  QQQ +0.9%); vs control +5.1 pts p 0.17. $300 one-contract account wiped out in 2020-22. Post-hoc: weekend nights
  +26% (2023-26 only; random Fridays -3.6%), but the 1994-2019 underlying shows no weekend advantage -> treated as noise.
C FAILED: close moved toward the max-OI strike 49.2% of 2,108 days (p 0.76); option toward magnet -19%/trade.
D FAILED: late 0DTE straddle buys -7% to -13% at 14:00/15:00/15:30, both funds, both halves.
