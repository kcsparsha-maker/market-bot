# Round 26, written down BEFORE testing (2026-12-12): does the dip-buy rule replicate on unseen tickers?

Round 18's Connors RSI(2) dip rule was the strongest win rate found (69-90% on SPY/QQQ/IWM/DIA) but a near-miss on SPY
2018-26 (p=0.059). Frozen rule, nothing tuned: at the close, above the 200-day average AND RSI(2) < 5 -> buy at that close;
sell at the first close above the 5-day average, cap 10 days. Baseline exactly as round 18 (same ticker, same holding
days, random start days that were also above the 200-day average, 200 draws). Data: yfinance adjusted daily, 2009-2026,
halves 2009-2017 / 2018-2026. None of these tickers were used in round 18.

- Group A, funds (14): XLK XLF XLE XLV XLY XLP XLI XLU XLB, EWJ EWG EWU EWC EWA.
- Group B, stocks (16): NVDA TSLA AAPL MSFT AMZN META GOOGL AMD NFLX JPM BA XOM INTC DIS BAC WMT.

Pass per group: pooled win rate above pooled baseline with one-sided p < 0.01 in EACH half, average return above the
baseline in each half, and >= 70% of tickers above their baseline win rate (all years).
CLEAR EDGE: pass AND pooled win rate >= 65% AND average return >= baseline + 0.3% per trade.
A passing group becomes a candidate alert for those tickers (live-tracked, not "confident").
