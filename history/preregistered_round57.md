# Round 57 — the FOMC-cycle "even weeks" and options-expiration week (written 2026-12-13, before results)

Cieslak, Morse & Vissing-Jorgensen (Journal of Finance 2019, data 1994-2016): since 1994 the stock market earned its
whole premium in even weeks of FOMC cycle time. Day 0 = scheduled FOMC announcement day; the cycle starts at day -1
(the session before an announcement). Even weeks = trading days -1..3, 9..13, 19..23, 29..33. Odd weeks averaged
about -0.1%.
K1 (PRIMARY): daily S&P (SPY, real, close to close) returns on even-week days vs all other days.
PASS K1: even minus other > 0 with one-sided p < 0.05 in 2017-2026 alone (after their sample: a true out-of-sample
test), and > 0 in 1994-2016 (replication).
K2 (secondary): options-expiration week (Mon-Fri of the week with the third Friday) vs other days, same rule
(no publication split: 2000-2012 and 2013-2026 both > 0, pooled p < 0.05).
Account test for a passer: hold UPRO on those days when the live 3x system (E4 + pre-holiday) is otherwise in cash.
Keep only if 2013-26 CAGR rises, worst drop is not more than 3 points worse, and 1999-2012 simulated CAGR does not fall.
Also reported: UPRO held only on those days (no other rules).

## Results (2026-12-13)
K1 FOMC even weeks: 1994-2016 +0.098%/day vs -0.024% on other days (diff +0.122, p<0.0001: replicates the paper);
2017-2026 OUT OF SAMPLE +0.019%/day vs +0.104% (diff -0.085, p 0.97) -> FAILED (gone after publication).
K2 OPEX week: 2000-12 diff +0.001, 2013-26 diff -0.053, pooled p 0.78 -> FAILED.
