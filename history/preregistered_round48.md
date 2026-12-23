# Round 48 — buy options right AFTER the earnings crush, in the direction of the reaction (written 2026-12-12, before data)

Idea: the day after a report, implied volatility has just collapsed, so options are at their cheapest. If the stock keeps
drifting in the direction of its earnings reaction (post-earnings drift; documented but weaker in recent years), a
cheap 1-month option bought then could pay. Level-2 friendly (one long option).

Universe and events: the Round 47 list (40 stocks, Yahoo reported dates 2020-03-01 .. 2026-12-01).
D1 = first close after the report. Reaction r = D1 close / P close - 1 (P = last close before the report).
Trade only if |r| >= 5%: r > 0 buy the ATM call, r < 0 buy the ATM put (ATM = smallest |call mid - put mid| at D1),
expiration = first one 21-45 days after D1 (third-Friday monthly preferred). Buy at the D1 ask, sell at the bid at the
close 10 trading days later (end-of-day quotes). Fee $0.03/contract/side.
PASS: mean > 0 with one-sided p < 0.05 (per entry day), mean > 0 in 2020-22 and 2023-26.
Secondary: |r| >= 10%; hold 5 days; the stock's own 10-day drift after D1 (does the drift exist at all here?).

## Results (2026-12-13)
PRIMARY hold 10 days: n522, win 39%, mean +0.9%, median -27.6%, 2020-22 +0.5%, 2023-26 +1.1%, p 0.48 -> FAILED (not significant).
Hold 5 days -1.3%; |move| >= 10% +2.0% (p 0.37, 2020-22 -9.6%). Stock drift after the reaction exists but is small
(+0.56% in 10 days, 55% of the time) - too small to beat the option spread and decay. Average option cost $808 (over budget anyway).
