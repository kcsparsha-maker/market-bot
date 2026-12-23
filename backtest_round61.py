"""Round 61: bond side of month-end rebalancing (stocks beat bonds 3.2%+ -> TLT/TMF last 3 sessions). preregistered_round61.md"""
import math

import numpy as np
import pandas as pd

import backtest_round46 as R
import backtest_round53 as T
import lever3x

BEAT = 0.032


def windows(spy, tlt):
    out = []
    s = spy[spy.index >= "2002-08-01"]
    for (y, m), g in s.groupby([s.index.year, s.index.month]):
        if len(g) < 6:
            continue
        prev = spy[spy.index < g.index[0]]
        if not len(prev):
            continue
        p0, sd, ed = prev.index[-1], g.index[-4], g.index[-1]
        if p0 not in tlt.index or sd not in tlt.index:
            continue
        gap = (spy[sd] / spy[p0] - 1) - (tlt[sd] / tlt[p0] - 1)
        out.append((sd, ed, gap))
    return out


def main():
    spy, tlt = T.hist("SPY", "2002-01-01").Close, T.hist("TLT", "2002-01-01").Close
    w = [x for x in windows(spy, tlt) if x[2] >= BEAT and x[1] < pd.Timestamp("2026-12-01")]
    r = pd.Series([tlt[b] / tlt[a] - 1 for a, b, _ in w], index=[a for a, _, _ in w])
    z = r.mean() / r.std(ddof=1) * math.sqrt(len(r))
    p = 0.5 * math.erfc(z / math.sqrt(2))
    h1, h2 = r[r.index < "2014-01-01"].mean(), r[r.index >= "2014-01-01"].mean()
    allw = windows(spy, tlt)
    base = pd.Series([tlt[b] / tlt[a] - 1 for a, b, _ in allw]).mean()
    print(f"M1 TLT, stocks beat bonds 3.2%+: n{len(r)} up {100*(r > 0).mean():.0f}% mean {100*r.mean():+.3f}% "
          f"(all month-ends {100*base:+.3f}%) | 2002-13 {100*h1:+.3f}% 2014-26 {100*h2:+.3f}% | p {p:.4f}")
    try:
        sx = T.hist("SPXU", "2009-06-01").Close
        rs = pd.Series([sx[b] / sx[a] - 1 for a, b, _ in w if a in sx.index and b in sx.index])
        print(f"M2 info SPXU same windows: n{len(rs)} up {100*(rs > 0).mean():.0f}% mean {100*rs.mean():+.3f}%")
    except Exception as e:
        print("M2 unavailable", e)
    ok = r.mean() > 0 and p < 0.05 and h1 > 0 and h2 > 0
    print("M1 verdict:", "PASS" if ok else "FAILED")
    if not ok:
        return
    Praw = {s: R.px(s, False) for s in R.LEV}
    P = {s: R.px(s, True) for s in list(R.LEV) + list(R.LEV.values()) + ["TMF"]}
    cal = P["SPY"].index[(P["SPY"].index >= R.W0) & (P["SPY"].index <= R.W1)]
    pos = R.signals(Praw) + lever3x.holiday_positions(R.W0, R.W1)
    ex = [("hold", a, b, "TMF") for a, b, g in windows(P["SPY"].Close, P["TLT"].Close if "TLT" in P else R.px("TLT", True).Close)
          if g >= BEAT and R.W0 <= str(a.date()) <= R.W1]
    res = {}
    for name, pp in (("live system", pos), ("live + TMF month-end", pos + ex)):
        cv = R.run(pp, P, cal)
        yrs = (cv.index[-1] - cv.index[0]).days / 365.25
        c = (cv.iloc[-1] / 300) ** (1 / yrs) - 1
        dd = (cv / cv.cummax() - 1).min()
        res[name] = (c, dd)
        print(f"{name:24s} ${cv.iloc[-1]:9,.0f} {100*c:5.1f}%/yr worst {100*dd:4.0f}%")
    (c0, d0), (c1, d1) = res.values()
    print("account rule:", "KEEP (candidate)" if c1 > c0 and d1 >= d0 - 0.03 else "do not add")


if __name__ == "__main__":
    main()
