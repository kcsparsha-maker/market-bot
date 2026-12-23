# Round 13, written down BEFORE testing (2026-12-12): calendar tailwinds for more lean-up days

Both effects were published in the late 1980s (Ariel 1987; Lakonishok & Smidt 1988), so 2000-2026 is out of sample.
Data: yfinance daily SPY, QQQ, IWM, DIA (auto_adjust), 2000-01-01 to 2026-12-11. Holidays from monthend.nyse_holidays.
Score: close-to-close up (next close > this close, for the day itself). Base = up rate of ALL days in the same window.
Test: one-sided binomial (normal approx) hit vs base.

- R13-1 Turn of month: the last trading day of a month and the first 3 trading days of the next.
- R13-2 Pre-holiday: the trading day right before an NYSE full-day holiday.
- R13-3 Combined: R13-1 OR R13-2 OR month-end flow BUY window (monthend.py) -> how many days a week, what up rate.

Pass (R13-1, R13-2): up rate above base in BOTH 2000-2012 and 2013-2026 with p < 0.05 in each, on SPY;
and right on at least 3 of 4 funds in 2013-2026.
R13-3 is descriptive only (it reuses passed parts); it gets reported, not "passed".
