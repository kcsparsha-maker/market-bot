# Round 47 — buy the straddle before earnings, sell it BEFORE the report (written 2026-12-12, before any data)

Idea (published: Gao, Xing & Zhang, JFQA 2018, "Anticipating Uncertainty: Straddles around Earnings Announcements"):
implied volatility rises predictably in the days before an earnings report. Buying a few days before and selling at
the last close before the report collects that rise and never sits through the post-report "IV crush".
Level-2 friendly (two long legs, no selling) and cheap on $20-70 stocks.

Universe (fixed now, 40 liquid optionable stocks): AAPL MSFT AMZN GOOGL META NVDA TSLA NFLX AMD INTC MU CSCO BAC WFC C
JPM F GM T PFE MRNA KO NKE DIS SBUX PYPL UBER LYFT SNAP ROKU SHOP ZM PLTR SOFI HOOD RIVN DKNG BA CCL AAL.
Events: Yahoo earnings dates (reported, not estimates) 2020-03-01 .. 2026-12-01.
P = last close before the report (report day if after the close, else the session before).
Entry: close 3 trading days before P. Exit: close of P.
Option: the first expiration after the report (on/after the report day; strictly after if the report is after the close),
ATM strike = the strike with the smallest |call mid - put mid| at entry; buy call + put at the ask, sell both at the bid
(ThetaData end-of-day quotes). Fee $0.03/contract/side.

PASS: mean straddle return > 0 with one-sided p < 0.05 (events averaged per entry day first), mean > 0 in both 2020-22
and 2023-26.
Secondary (informative): entry 5 days before P; entry 1 day before P; fills at the mid (if limit orders filled at mid);
by straddle cost (<= $300, $300-700, > $700); call-only.
A pass is a live CANDIDATE.

## Results (2026-12-13)
R47 PRIMARY (entry 3 days before, ask/bid): n1053, 33% wins, mean -3.7%, median -6.5% (2020-22 -2.3%, 2023-26 -4.6%),
p 1.00 -> FAILED. Entry 5 days -4.8%, 1 day -3.9%. Information: mid-price fills +2.8% (p 0.0002) -> the IV run-up
is real but the bid/ask spread (~6.5% round trip on the straddle) eats it; call-only +2.9% (p 0.07); all cost buckets
negative; 10 of 40 tickers positive.
