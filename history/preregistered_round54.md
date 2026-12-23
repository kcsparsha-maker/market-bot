# Round 54 — intraday momentum with 3x ETFs (written 2026-12-13, before any result)

Idea: on days the market breaks out of its normal "noise area" it tends to keep going into the close, partly because
option dealers who are short gamma must hedge in the same direction (Baltussen, Da, Lammers & Martens, JFE 2021;
Gao, Han, Li & Zhou, JFE 2018; Zarattini, Barbon & Aziz 2024 "Beat the Market" on SPY 2007-early 2024).
No options needed: UPRO/SPXU (S&P) and TQQQ/SQQQ (Nasdaq) are bought, never shorted. These are day trades.

Data: Dukascopy 5-min SPX and NDX, 2015-01 .. 2026-12 (bar times = start; price at time t = close of the bar
before t). Index prior close = close of the 15:55 bar.
Noise area (Zarattini et al.): sigma(t) = average over the previous 14 sessions of |price(t)/open - 1|.
Upper = max(open, prior close) x (1 + sigma(t)); lower = min(open, prior close) x (1 - sigma(t)).
Checks every half hour 10:00 .. 15:30. Above upper -> buy the 3x bull fund; below lower -> buy the 3x bear fund.
Exit at a later check if price falls back through max(upper, VWAP) (long) / min(lower, VWAP) (short), else at 16:00
(close of the 15:55 bar). VWAP uses Dukascopy tick volume as the weight.
3x fund value = 1 +/- 3 x (index / prior close - 1) (daily reset). Cost 0.05% per side.

B1 (PRIMARY): SPX, first signal of the day only (one round trip a day, works in a cash account).
PASS B1: mean per trade > 0 with one-sided p < 0.05 over 2015-2026, AND mean > 0 out of sample (2024-06-01 ..
2026-12-11, after the paper's data), AND a $300 account compounding every trade ends above $300 in 2015-19,
2020-May 2024 and the out-of-sample period.
Secondary (informative): NDX; long-only (bull fund only); all signals with re-entries; last-half-hour rule
(previous close -> 15:30 move of 0.5%+ -> 3x fund in that direction 15:30 -> 16:00).
A pass is a live CANDIDATE only (tracked as paper first).

## Results (2026-12-13)
B1 SPX (PRIMARY) n1792, 33% wins, -0.011%/trade after costs (index move +0.030%), p 0.64; 2015-19 -0.04%,
2020-May24 +0.05%, out of sample -0.07%; $300 -> $213, worst -43%. FAILED.
NDX first signal +0.044%/trade p 0.135 (not significant); long-only and re-entry variants similar; last-half-hour
rule -0.10%/trade (index move ~0) on both. The gross edge (~+0.03% on SPX) is smaller than 3x ETF trading costs.
