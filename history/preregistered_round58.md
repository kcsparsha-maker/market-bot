# Round 58 — Bitcoin's "night" vs "day": hold IBIT only while US stock markets are closed (written 2026-12-13, before results)

Idea: since the spot Bitcoin ETFs launched (Jan 2024), traders noticed that Bitcoin tended to rise while US markets were
closed and fall during US trading hours. If real and lasting, buying IBIT at the close and selling at the next open
captures it with $300, no options. Risk: a widely noticed pattern, short ETF history.

Data: IBIT daily open/close (yfinance, 2024-01-11 .. 2026-12-11). BTC-USD hourly candles (Coinbase public API,
2017-07 .. 2026-12) to check whether the split existed before the ETFs: US session = 9:30-16:00 ET on NYSE trading days,
"closed" = everything else (nights, weekends, holidays).
O1 (PRIMARY): IBIT close->next open ("closed") vs open->close ("open").
PASS O1: closed-period mean > 0 with one-sided p < 0.05 AND closed minus open > 0 with p < 0.05 (IBIT 2024-26), AND in
BTC hourly data closed-period minus US-session mean per trading day is > 0 in BOTH 2018-2020 and 2021-2023 (before the
ETF), AND a $300 account buying IBIT at each close and selling at the next open (0.05% per side) ends above $300 in
2024, 2025 and 2026 separately.
Information: weekends only (Friday close -> Monday open); BITX (2x) version; by year.
A pass is a live CANDIDATE (paper first).

## Results (2026-12-13)
IBIT closed (close->open) +0.125%/night (p 0.079), open -0.084%, closed-open +0.209% (p 0.038). By year: 2024 +0.441%
($300 -> $629), 2025 +0.138% ($312), 2026 -0.214% ($134). $300 every night 2024-26: $291, worst -58%. Weekends +0.20% p 0.24.
BTC hourly closed minus US session: 2018-20 +0.022% (p 0.44), 2021-23 +0.196% (p 0.10), 2024-26 +0.156% (p 0.08).
FAILED: not significant on its own, absent 2018-20, and reversed in 2026.
