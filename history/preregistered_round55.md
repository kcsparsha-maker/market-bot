# Round 55 — midday condor realism: Robinhood closes expiring positions from 3:30 PM (written 2026-12-13, before results)

Robinhood stops opening same-day options at 3:30 PM ET and begins closing expiring positions then (its help pages).
Round 41's midday condor (12:00 entry, short strikes at the money +/- the straddle price, $5 or $2 wings) was scored
held to the 4:00 settlement. Re-score the same trades, SPY and QQQ, 2020-2026, real quotes:
X1 (realistic): if at 15:25 spot is within $1 of a short strike or past it, buy the condor back at the 15:25 quotes
(short legs at the ask, long legs at the bid); otherwise it expires as before.
X2 (worst case): always buy it back at 15:25.
PASS (the bot keeps calling it a candidate): X1 mean > 0 with p < 0.05 (per day) on 2023-07..2026-12 for SPY $5 wide,
the version the paper account uses when affordable. Otherwise the bot's condor text gets a warning.

## Results (2026-12-13)
SPY $5-wide 2023-07..2026: hold to settlement +2.0%/trade (p 0.011); X1 (3:25 buy-back when within $1, 60% of days)
-0.4% (p 0.71); X2 (always 3:25) -1.4%. 2020-23/6: hold +1.8%, X1 +0.7%, X2 +0.3%.
SPY $2-wide 2023-07+: hold +3.0%, X1 -1.3%, X2 -3.4%. QQQ $5: hold +2.2%, X1 -1.3%; QQQ $2: hold +3.3%, X1 -1.3%.
FAILED: the condor's edge needs the last 35 minutes held to settlement, which Robinhood's closeout may not allow.

Correction (before the live version was scored): the bot's condor uses short strikes at +/-0.5x the straddle price
(odte.condor_setup default and the scorecard), not 1.0x as written above. The PASS decision is re-scored on 0.5x;
the 1.0x numbers above stay as information. Also added (information): X1b = buy back only if a short strike is crossed.

## Live version (0.5x) results
SPY 0.5x $5-wide 2023-07..2026: hold +3.5% (p 0.003) -> X1 -1.0% (p 0.86; near a short strike at 3:25 on 90% of days),
X2 -1.7%, X1b (only if crossed, 53% of days) +0.1% (p 0.46). 2020-23/6: hold +3.0%, X1 +0.1%.
SPY 0.5x $2: hold +4.2% -> X1 -3.2%. QQQ 0.5x $5: hold +2.0% -> X1 -2.6%; QQQ 0.5x $2: hold +4.6% -> X1 -2.1%.
FAILED (live version). Bot: condor alert stopped (still logged), scorecard state RETIRED (fails at Robinhood).
