# Round 31, written down BEFORE testing (2026-12-12): +80% / +100% profit targets on dip-buy options

User wants 80-100% gains per option. Same signals/pricing/costs/halves as round 29 (SPY+QQQ dip-buy RSI-2 < 5).
Structures: D (buy ATM call, sell +3%, 30 days), D5 (buy ATM, sell +5%, 30 days), A (ATM call, 30 days).
Exits (checked at each daily close):
- BASE  normal dip-buy exit (first close above 5-day average, max 10 days)
- T80   sell at the first close worth >= +80%; otherwise the normal exit
- T100  same with +100%
- H100  ignore the normal exit: sell at the first close worth >= +100%, else at day 20
Score: win rate, share of trades that hit the target, avg % per trade, profit factor, both halves; account at 5% per
trade (portfolio_sim.yearly). "Better" = avg % per trade AND account return above BASE in both halves.
