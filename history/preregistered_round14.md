# Round 14, written down BEFORE testing (2026-12-12): at 10:00, how far does the rest of the day reach?

Data: SPX / NDX 5-minute 2015-2026 (open_days_full.pkl + the 5m files). Fit 2015-2020, test 2021-2026 untouched.
Target: log(rest-of-day range in ATR), rest = 10:00-16:00 high minus low.
Model: linear regression on log first-30 range, log yesterday's range, log overnight range, |9:30->10:00 move|/ATR,
Fed-day flag, Monday flag (all in ATR units, known at 10:00).

Pass (R14-1): on 2021-2026, mean squared log error at least 15% below the ATR-only guess (constant x ATR, fit 2015-20)
AND correlation >= 0.40.
R14-2 tag odds: chance the rest of the day reaches X above / below the 10:00 price, by X / forecast. Pass if the
2015-2020 table matches 2021-2026 within 2 points on average.
If both pass, the 10:00 plan shows "rest of the day likely reaches about $A up / $B down" plus odds per level.
