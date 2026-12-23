# Round 62 — Treasury auction cycle: long bonds dip into auctions and recover after (written 2026-12-13, before results)

Lou, Yan & Zhang (RFS 2013, "Anticipated and Repeated Shocks in Liquid Markets"): Treasury prices fall in the days
before scheduled auctions (dealers must absorb new supply) and recover shortly after. Like the month-end bond flow
(round 61, kept), this is a forced, calendar-known flow, tradable with TLT/TMF (no options).

Auctions: Treasury Fiscal Data API (public), 10-year notes (incl. reopenings) and 20/30-year bonds, 2002-08 .. 2026.
Auctions within 3 sessions of each other are one event, dated at the last auction of the group (results ~1 pm, so the
day's close is after the result).
A1 (PRIMARY, post-auction recovery): TLT (real, adjusted) from the close of the event day to the close 3 sessions later.
PASS A1: mean minus the average of all 3-session TLT windows > 0 with one-sided p < 0.05, and that excess > 0 in
2002-2013 and 2014-2026.
A2 (information): pre-auction dip, close 5 sessions before -> close the day before the event.
Account (if A1 passes): add TMF on A1 windows to the live 3x system (E4 + pre-holiday + bond month-end). Keep only if
2013-26 CAGR rises and the worst drop is not more than 3 points worse.

## Results (2026-12-13)
A1 post-auction: 2002-26 excess +0.029% p 0.36 (2002-13 +0.323% p 0.008; 2014-26 -0.107%) -> FAILED (gone since 2014).
A2 pre-auction (information): TLT -0.212% vs +0.084% any 5 sessions (excess -0.297%), 2002-13 -0.342%, 2014-26 -0.254%
-> the dip into auctions is consistent in both halves, including after the paper.

## Addendum R62-B (written after seeing A2 above; before any of the checks below)
Trade: buy TMV (3x inverse 20+yr Treasuries) at the close 6 sessions before an auction event, sell at the close the day
before (5 sessions). Same events as above.
Fresh validation (data not yet looked at): 1986-2001, Vanguard Long-Term Treasury fund (VUSTX) daily prices with the
Fiscal Data auction dates (10/30-year nominal). PASS-1: pre-auction excess < 0 with one-sided p < 0.05.
Account (2013-26 real TMV): add these windows to the live system; keep only if CAGR rises and the worst drop is not
more than 3 points worse. Both must hold to wire it.

## R62-B results (2026-12-13)
Fresh 1986-2001 VUSTX: pre-auction excess -0.153% (n66, p 0.20) -> PASS-1 no.
TMV per window 2013-26: n228, up 56%, +0.86%, worst -15.5%. Account: $31,848 39.8%/yr but worst -51% (vs $7,308, -29%)
-> rule not met (gain mostly the 2013-26 rate rise). NOT added.
