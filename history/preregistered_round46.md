# Round 46 — evolve the 3x-ETF timing account (written 2026-12-12, before running)

Round 45 passed: E1 overnight bounce (UPRO/TQQQ) +0.25%/night p 0.022; E2 dip-buy 3x +1.52%/trade p<0.0001;
E3 month-end UPRO +2.24% p 0.006. $300 account 2013-2026: $3,402, 19.0%/yr, worst drawdown -33%, in the market ~20%
of half-sessions. Buy & hold: SPY 13.8%/yr (-34%), UPRO 26.9%/yr (-77%), TQQQ 36.4%/yr (-82%).

Same data, costs and window as Round 45 (2013-01-01 .. 2026-12-10, slippage 0.05%/side). Variants, all reported:

V1 more nights: add IWM->TNA and DIA->UDOW overnight STRONG+GOOD nights (each fund's own signal) to the E4 account.
V2 core + boost: when no signal is open, hold 1x SPY instead of cash; on signals switch to the 3x positions.
V3 published trend rule (Gayed & Bilello 2016, "Leverage for the Long Run"; data to 2015, so 2016-2026 is after
   publication): hold UPRO when SPY closed above its 200-day average, else cash. Also TQQQ/QQQ. Benchmark only.
V4 V2 + V3: when no signal is open, hold SPY only while SPY is above its 200-day average, else cash.

Judging (fixed now): a variant replaces E4 as the system to track only if it beats E4's CAGR in BOTH 2013-2019 and
2020-2026 AND its worst drawdown is no worse than -40%. Picking among 4 variants on the same years is a mild
look-ahead, so a winner is tracked live as a CANDIDATE and its live record decides.

## Addendum R46-B (written before running): crash-years risk check, informative only
The same E4 and V4 systems on 1999-2012 with SIMULATED 3x funds (3x each half-session's 1x return, minus 4%/yr
financing+fees charged nightly), because UPRO/TQQQ did not exist then. Not a test (the overnight tiers were searched
on 1994-2013): it only shows how the system behaves in the 2000-02 and 2008 bear markets.
