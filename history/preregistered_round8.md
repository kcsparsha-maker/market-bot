# Round 8, written down BEFORE testing (2026-12-12): the 9:30 open

Data: history/long/open_days.pkl (open_data.py): 5-minute SPX and NDX, Jan 2022 - Dec 2026, 1,264 days each.
Everything used as an input is known by 9:25 ET. Split: first 60% of dates = train, last 40% = test.
Pass = right direction and p < 0.05 on train AND test, for SPX and NDX pooled (and reported per index).

## R8-1 Gap fill (wick back to yesterday's close)
- Fill = price touches yesterday's 4:00 close within the first 30 / 60 minutes.
- Fair comparison (a random walk touches either side equally): "mirror" level = the open plus the same distance
  on the OTHER side. Edge exists only if the gap level is touched more often than the mirror level.
- Paired test over days with |gap| >= 0.05%. Also reported by gap size in ATR (descriptive table).

## R8-2 How big the first 30 minutes will be (wick size)
- Target: log of the 9:30-10:00 high-low range in ATR units.
- Linear regression on: |gap| in ATR, overnight range in ATR, prior day range in ATR, ATR %, overnight volume vs
  20-day average, Monday flag, |pre-market 8:30-9:25 move|. Fit on train only.
- Pass: test correlation between predicted and actual > 0.20 with p < 0.05, and lower error than the train average.

## R8-3 Which side first (fade the open's position), simple rules
Up-first = price hits open + 0.25 ATR before open - 0.25 ATR.
- R8-3a Gap up of 0.25+ ATR -> down first; gap down of 0.25+ ATR -> up first.
- R8-3b Open in the top 20% of the overnight range -> down first; bottom 20% -> up first.
- R8-3c Open above yesterday's high -> down first; below yesterday's low -> up first.
- Base = that period's own up-first rate (down calls use 1 - rate).

## R8-4 Walk-forward model for the open
- Same numpy gradient-boosted trees as round 6, settings fixed now: 150 trees, learning rate 0.05, depth 2,
  min 80 rows per leaf, L2 10. Inputs: every feature in open_days.pkl + index flag.
- Targets: 9:30->10:00 up?  9:30->10:30 up?  up-first?
- Retrained every 6 months on all earlier data; first predictions from July 2023.
- Pass: on days where the model is at least 58% sure (either side), % right beats the best naive guess with
  p < 0.05, separately for Jul 2023 - Dec 2024 and Jan 2025 - Dec 2026.
