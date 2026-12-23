# Round 21, written down BEFORE testing (2026-12-12): should stock calls skip earnings nights?

Stocks: the 20 in stock_rates.json. Earnings dates from yfinance get_earnings_dates (limit 60, ~15 years).
An "earnings night" = the stock reports after that day's close (timestamp >= 16:00 ET) or before the next day's open
(timestamp < 9:30 ET on the next trading day). Calls = SPY GOOD/STRONG or the stock's own GOOD/STRONG (own_ok stocks),
2013-2026. Score: next open > close.

R21: compare call hit rate on earnings nights vs other call nights, pooled over the 20 stocks.
Decision rule (risk control, not an edge): if pooled earnings-night calls are NOT above the stocks' normal rate
(one-sided p >= 0.10 vs normal) while non-earnings calls are, the bot skips stock calls on earnings nights and says why.
Also reported: average |close-to-open| move on earnings nights vs others.
