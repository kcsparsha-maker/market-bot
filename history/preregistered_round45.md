# Round 45 — leverage without option premium, and renting the Fed-day premium

Written 2026-12-12, after Round 44 tests A, C and D failed (every 0DTE long lost: options are priced richly) and
BEFORE any Round 45 result was computed.

Idea: the edges that survived years of testing are in TIMING the market (overnight selloff bounce, dip-buy, month-end),
and options eat them because buyers pay the volatility premium. 3x ETFs (UPRO = 3x S&P 500, TQQQ = 3x Nasdaq-100,
TNA = 3x Russell 2000, UDOW = 3x Dow) give the same leverage with no premium and need no options level; Robinhood
allows fractional shares, so $300 works.

Data: real daily prices (yfinance, split-adjusted, not dividend-adjusted). Signals always from the 1x fund
(SPY, QQQ, IWM, DIA). Slippage 0.05% per side. Window 2013-01-01 .. 2026-12-10 (the overnight rule was searched on
1994-2013 only). Halves: 2013-2019 vs 2020-2026. p: one-sided, day-clustered, normal approximation.

## E1 overnight selloff bounce with 3x ETFs
Signal: live signals.at_close rule, tiers STRONG or GOOD, on SPY -> buy UPRO at the close, sell next open; on QQQ ->
TQQQ. PASS E1: pooled mean > 0 with p < 0.05, both halves > 0, and above the random-night mean (all non-signal nights)
with p < 0.05.

## E2 dip-buy with 3x ETFs
Signal: Connors rule on the 1x fund (RSI(2) < 5 and close > 200-day average) -> buy the 3x ETF at the close; sell at
the close of the first day the 1x fund closes above its 5-day average. SPY->UPRO, QQQ->TQQQ, IWM->TNA, DIA->UDOW.
PASS E2: pooled mean per trade > 0 with p < 0.05 and both halves > 0.

## E3 month-end rebalancing with UPRO
Signal: SPY minus TLT month-to-date return <= -1.68% at the close of the 4th-last session -> buy UPRO, sell at the
close of the last session. PASS E3: mean > 0 with p < 0.05 (small n; informative if not).

## E4 $300 account (report only, no pass rule)
All E1-E3 signals together, equal split among open positions, compounding, 2013-2026: final value, yearly returns,
worst drawdown, worst single day; compared with buying and holding UPRO and SPY.

## F pre-Fed drift with a 0DTE call, sold before the 2:00 pm statement
On scheduled FOMC statement days with a same-day expiry, buy the ATM call at the 10:00 ask, sell at the 13:55 bid
(before the statement, so the event premium is still in the price and the crush is avoided). SPY and QQQ, 2020-2026.
Control: the same trade on every other day. PASS F: FOMC mean > 0 with p < 0.05, above control, both funds > 0,
2020-22 and 2023-26 both > 0. Small n (~55 per fund), so a pass is a candidate only.

Anything that passes is a live CANDIDATE, never "confident".
