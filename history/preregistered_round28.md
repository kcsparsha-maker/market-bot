# Round 28, written down BEFORE testing (2026-12-12): is there a 0DTE edge in our move-size forecasts?

0DTE options price an expected move. Direction is a coin flip (rounds 7-25), so the only possible edge is knowing the
SIZE of the move better than the option price does. No free history of real 0DTE prices exists, so the market's guess is
proxied by the volatility index at the open: VIX for SPX, VXN for NDX (yfinance daily Open).
IM = index price x VIX/100 / sqrt(252) x sqrt(hours left / 6.5)  ("implied move" for the rest of the session).
Realized = |4:00 close - price at decision time| (what an at-the-money 0DTE straddle pays at expiry).
Data: SPX + NDX 5-minute 2015-2026 (round 22 tables + open_days_full). Fit 2015-2020, sealed test 2021-2026.

Decision times: 10:00 (round 14 inputs: first-30 range, yesterday's range, overnight range, |9:30-10:00 move|, Fed,
Monday) and 9:30 (round 8 inputs: |gap|, overnight range, yesterday's range, ATR%, overnight volume, Monday, |pre-market|).

- R28-1 (does our forecast know something the option price doesn't?): linear model of log(realized / IM) on our
  inputs (fit 2015-20). Pass: on 2021-26 its mean squared error is >= 5% below the constant-only model (which already
  absorbs the average gap between implied and realized), at 10:00 AND at 9:30.
- R28-2 (straddle buckets): seller P&L per day, in IM units = s - realized/IM, where s is set so the 2015-20 average
  seller P&L is 0 (assumes fair pricing on average, so only the SORTING is tested). Days split in 5 groups by the
  model's predicted log(realized/IM) (cut points from 2015-20). Pass on 2021-26: quietest group P&L > 0 and loudest < 0,
  difference p < 0.01 (t-test), and group averages in order (Spearman >= 0.8), at 10:00 AND at 9:30.
- R28-3 (descriptive): share of days the move stays inside 1x IM by group; same per index; by year.

A pass means: on "quiet vs priced" days the bot can say premium SELLING had the edge, on "loud vs priced" days BUYING.
It does NOT prove profits on real 0DTE prices (proxy; fees, spreads, real 0DTE IV differ). Live tracking required.
