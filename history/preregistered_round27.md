# Round 27, written down BEFORE testing (2026-12-12): can the dip-buy rule be improved?

Base V0 (round 18/26, kept as-is no matter what): above 200-day average AND RSI(2) < 5 -> buy at close; sell at the first
close above the 5-day average, max 10 days. All returns minus 0.02% per round trip.

Fixed variant list (nothing else will be tried):
- V1 exit at the first close above the previous close ("first up day")
- V2 exit when RSI(2) > 70 (max 10 days)
- V3 deeper entry: RSI(2) < 2
- V4 market filter: also SPY above its own 200-day average at entry
- V5 panic filter: skip entries when VIX closed above 30
- V6 stop: also exit at the close if price is >= 2.5 ATR(14) below entry
- V7 shorter cap: max 5 days instead of 10
- V8 market filter + panic filter (V4 + V5)

Score per variant: profit factor (sum of gains / sum of losses), average % per trade, win rate, worst trade, trades/week.
Steps
1. SEARCH: 34 round-26 tickers, 2009-2017. A variant moves on only if BOTH profit factor and average % per trade beat V0.
2. CONFIRM (sealed): the same 34 tickers 2018-2026 AND 20 never-used tickers 2009-2026
   (stocks V MA UNH HD CVX ORCL CRM ADBE QCOM AVGO COST KO PFE CSCO PEP MRK; funds SMH IBB EEM EFA).
   Pass = profit factor AND average % above V0 on BOTH confirm sets, and win rate not more than 3 points below V0.
A passing variant is added to the bot as an extra line ("improved version"), V0 stays the main rule.
