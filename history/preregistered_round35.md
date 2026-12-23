# Round 35, written down BEFORE pulling the data (2026-12-12): option plans on REAL prices (ThetaData, VALUE)

Fills: SELL at the bid, BUY at the ask (real spreads), no extra fee (add ~$0.65/contract mentally). SPY options.
Halves: H1 = 2020-01..2023-06, H2 = 2023-07..2026-12.

## 0DTE (SPY contracts expiring the same day; daily from late 2022, Mon/Wed/Fri before)
Snapshots from 5-minute quotes. Settlement = intrinsic value at the 16:00 SPY close (from history 5m stock data / last
quote mid if missing).
- R35-1  Sell the at-the-money straddle at 10:00, hold to expiry. P&L per day in % of credit.
         (a) all days: average > 0 with one-sided p < 0.05 in BOTH halves;
         (b) bot's round-28 group: quiet (1-2) minus loud (4-5) > 0, one-sided p < 0.05 (pooled).
- R35-2  Sell an iron condor at 10:00: short call/put at the money +/- the straddle mid, long wings $5 beyond. Same tests.
- R35-3  Fed days: buy the at-the-money straddle at 10:00, hold to expiry. Descriptive (n ~ 30-50); "promising" if
         average > 0 with p < 0.10.
- R35-4  Strong morning (|z at 10:00| >= 0.6 ATR, round 11): buy the at-the-money 0DTE call (up) / put (down) at 10:00,
         sell at 11:00. Pass: average > 0, p < 0.05 in both halves.
## Swing (end-of-day quotes)
- R35-5  SPY and QQQ dip-buy signals (round 18 rule) 2020-2026: buy (a) the at-the-money call, (b) the ATM/+3% call
         spread, in the monthly expiry 21-45 days out, at the signal day's close ask; sell at the normal exit day's close bid.
         (c) spread held up to 20 days, sold at the first close worth >= +100%. Baseline: same structures on 60 random
         days above the 200-day average. Small n (~20 per fund): reported descriptively; "promising" if average > 0,
         profit factor > 1.3 and above the random baseline for both funds.
Anything passing/promising goes to live tracking as a candidate, not "confident".

## R35-6 (added 2026-12-12 before pulling these strikes): budget spread for a ~$200-300 account
Same SPY/QQQ dip-buy signals and fills. Buy the at-the-money call, sell the call $5 higher (same 21-45 day monthly).
(a) sell at the normal exit; (b) hold up to 20 days, sell at the first close worth >= +100%. Random baseline as R35-5.
"Promising" if average > 0, profit factor > 1.3 and above random for both funds.
