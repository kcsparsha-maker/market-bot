# Round 64 — volatility-scaled sizing for the live 3x system (written 2026-12-13, before results)

Idea (Moreira & Muir 2017, "Volatility-Managed Portfolios"; Barroso & Santa-Clara 2015): risk comes in clusters, so
holding less when recent volatility is high cuts drawdowns more than returns. 3x funds also suffer most from volatility.
Rule: every position of the live system (E4 + pre-holiday + TMF month-end) is sized at m x its normal weight,
m = min(1, TARGET / sigma20), sigma20 = annualized st. dev. of SPY daily close-to-close returns over the 20 sessions up to
the decision close. Unused money sits in cash (no interest assumed). No scaling above 1 (cash account, no margin).
PRIMARY TARGET = 15%/yr. Secondary (information): 20% and 10%.
Periods: 2013-26 real 3x prices; 2002-12 simulated 3x (round 46-B method, bond drag 1%/yr).
PASS (both periods): MAR = CAGR / |worst drop| higher than the live system, AND CAGR not more than 3 points lower.
If it passes: the bot would show a "size" line with each 3x alert (e.g., "use 60% of the account tonight").

## Results (2026-12-13)
2013-26: live 25.7%/yr -29% MAR 0.89 | target 15% 22.5% -28% MAR 0.81 | 20% 24.2% -29% 0.85 | 10% 17.9% -25% 0.71.
2002-12 sim: live 26.8% -41% MAR 0.65 | 15% 23.5% -33% 0.72 | 20% 25.5% -38% 0.68 | 10% 19.1% -23% 0.83.
FAILED (2013-26 MAR lower). Reason: the dip-buy and bounce signals fire in high-volatility weeks, so scaling down
cuts the best trades. Live system unchanged.
