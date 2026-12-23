# Round 49 — the STRONG level break traded with 3x ETFs instead of options (written 2026-12-12, before running)

Round 44-A: STRONG breaks pushed to the target 60% of the time on sealed 2022-26, but 0DTE options lost -1.7%/trade
because the premium ate it. 3x ETFs have no premium: up breaks -> UPRO (S&P) / TQQQ (Nasdaq) / UDOW (Dow) / TNA
(Russell); down breaks -> the inverse 3x funds (SPXU / SQQQ / SDOW / TZA), bought like any share (no options level).

Events: exactly Round 44-A (Round 42 break rules, frozen breakscore GBM trained < 2022, STRONG = p >= 0.4695),
sealed 2022-01-01 .. 2026-12-11, SPX and NDX (primary), DOW and RUT (secondary).
Return (index path, 5-min bars): entry = close of the confirming bar; exit = close of the first later bar that touches the
target (level +/- 0.5 ATR) or closes back through the level; else the 15:55 price. 3x return = 3 x the index move in
the trade's direction - 0.10% (0.05% slippage per side).
PASS: SPX+NDX STRONG trades pooled: mean 3x return > 0 with one-sided p < 0.05 (per day), > 0 in 2022-23 and in
2024-26, > 0 for SPX and for NDX separately.
Secondary (informative): DOW/RUT; exit at the exact target price on a touch (resting limit order); invalidation-only
exit; other (not STRONG) breaks; STRONG minus other.
