# Round 38, written down BEFORE downloading QQQ 0DTE quotes (2026-12-12)

Round 37 lesson: rules learned on SPY 2020-23 all failed on sealed 2023-26 (learn +10..+44%/trade -> sealed -17..+4%).
The SPY sealed years are now used up, so new tests need NEW data: QQQ 0DTE 5-minute quotes 2020-2026 (never looked at).
Features for QQQ come from NDX 5-minute bars (same definitions as round 37). Fills: ask in, bid out.

Pre-set hypotheses (the only ones scored on QQQ):
- H1 trend-aligned buy (round 37's two strongest learned features): f_z >= 0.45 AND f_pos >= 0.84, exit X1 (-20% stop,
     else 15:55)
- H2 same entries, exit X2 (-20% stop, +100% target)
- H3 same entries, exit X4 = -20% stop, +50% target, else sell 2 hours after entry (avoid afternoon decay)
- H4 any entry, exit X4 (does the quick-exit rule alone make money?)
- H5 Fed days: buy the at-the-money straddle at 13:55 (just before the 14:00 statement), sell at 14:30 bid.
     Scored on SPY + QQQ together (Fed days 2020-2026; SPY Fed days were never tested in this window before).
Pass: average > +5% per trade, day-clustered one-sided p < 0.01 (BH 10% over 5 tests), profit factor > 1.3, and above the
QQQ unfiltered same-side-same-time average. H5 pass: average > 0 with p < 0.05 (small n), reported with its n.
A pass goes to the bot as a live CANDIDATE only.
