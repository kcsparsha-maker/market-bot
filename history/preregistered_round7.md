# Round 7, written down BEFORE testing (2026-12-12): published effects on new data

Each idea comes from published research, so the idea itself wasn't found by searching our data.
Split: first 60% of days = train, last 40% = test (unless stated). Pass = right direction and p < 0.05 on
train AND test (or on the full sample AND the period after publication where noted).

## R7-1 Intraday momentum (Gao, Han, Li & Zhou 2018): the first half hour predicts the last half hour
Data: 5-minute SPX and NDX 2022-2026 (never used for this).
- Signal: return from yesterday's 4:00 close to 10:00 today. Outcome: 3:30 -> 4:00 return. Prediction: same sign.
- Base rate for "same sign" = pa*pb + (1-pa)(1-pb) from the period's own up-rates (not 50%).
- Variant fixed now: only days where |signal| is in the top 30% (threshold from train).
- Also reported: avg return of trading 3:30 -> 4:00 in the signal's direction (points and %).
- Replication: SPY 1-hour bars from yfinance (last ~730 days): 9:30-10:30 bar incl. overnight vs 3:30-4:00 bar.

## R7-2 Pre-FOMC drift (Lucca & Moench 2015): stocks rise into scheduled Fed announcements
Data: scheduled FOMC announcement dates from federalreserve.gov, SPY daily 1994-2026.
- Outcome A: close the day before -> close on announcement day. Outcome B: close before -> next open (overnight).
- Pass: avg and up-rate above normal days, p < 0.05 on 1994-2026, and still above normal after 2015
  (post-publication).
- 5-minute check 2022-2026: close the day before -> 1:55 pm on announcement day (before the 2:00 statement).

## R7-3 Month-end rebalancing: pension funds sell stocks at month end after stocks beat bonds
Data: SPY and TLT daily, 2003-2026.
- Signal: SPY minus TLT return from the last close of the prior month through the close 4 sessions before
  month end. Outcome: SPY return over the last 3 sessions of the month.
- Prediction: top third of the signal (stocks beat bonds) -> weaker last-3-day returns than the bottom third.
- Pass: top-third avg < bottom-third avg, p < 0.05 (t-test) on train and test.

## R7-4 Where the 9:30 open sits vs the overnight range -> first hour
Data: 5-minute SPX/NDX 2022-2026. Overnight range = 6:00 pm - 9:30 am high/low.
- Open above overnight high -> 9:30-10:30 up?  Open below overnight low -> down?  Open inside -> no call.
- Pass: hit rate above the base, p < 0.05 on train and test.
