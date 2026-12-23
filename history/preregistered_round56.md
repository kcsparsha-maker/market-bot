# Round 56 — the condor's edge without options: short-volatility ETF (SVXY) timed by the VIX curve (written 2026-12-13, before results)

Why: the midday condor earns because options are usually priced for more movement than happens (the volatility risk
premium). Selling options needs Level 3 and ~$2,500. SVXY (-0.5x short-term VIX futures; -1x before 2018-02-28)
collects the same premium, trades like a stock, works with $300. Its danger: volatility spikes (Feb 5, 2018: -90%).
The standard guard: hold it only when the VIX curve is in contango (Simon & Campasano 2014; Cooper 2013).

Data: yfinance real prices, SVXY 2011-10 .. 2026-12 (both product eras), ^VIX, ^VIX3M, S&P 500 for realized vol.
Signal at the close of day t, trade at the next open (no look-ahead). Cost 0.10% per side.
S1 (PRIMARY): hold SVXY while VIX < VIX3M.
S2: hold while VIX > 10-day realized S&P vol (variance premium positive). S3: S1 and S2. S0: always hold (reference).
PASS S1: mean return on held days > 0 with one-sided p < 0.05; CAGR > 0 in the -1x era (to 2018-02-27) AND the -0.5x
era (2018-02-28 on); worst drop better than -60%.
Combination (if S1 passes): the live 3x system (E4 + pre-holiday) holding SVXY whenever it is otherwise in cash and S1
was on at the previous close (one-day lag). Keep only if 2013-26 CAGR rises AND CAGR / worst drop rises.
1999-2012 cannot be checked (SVXY starts 2011). A keeper is a CANDIDATE in the paper account only.

## Results (2026-12-13)
S1 (VIX < VIX3M): in market 93%, held-day mean +0.142% p 0.0014; -1x era +52.5%/yr (worst -56%); -0.5x era +9.5%/yr
(worst -46%); 2011-26 $300 -> $9,887, +25.9%/yr, worst -56% -> PASS as written.
S2 +8.2%/yr worst -94%; S3 +21.3%/yr worst -50%; always hold +10.7%/yr worst -95%.
Combination with the live 3x system: $3,072, 18.2%/yr, worst -54% (vs $4,048, 20.5%, -34%) -> NOT added.
Takeaway: real premium, but today's product is roughly S&P-like with deeper drops; the 3x system is better.
