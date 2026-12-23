# Round 60 — "gaps fill": fade big opening gaps with 3x ETFs, open -> close (written 2026-12-13, before results)

Common trader belief: big opening gaps tend to fill during the day. Test on SPY and QQQ (real daily open/close,
1999/2000-2026), traded with the 3x funds (UPRO/TQQQ after gap downs, SPXU/SQQQ after gap ups). 3x fund move from the
open to the close computed exactly from the index path (daily reset); 0.05% per side. Day trades (open -> close).
G1 (PRIMARY): gap down of 1% or more (open vs prior close) -> buy the 3x bull fund at the open, sell at the close.
G2: gap up of 1% or more -> buy the 3x bear fund at the open, sell at the close.
PASS: mean > 0 after costs with one-sided p < 0.05 (SPY and QQQ days pooled by date), and > 0 in 2000-2012 and
2013-2026. Information: 0.5% and 2% thresholds; per fund.

## Results (2026-12-13)
G1 gap down 1%+ -> 3x bull: 593 days, 49% wins, +0.139%/day (2000-12 +0.144%, 2013-26 +0.132%), p 0.32 -> FAILED.
0.5%: -0.095%; 2%: +0.622% p 0.24 (142 days). G2 gap up -> 3x bear: -0.13% (1%), -0.07% (0.5%), -0.93% (2%).
