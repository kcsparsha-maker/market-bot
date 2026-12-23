# Round 12, written down BEFORE testing (2026-12-12): news, Fed days, OPEX and Bitcoin vs the open

Residual = log(actual 9:30-10:00 range) - log(round 8 forecast, frozen). Positive = bigger than forecast.
Data: history/long/open_days_full.pkl (SPX and NDX, 2015-2026).

- R12-1 Big 8:30 news days (CPI, PPI, Non-Farm Payrolls, Retail Sales, GDP, PCE; from econ_calendar.json,
  Nov 2022 - Dec 2026): residual > 0? Pass: one-sided p < 0.05 on the first 60% AND the last 40% of those dates.
- R12-2 FOMC announcement days (fomc_dates.json): residual < 0 (quiet morning before 2 pm)?
  Pass: p < 0.05 on 2015-2020 AND 2021-2026.
- R12-3 Monthly options expiration (3rd Friday): residual different from 0 (two-sided)?
  Pass: p < 0.05 on 2015-2020 AND 2021-2026, same sign.
- R12-4 Bitcoin overnight move (4:00 pm -> 9:25 am, BTC/USD 5-minute, Dukascopy). Top 20% -> first 30 min UP,
  bottom 20% -> DOWN (cut points from 2018-2021). Pass: SPX and NDX hit rate above base on 2022-2026, pooled p < 0.05,
  AND the same on 2018-2021.
Clarified before running: "residual > 0" means bigger than the residual of the OTHER days in the same window
(Welch test, normal approximation, SPX and NDX averaged per day so a day counts once).
Passing size effects get added to the open-size forecast as a multiplier; a passing direction effect goes on live
probation like the open model.
