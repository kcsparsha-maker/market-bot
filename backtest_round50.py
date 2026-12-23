"""Round 50: E4 3x account + the dip-buy edge on 30 more tickers as 1x shares (see history/preregistered_round50.md)."""
import numpy as np
import pandas as pd
import yfinance as yf

import backtest_round46 as R
from fetch_overnight import rsi2

T30 = ("XLK XLF XLE XLV XLY XLP XLI XLU XLB EWJ EWG EWU EWC EWA NVDA TSLA AAPL MSFT AMZN META GOOGL AMD NFLX JPM BA "
       "XOM INTC DIS BAC WMT").split()


def px(sym, adj, start="2011-06-01", end=None):
    for _ in range(3):
        try:
            d = yf.Ticker(sym).history(start=start, end=end, auto_adjust=adj)
        except Exception:
            d = None
        if d is not None and len(d):
            d.index = pd.to_datetime(d.index.date)
            return d
    return None


def dip_positions(raw, w0, w1):
    pos = []
    for t, d in raw.items():
        if d is None or len(d) < 210:
            continue
        c = d.Close
        s5, s200, r2 = c.rolling(5).mean(), c.rolling(200).mean(), rsi2(c)
        idx = list(c.index)
        i = 0
        while i < len(idx):
            day = idx[i]
            if w0 <= str(day.date()) <= w1 and c.iloc[i] > s200.iloc[i] and r2.iloc[i] < 5:
                j = i + 1
                while j < len(idx) and not (c.iloc[j] > s5.iloc[j] or j - i >= 10):
                    j += 1
                if j >= len(idx):
                    break
                pos.append(("hold", day, idx[j], t))
                i = j + 1
                continue
            i += 1
    return pos


def stats(cv):
    yrs = (cv.index[-1] - cv.index[0]).days / 365.25
    a, b = cv[cv.index < "2020-01-01"], cv[cv.index >= "2019-12-31"]
    cg = lambda c: (c.iloc[-1] / c.iloc[0]) ** (365.25 / max((c.index[-1] - c.index[0]).days, 1)) - 1
    dd = (cv / cv.cummax() - 1).min()
    y = cv.groupby(cv.index.year).last().pct_change()
    y.iloc[0] = cv.groupby(cv.index.year).last().iloc[0] / 300 - 1
    return (cv.iloc[-1] / 300) ** (1 / yrs) - 1, cg(a), cg(b), dd, y


def main():
    Praw = {s: R.px(s, False) for s in R.LEV}
    P = {s: R.px(s, True) for s in list(R.LEV) + list(R.LEV.values())}
    raw30 = {t: px(t, False) for t in T30}
    for t in T30:
        a = px(t, True)
        if a is not None:
            P[t] = a
    cal = P["SPY"].index[(P["SPY"].index >= R.W0) & (P["SPY"].index <= R.W1)]
    e4 = R.signals(Praw)
    d1 = dip_positions(raw30, R.W0, R.W1)
    print("D1 trades", len(d1), "| E4 positions", len(e4))
    res = {"E4 (3x signals only)": R.run(e4, P, cal), "D1 30-ticker dip-buy (1x)": R.run(d1, P, cal),
           "D2 = E4 + D1": R.run(e4 + d1, P, cal)}
    print(f"{'system ($300, 2013-2026)':30s} {'final':>9s} {'CAGR':>6s} {'13-19':>6s} {'20-26':>6s} {'worstDD':>7s}")
    for k, cv in res.items():
        c, a, b, dd, y = stats(cv)
        print(f"{k:30s} ${cv.iloc[-1]:8,.0f} {100*c:5.1f}% {100*a:5.1f}% {100*b:5.1f}% {100*dd:6.0f}%")
    for k in ("E4 (3x signals only)", "D2 = E4 + D1"):
        _, _, _, _, y = stats(res[k])
        print(f"  {k[:22]:22s} " + " ".join(f"{yy % 100:02d}:{100*v:+4.0f}" for yy, v in y.items()))
    # per-trade check of D1 (1x)
    rr = [float(P[i].Close[b] / P[i].Close[a] - 1) for _, a, b, i in d1 if a in P[i].index and b in P[i].index]
    rr = np.array(rr) - 2 * R.SLIP
    print(f"D1 per trade: n {len(rr)} mean {100*rr.mean():+.2f}% win {100*(rr > 0).mean():.0f}% worst {100*rr.min():+.1f}%")
    pd.to_pickle(res, R.ROOT / "history" / "long" / "r50_curves.pkl")


if __name__ == "__main__":
    main()
