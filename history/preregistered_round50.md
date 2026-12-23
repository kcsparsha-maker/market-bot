# Round 50 — fill the idle 3x account with the dip-buy edge on 30 more tickers (written 2026-12-13, before running)

The plain E4 3x account (rounds 45-46) sits in cash ~80% of the time. The dip-buy rule (RSI2 < 5 above the 200-day
average; exit at the first close above the 5-day average or after 10 days) replicated on 30 unseen tickers in round 26
(sector/country funds and big stocks, ~3 setups a week in total). Here those 30 are traded as ordinary 1x shares
(fractional shares make $300 workable), entries/exits at the close, 0.05% slippage per side, total-return prices,
2013-01-01 .. 2026-12-10, equal split among all open positions, cash otherwise.

Tickers (dipbuy.FUNDS minus SPY/QQQ/IWM/DIA): XLK XLF XLE XLV XLY XLP XLI XLU XLB EWJ EWG EWU EWC EWA NVDA TSLA AAPL
MSFT AMZN META GOOGL AMD NFLX JPM BA XOM INTC DIS BAC WMT.

D1: the 30-ticker dip-buy account alone (1x).
D2: E4 (3x ETFs on SPY/QQQ/IWM/DIA signals: overnight bounce, dip-buy, month-end) + D1, one account.
Judging (fixed now): D2 replaces E4 as the tracked system only if its CAGR beats E4 in BOTH 2013-2019 and 2020-2026
and its worst drawdown is no worse than -40%; then also run D2 on 1999-2012 (simulated 3x, tickers that existed) and
require it to beat E4 there too, since that check overturned the round-46 pick.

## Result (2026-12-13): D2 FAILED the judging rule
D1 per trade +0.50% (69% wins) but as an account (equal split, 1x single stocks) 3.2%/yr, worst -59%; D2 7.4%/yr
(2020-26 -0.8%/yr) vs E4 19.0%. E4 stays.

## Addendum R50-B (descriptive, written before running): the passed midday condor on a real $300 account
Round 41 data (history/long/spreads_SPY.pkl and _QQQ, real bid/ask): 12:00 condor, dist 0.5, hold, width $2 and $5.
$300 start, one condor per day when its max loss fits the balance (else skip), $0.20 fees per condor, by period
2020-22 and 2023-26. Shows the path (can a bad streak wipe out $300?). No pass rule (the strategy already passed).

## Result R50-B: position size kills a $300 condor account
One condor/day, $300 start, real prices: SPY $2-wide 2020-22 ended $1,998 but fell to $92 (-77%); SPY $2-wide 2023-26
wiped out after 14 trades; QQQ $2-wide wiped out in both periods; $5-wide mostly unaffordable. The edge (+3 to +6% of
risk per trade, 17-20% full-loss days) needs ~5% of the account at risk per condor (Kelly ~11%): ~$2,500+ per
$2-wide condor. Warning added to the condor alert (odte.condor_setup).
