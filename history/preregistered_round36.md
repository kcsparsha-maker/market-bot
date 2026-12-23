# Round 36, written down BEFORE testing (2026-12-12): buying 0DTE calls/puts with a stop-loss and letting winners ride

User (Robinhood Level 2: can only BUY options) wants 0DTE plans that may be ~50/50 but cut losers with a stop and let
winners run. Data: SPY 0DTE 5-minute real quotes 2020-2026 (round 35 download). Buy at the ASK, sell at the BID of the
5-minute snapshot where the exit triggers (stops fill at that bar's bid, so gaps are included). At-the-money strike at
entry. Last possible exit 15:55 (bid). Halves H1 = 2020-01..2023-06, H2 = 2023-07..2026-12.

Entry/direction (frozen):
- D1 strong morning: |z(10:00)| >= 0.6 ATR (round 11) -> 10:00 buy call (z>0) / put (z<0)
- D2 opening-range break: first 5-minute bar after 10:00 whose SPX close is above the 9:30-10:00 high (call) or below
     the low (put); buy at that bar's ask; before 14:00 only
- D3 always buy a call at 10:00 (market drifts up)
- D4 coin flip at 10:00 (random side, seed fixed) = the control for "does the exit rule itself make money?"
Exits (frozen):
- E1 stop -30%, else hold to 15:55
- E2 stop -50%, else hold to 15:55
- E3 stop -30%; once up +50%, trail: exit if the bid falls 30% below its highest bid since entry; else 15:55
- E4 no stop, hold to 15:55
Score: win rate, average % per trade, profit factor, share of trades >= +100%, both halves.
Pass: average > 0 AND profit factor > 1.2 in BOTH halves AND average above D4 (coin flip) with the same exit.

## R36-B (added before testing, user's rule): stop at -20%
Same entries D1-D4, same fills. Exits: F1 stop -20%, else hold to 15:55; F2 stop -20%, once +50% trail 30% off the peak
bid; F3 stop -20%, take profit at +100%, else 15:55. Same pass rule (both halves avg > 0, pf > 1.2, above coin flip).
Also report: average loss on stopped trades (gaps make it worse than -20%) and expectancy per $100 risked.
