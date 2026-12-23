# Round 3 ideas, written down BEFORE testing (2026-12-12)

Goal set by the user: confident calls on about 2 of 5 days that make money.

## R3-A  Combined model, 40% coverage (the user's 2-in-5 target)
- Data: SPY daily 1994-2026 + ^VIX. Train = first 60% of days, test = last 40%.
- Model: logistic regression, fixed features (no tuning on test):
  yesterday's return, 3-day return, 5-day return, RSI(2), down-streak length, VIX level,
  VIX 1-day change, distance from 20-day avg (in ATR), distance from 200-day avg (in %),
  turn-of-month flag, pre-holiday flag, day of week (one-hot), prior day range / ATR.
- Each day the model gives P(up). "Confident" days = the 40% of days with the largest |P - train base rate|,
  using a threshold fixed on the TRAIN set. Direction = sign(P - base).
- Targets, each scored separately: (1) overnight close->open, (2) 9:30->16:00, (3) close->close.
- Pass: test hit-rate on confident days > the test-period rate of "always guess the more common side",
  one-sided p < 0.05; AND average gain per confident day > 1 basis point (cost) on test.

## R3-B  Selloff bounce replication on other markets (independent confirmation)
- Same rule as signals.py (3+ down closes | RSI(2)<10 | down 2%+ | VIX +20%), overnight close->open.
- QQQ (1999+), IWM (2000+), DIA (1998+). Pass: up-rate above that market's normal overnight up-rate,
  one-sided p < 0.05, in each market's test period (last 40%).

## R3-C  Economic surprises (backtest_econ.py, already written): report as is.

Anything that passes goes to the live gate (signals.py), never straight to "confident".
