# Round 42, written down BEFORE building the events (2026-12-12): "if it breaks this level, it pushes to that level"

User wants the bot to say, on SOME days, confidently: "if SPY breaks X it pushes to Y and stays" (both directions).
Events (5-minute index bars, S&P 500 / Nasdaq 100 / Dow / Russell 2000, 2015-2026, 10:00-15:00):
  a break = the bot's rule: 2 consecutive 5-minute closes beyond the level by > 0.03 ATR. First break per level per day.
  Levels: previous day's high (up) / low (down); 9:30-10:00 opening range high (up) / low (down).
Outcome "PUSH" = price reaches the level + 0.5 ATR (in the break direction) before any 5-minute close back on the
  wrong side of the level, by 15:55. Also reported: closes the day beyond the level ("STAYS").
Entry features (known at the break): direction-signed gap, signed move from the open, signed z vs yesterday's close,
  time of day, level type, range so far / ATR, signed last-30-minute move, signed yesterday's move, yesterday's range,
  ATR %, VIX open, signed trend (close vs 20-day average, yesterday), above/below 200-day average (signed), break
  through BOTH levels already (signed), distance of level from the open / ATR.
LEARN: 2015-01..2021-12 (all 4 indices). SEALED: 2022-01..2026-12-11, scored once.
Selection on learn only: 1-2 condition rules (cuts = learn fifths), min 200 learn events, ranked by lower 90% bound
  of PUSH rate; 10 non-duplicate picks + GBM top 10%.
Pass ("confident" level call): sealed PUSH rate >= 65% AND >= 12 points above the sealed base rate for the same
  level type, p < 0.01 (BH 10% over 11), on S&P AND Nasdaq separately >= 60%, and at least 0.5 events per week on
  S&P+Nasdaq. A pass goes into the bot's if-then text as a CANDIDATE "confident break" note with its tested rate.
