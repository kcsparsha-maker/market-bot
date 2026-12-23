# Round 40, written down BEFORE running (2026-12-12): learn from ALL years, prove on the other fund

User asked to also learn from 2023-26. Using every SPY year for learning leaves no SPY holdout, so the holdout becomes
the other fund: learn on SPY 2020-2026 -> score once on QQQ 2020-2026 (QQQ rule search never run), and the reverse
(learn QQQ -> score SPY) as a second, independent check. Features are scale-free (ATR units), so rules transfer.
Same machinery as round 37: 1-2 condition rules on the 19 entry features (cuts = learn-set fifths), min 150 learn
trades, ranked by lower 90% bound, 10 non-duplicate picks + GBM top 10%, for each exit X1 (-20% stop, hold),
X2 (-20% stop, +100% target), X4 (-20% stop, +50% target, 2 hours). = 33 tests per direction.
Pass: on the OTHER fund average > +5%/trade, day-clustered one-sided p < 0.01 after BH 10% over all 66 tests, profit
factor > 1.3, AND the same rule also positive (avg > 0) when the direction is reversed (learned on the other fund,
if picked) or at least positive on both funds. Anything passing -> live CANDIDATE only.

## R40-check (added after seeing R40; can only REMOVE a pass): same-date leakage
SPY and QQQ share dates, and day-level features (VIX, ATR%) can let a model memorize dates. A GBM pass counts only if a
GBM with the same settings trained on fund A 2020-01..2023-06 also earns > 0 with p < 0.05 on fund B 2023-07..2026-12
(new dates AND new fund), for the same exit.
