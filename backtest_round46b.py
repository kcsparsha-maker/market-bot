"""Round 46-B: E4/V4 on 1999-2012 with simulated 3x funds (informative crash-years check)."""
import numpy as np
import pandas as pd
import yfinance as yf

import backtest_round46 as R
from fetch_overnight import nights, rsi2

W0, W1 = "1999-06-01", "2012-12-31"
DRAG = 0.04 / 252


def px(sym, adj):
    for _ in range(3):
        d = yf.Ticker(sym).history(start="1997-01-01", end="2013-02-01", auto_adjust=adj)
        if len(d):
            d.index = pd.to_datetime(d.index.date)
            return d
    raise RuntimeError(sym)


def main():
    one = ["SPY", "QQQ", "IWM", "DIA"]
    Praw = {s: px(s, False) for s in one}
    P1 = {s: px(s, True) for s in one}
    P = dict(P1)
    for s in one:                                  # synthetic 3x: build Open/Close paths from 3x half-session returns
        d = P1[s]
        rn = (d.Open / d.Close.shift() - 1).fillna(0)
        rd = (d.Close / d.Open - 1).fillna(0)
        o, c, lvl = [], [], 100.0
        for a, b in zip(rn, rd):
            lvl *= 1 + 3 * a - DRAG
            o.append(lvl)
            lvl *= 1 + 3 * b
            c.append(lvl)
        P[R.LEV[s]] = pd.DataFrame({"Open": o, "Close": c}, index=d.index)
    R.W0, R.W1 = W0, W1
    R.px = px
    import fetch_overnight as FO
    orig = FO.nights
    R.nights = lambda sym, start=None: orig(sym, start="1997-01-01")
    pos = R.signals(Praw)
    cal = P["SPY"].index[(P["SPY"].index >= W0) & (P["SPY"].index <= W1)]
    spy = P["SPY"].Close
    above = spy > spy.rolling(200).mean()
    runs = {"E4 signals only (cash otherwise)": R.run(pos, P, cal),
            "V4 SPY above 200d + 3x signals": R.run(pos, P, cal, base="SPY", base_cond=lambda d: bool(above.get(d, False))),
            "buy & hold SPY": R.run([], P, cal, base="SPY", only_base=True),
            "buy & hold simulated 3x S&P": R.run([], P, cal, base="UPRO", only_base=True)}
    for name, cv in runs.items():
        yrs = (cv.index[-1] - cv.index[0]).days / 365.25
        dd = (cv / cv.cummax() - 1).min()
        y = cv.groupby(cv.index.year).last().pct_change()
        y.iloc[0] = cv.groupby(cv.index.year).last().iloc[0] / 300 - 1
        print(f"{name:34s} ${cv.iloc[-1]:8,.0f} CAGR {100*((cv.iloc[-1]/300)**(1/yrs)-1):5.1f}% worstDD {100*dd:4.0f}% | "
              + " ".join(f"{yy % 100:02d}:{100*v:+.0f}" for yy, v in y.items()))


if __name__ == "__main__":
    main()
