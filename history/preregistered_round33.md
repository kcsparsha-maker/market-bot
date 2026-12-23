# Round 33, written down BEFORE testing (2026-12-12 15:05 ET): dip-buy option plans with CALIBRATED prices

Calibration (Friday 2026-12-11 real SPY/QQQ chains, 28 days): at-the-money IV = 0.92-0.94 x VIX/VXN; a call 3% above
is ~2.5-3.2 vol points lower. Flat VIX pricing made the ATM/+3% call spread 16% too cheap; the skew model was within 1-4%.
Pricing used here: ATM IV = 0.92 x vol index; IV(K) = ATM - 1.07 points per 1% above the price; spread entry price
+4% extra (residual underpricing) and 1.5% cost per side. Vol index: SPY ^VIX, QQQ ^VXN, AAPL ^VXAPL, GOOGL ^VXGOG,
AMZN ^VXAZN, GS ^VXGS (stocks from 2011).
Signals: dip-buy normal (above 200d, RSI-2 < 5). Structures (buy ATM call, sell +3%, 30 days):
- BASE  normal dip-buy exit (first close above 5-day average, max 10 days)
- H100  sell at the first close worth >= +100%, else at day 20
- H50   sell at the first close worth >= +50%, else at day 20
- H20   simply hold 20 days
Random baseline: same structure/exit started on random days above the 200-day average (200 per trade).
Halves 2009(2011)-2017 / 2018-2026. Pass per plan (pooled over the 6 tickers): average % per trade > 0, profit factor
> 1.3, AND average beats the random baseline by >= 5 points, in BOTH halves; plus above random on >= 4 of 6 tickers.
