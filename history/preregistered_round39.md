# Round 39, written down BEFORE pulling any of these option prices (2026-12-12): budget dip-buy calls

User: Robinhood Level 2 (can only buy options), ~$200-300 per trade. SPY/QQQ dip-buy calls looked promising on real
prices (round 35) but cost ~$1,200. The dip-buy signal itself is proven on 30+ tickers (round 26).
Test: every dip-buy signal (round 18 rule: above 200-day average, RSI2 < 5, exit first close above the 5-day average,
max 10 days) 2020-01-02..2026-12-11 on the dip-buy tickers EXCEPT SPY and QQQ (32 tickers). Buy the at-the-money call
in the monthly expiry 21-45 days out (else nearest 21-45 day expiry) at the signal day's closing ASK; take the trade only
if that ask is <= $4.00 (= $400 per contract, known at entry). Sell at the exit day's closing BID.
Strikes use the real (unadjusted for splits) price. ThetaData end-of-day quotes.
(a) primary: sell at the normal dip-buy exit.
(b) descriptive: hold up to 20 days, sell at the first close worth >= +100%, else day 20.
Baseline: same tickers, 40 random days each above the 200-day average, same budget filter, held the median signal hold.
Halves: H1 2020-01..2023-06, H2 2023-07..2026-12.
Pass (a): pooled average > 0 and profit factor > 1.3 in BOTH halves, day-clustered one-sided p < 0.05 over the whole
period, and above the random baseline. Pass -> live CANDIDATE alert in the bot (cheap-call version of the dip-buy).
