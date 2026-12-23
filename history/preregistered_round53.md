# Round 53 — calendar timing with 3x ETFs: pre-holiday, turn-of-month, FOMC eve (written 2026-12-13, before results)

Why: the 3x timing account (E4) is the only thing that has passed for a $300, Level-2 account. These three calendar
effects are old, published, and need no options. Question: are they still real, and do they improve E4?

H1 pre-holiday: scheduled NYSE holidays (New Year, MLK from 1998, Presidents, Good Friday, Memorial, Juneteenth from
2022, July 4, Labor, Thanksgiving, Christmas; observed-date rules). L = last trading day before the holiday.
Hold from the close of the day before L to the close of L (Ariel 1990; Kim & Park 1994).
H2 turn-of-month: hold from the close of the second-to-last trading day of the month to the close of the third trading
day of the new month, i.e. the last trading day plus the first three (Lakonishok & Smidt 1988; McConnell & Xu 2008).
(Wording clarified before any result was computed.)
H3 FOMC eve: hold the night before a scheduled FOMC announcement day, close -> open (Lucca & Moench 2015; the in-day
part already failed as test F).

Per-trade test (1x SPY, real adjusted prices, 2000-2026): PASS H = mean > 0, one-sided p < 0.05, Benjamini-Hochberg
across H1-H3 at 0.05, and mean > 0 in both 2000-2012 and 2013-2026. Informative only: S&P 500 index 1950-1999
close-to-close (H1, H2).
Account test for any per-trade passer: add it to E4 (same engine as round 46). Keep it only if 2013-26 real 3x CAGR rises
and worst drop is not more than 3 points worse, AND 1999-2012 simulated 3x CAGR does not fall.
A keeper becomes a live CANDIDATE in the paper account, never "confident".

## Results (2026-12-13)
Per trade, 1x SPY 2000-2026 (all three pass BH and both halves):
H1 pre-holiday n243, 58% up, +0.108% (2000-12 +0.069%, 2013-26 +0.144%), p 0.035; a normal day +0.037%. 1950-99: 69%, +0.276%.
H2 turn-of-month n323, 58% up, +0.280% per 4-day window (+0.342% / +0.222%), p 0.008; a random 4 days +0.150%.
H3 FOMC-eve night n216, 66% up, +0.128% (+0.181% / +0.079%), p 0.008; a random night +0.030%.
Account (E4 = $3,389, 19.0%/yr, -33%; 1999-2012 sim 8.6%/yr, -48%):
E4+H1 $4,048 20.5% -34% | sim 9.1% -58%  -> KEEP (rule met; note the deeper simulated 2000-02 drop)
E4+H2 $5,003 22.4% -39% | sim 13.9% -53% -> not added (worst drop 6 points worse)
E4+H3 $3,502 19.3% -44% | sim 10.4% -44% -> not added (worst drop 11 points worse)
E4+all $5,542 23.3% -50% | sim 17.0% -60%
H1 wired into lever3x (paper account + 3:50 / 12:50 heads-ups) before the paper account's first day (12/14).
