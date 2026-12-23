# Round 29, written down BEFORE testing (2026-12-12): dip-buy signals traded with swing OPTIONS (SPY, QQQ)

Signals (frozen, round 18/27): above 200-day average AND RSI(2) < 5 (normal) or < 2 (STRONG) -> enter at the close; exit at
the first close above the 5-day average (max 10 days). SPY and QQQ, yfinance daily 2009-2026, halves 2009-17 / 2018-26.
No historical option prices are free, so options are PRICED with Black-Scholes: implied vol = VIX (SPY) / VXN (QQQ) close
on that day (entry AND exit, so the post-dip vol drop is included), rate 3%, no dividends. Costs: 1.5% of option price
per side (spread + fees).

Structures (bought at entry close, sold at exit close):
- A  at-the-money call, 30 days to expiry
- B  in-the-money call (strike 5% below price), 30 days
- C  at-the-money call, 7 days (weekly)
- D  call spread: buy at-the-money, sell 3% above, 30 days
- E  sell a put 5% below price, 30 days, buy back at exit (return = P&L / strike, i.e. on cash secured)
- S  the shares themselves (baseline)
Random baseline: the same structure opened on random days that were above the 200-day average, same holding days
(200 draws per trade).

Pass per structure: average return per trade > 0 AND profit factor > 1.3 in BOTH halves, AND average return above its
own random baseline in both halves. Report win rate, average % (of premium paid; E: of cash secured), profit factor,
worst trade, and "per $1,000 risked" average.
Caveat written now: Black-Scholes with VIX ignores real skew and spreads in fast markets; treat as an estimate.
