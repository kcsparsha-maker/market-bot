# Round 20, written down BEFORE testing (2026-12-12): opening-range breaks, "if it breaks X, does it hold?"

Opening range (OR) = high/low of 9:30-10:00. After 10:00, the FIRST side broken (bar high > OR high, or bar low < OR low).
Held = the 4:00 close is beyond the broken level (above OR high for an up-break, below OR low for a down-break).
Chance level: a random walk that starts at the level ends above/below it ~50% of the time.
Data: SPX, NDX (2015-2026), DOW (2015-2026), RUT (2018-2026), 5-minute.

Pass (R20-1): pooled hold rate (both directions) above 50% with one-sided p < 0.05 in 2015-2020 AND 2021-2026 on SPX
AND NDX, and above 50% on DOW and RUT in 2021-2026.
R20-2 (descriptive): hold rate after a break on days the 8am forecast said "quiet" vs "wild" (round-8 forecast,
quiet < 0.85x typical, wild > 1.2x).
