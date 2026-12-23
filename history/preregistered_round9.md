# Round 9, written down BEFORE testing (2026-12-12): round 8 on never-seen years (2015-2021)

The 5-minute data for 2015-2021 (fetch_history_old.py) has never been used for any test. Round 8's rules and
settings are applied UNCHANGED (no refitting except where round 8's own protocol refits).

- R9-1 Gap fill vs mirror (R8-1) on 2015-2021: pass if the gap level is touched more often than the mirror
  level within 60 minutes, p < 0.05.
- R9-2 First-30 range forecast (R8-2) with the weights frozen from round 8 (fit on 2022-2024 only), scored on
  2015-2021: pass if correlation > 0.20, p < 0.05.
- R9-3 Which-side-first fade rules R8-3a/b/c on 2015-2021: pass if % right beats the period's base, p < 0.05.
  (R8-3c passed 2025-2026 but failed 2022-2024; this decides it.)
- R9-4 Walk-forward open model (R8-4 settings, 150 trees / depth 2 / min leaf 80), trained from 2015 and
  retrained every 6 months, first predictions January 2018:
  pass if confident calls (58%+) beat the best naive guess with p < 0.05 in BOTH 2018-2021 (never seen) and
  2025-2026; targets 9:30->10:00, 9:30->10:30, up-first.
Anything passing goes to the live gate as a candidate, never straight to "confident".
