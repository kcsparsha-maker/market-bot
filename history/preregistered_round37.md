# Round 37, written down BEFORE building the trade set (2026-12-12): why do 0DTE long winners win?

Goal: learn what separates winning from losing bought 0DTE options, then test whether picking trades by it makes money.
Trade set: every SPY 0DTE day 2020-2026 (real 5-minute ThetaData quotes), entry times 10:00, 10:30, 11:00, 11:30, 12:00,
13:00, 14:00, both a call and a put at the money (= 14 candidate trades per day). Buy at the ask; exits on bids:
- X1 = user's rule: stop -20% (fills at the bar's bid, gaps included), else hold to 15:55
- X2 = stop -20%, take profit +100%, else 15:55
- X3 = no stop, hold to 15:55
Entry features (known at entry): side, time, z (price vs yesterday's close / ATR, signed by side), move since the
open / ATR (signed), position in today's range so far (signed), range so far / ATR, price vs today's average price / ATR
(signed), opening-range state (broke its high/low, signed), gap / ATR (signed), yesterday's move (signed), yesterday's
range / ATR, ATR %, VIX at the open, option price / (ATR x sqrt(time left)) (= how expensive vs a normal move),
option bid-ask spread %, Fed day, Monday, Friday.

LEARN set: 2020-01-01 .. 2023-06-30 only. SEALED set: 2023-07-01 .. 2026-12-11, scored ONCE at the end.
Step A (descriptive, learn set): winners vs losers for each feature (means, t-stats, by fifths).
Step B (selection, learn set only): (1) 1-2 condition rules on the features (cuts = learn-set quintiles), ranked by
  the lower 90% bound of average X1 return, min 150 trades; top 10 go to sealed. (2) numpy GBM (depth 3, 200 trees,
  lr 0.05, min_leaf 100) predicting X1 return > 0; trades taken where its probability is in the top 10% of learn-set
  predictions.
Pass (sealed): average X1 return > +5% per trade with one-sided p < 0.01 (BH 10% across the 11 sealed tests), profit
  factor > 1.3, at least 0.5 trades/week, AND above the same-side-same-time unfiltered average in the sealed years.
A pass goes to the bot as a live CANDIDATE alert; nothing else.
