# Round 52 — Kalshi S&P range contracts vs the options market's fair price (written 2026-12-13, before any R51/R52 result)

Fair value: the probability that the S&P 500 closes inside a contract's range, implied by real SPY 0DTE option prices
(ThetaData 5-min quotes) at the same moment. Digital P(close > x) from adjacent-strike call mids, C(K) - C(K+1), and
put mids, P(K+1) - P(K) (average of the two), interpolated in x; 0/1 beyond the quoted strikes. SPX range -> SPY range
with the SPX/SPY ratio at that time (Dukascopy SPX 5-min close vs SPY put-call-parity spot).
Days: Kalshi daily 4pm markets with a same-day SPY expiry, 2022-04 .. 2026-12. Snapshot 12:00 ET (primary), 15:00.
M: buy Yes when fair - Yes ask >= 0.05; buy No when Yes bid - fair >= 0.05. Costs: fee 0.07 x P x (1-P) + $0.01 per
contract. Hold to settlement.
PASS M: mean return per contract > 0, one-sided p < 0.05 (per day), > 0 in both halves (Apr 2022-Jun 2024,
Jul 2024-Dec 2026). Secondary: margins 0.03 and 0.10; Yes side vs No side; 15:00.
A pass is a live CANDIDATE only.

## Results (2026-12-13)
Kalshi prices track SPY-option-implied odds closely (calibration within ~1-2 points). Every gap >= 5c lost money after fees:
M 12:00 margin 0.05 (PRIMARY): n331, mean -13.5%, p 0.65 -> FAILED. Margins 0.03/0.10 and 15:00 all negative
(-13% to -28%). Buy-Yes side worst (-19% to -57%); buy-No side -3% to -10%. When Kalshi and options disagree,
Kalshi is not the one that is wrong often enough to pay the spread.
