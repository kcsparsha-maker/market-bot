# Round 10, written down BEFORE searching (2026-12-12): open-session pattern search with a sealed holdout

The user asked for an all-out search. To keep it honest, the search is free but sealed:
- SEARCH data: SPX 5-minute days 2015-01 to 2020-12 only (history/long/open_days10.pkl).
- SEALED data: SPX 2021-01 to 2026-12 (and NDX 2021-2026 as a second check). Scored once, at the end.

Decision times and targets
- 9:30 decision (inputs known by 9:25): 9:30->10:00, 9:30->10:30, 9:30->4:00.
- 10:00 decision (adds what the first 30 minutes did): 10:00->10:30, 10:00->11:00, 10:00->4:00.
- 2:00 pm decision (adds the day so far): 2:00->4:00.

Rules: "always" or 1-2 threshold conditions on the inputs (cut points = search-period quantiles 10/20/30/70/80/90%,
yes/no flags, weekday), calling UP or DOWN. A rule must fire 100+ times in the search years (about 1 in 3 weeks).
Ranking: lower 90% confidence bound of the hit rate minus that side's normal rate, in the search years.
Top 25 rules per target go to the sealed years.

Pass (all required):
- SPX 2021-2026 hit rate above that period's normal rate, Benjamini-Hochberg significant at 10% across ALL
  sealed tests in this round (7 targets x 25 rules = 175 tests);
- NDX 2021-2026 hit rate also above its normal rate;
- average move per call in the called direction > 0.01% (about one cost).
Survivors go to the live gate as candidates.
