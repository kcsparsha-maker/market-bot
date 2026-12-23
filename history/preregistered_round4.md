# Round 4 ideas, written down BEFORE testing (2026-12-12)

Data: SPY, ^VIX, ^VIX3M (2007+), ^VIX9D (2011+), HYG (2007+), TLT daily. Signals at today's close.
Outcomes: next overnight (close->open), next 9:30->16:00, next close->close.
Split: first 60% of each signal's available days = train, last 40% = test.
Pass: same direction, p < 0.05 on train AND test, and survives Benjamini-Hochberg (10%) across all
round-4 tests. Note for honesty: rounds 1-4 together are now well over 200 tests, so any single pass
here is still only a CANDIDATE for the live gate, never "confident" by itself.

| id | idea | expected next day |
|---|---|---|
| R4-1 | VIX curve inverted: VIX closes above VIX3M (panic) | up |
| R4-2 | Short-term fear spike: VIX9D / VIX above 1.10 | up |
| R4-3 | Credit stress: HYG down 1%+ while SPY down less than 1% | down |
| R4-4 | Flight to safety: TLT up 1.5%+ and SPY down 1%+ | up |
| R4-5 | Calm curve: VIX/VIX3M below 0.80 (complacent) | down |
