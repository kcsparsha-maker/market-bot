# Round 11, written down BEFORE downloading the data (2026-12-12): replicate round 10's best families

Round 10 had no strict pass, but one family showed up on both sides, both indices and both periods:
"a strong first 30 minutes keeps going". The rules below are FROZEN exactly as found in round 10 and tested on
6 markets never used in any test: Dow (USA30), Russell 2000 (USSC2000), DAX (DEU), FTSE (GBR), CAC (FRA),
Nikkei (JPN). Dukascopy 5-minute bars, 2015-2026, each market on its own cash-session clock
(US 9:30-16:00 New York; DAX/CAC 9:00-17:30 Berlin/Paris; FTSE 8:00-16:30 London; Nikkei 9:00-15:00 Tokyo).

Definitions: T30 = 30 minutes after the cash open. z = (price at T30 - yesterday's cash close) / ATR(14 days).
- R11-A  z <= -0.58                                   -> DOWN from T30 to T30+60 min
- R11-B  z > +0.67 and first 30 min broke yesterday's high -> UP from T30 to T30+30 min
- R11-C  |z| >= 0.60 (one simple symmetric rule)      -> same direction as z, T30 to T30+60 min
- R11-D  (US markets only) overnight range <= 0.41 ATR and overnight volume <= 0.57 x 20-day avg
         -> UP from 2:00 pm to 4:00 pm
Base = that market's own rate for the called side over the same horizon, all days.

Pass per rule: right direction in at least 4 of the 6 markets (2 of 2 for R11-D) AND pooled over all markets
one-sided p < 0.01. A passing rule becomes a live candidate for SPY/QQQ alerts.
