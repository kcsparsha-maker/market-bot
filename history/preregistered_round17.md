# Round 17, written down BEFORE testing (2026-12-12): sharpening the stock overnight bounce

Same 20 stocks as stock_rates.json, 2013-2026, score: next open > close.

- R17-1 Double signal: SPY GOOD/STRONG AND the stock's own GOOD/STRONG on the same night, compared with
  SPY GOOD/STRONG nights where the stock had NO own selloff. Pass: double > SPY-only on at least 14 of 20 stocks AND
  pooled two-proportion test p < 0.05 (all 20 stocks pooled; stocks share nights so this is optimistic, which is why
  14 of 20 is also required).
- R17-2 Lagged the market today: the stock's open-to-close return minus SPY's open-to-close return is in the bottom 10%
  of that stock's own previous 250 days (no fitted thresholds) -> next open higher. Published idea: intraday losers tend
  to bounce overnight. Pass: above the stock's normal rate on at least 14 of 20 AND at least 5 of 20 individually p < 0.05.
Report average close-to-open % too. Anything passing becomes a labeled note, not a confident call.
