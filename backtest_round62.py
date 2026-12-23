"""Round 62: Treasury auction cycle in TLT/TMF (Lou, Yan & Zhang 2013). history/preregistered_round62.md"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_round46 as R
import backtest_round53 as T
import lever3x

ROOT = Path(__file__).resolve().parent


def events(cal):
    a = json.loads((ROOT / "history" / "treasury" / "auctions.json").read_text())
    d = sorted({pd.Timestamp(x["auction_date"]) for x in a if x.get("inflation_index_security") != "Yes"
                and x.get("floating_rate") != "Yes" and x["original_security_term"] in ("10-Year", "20-Year", "30-Year")})
    idx = [cal.get_loc(x) for x in d if x in cal]
    ev = []
    for i in idx:
        if ev and i - ev[-1] <= 3:
            ev[-1] = i
        else:
            ev.append(i)
    return ev


def main():
    tlt = T.hist("TLT", "2002-07-01").Close
    cal = tlt.index
    ev = [i for i in events(cal) if 6 <= i < len(cal) - 3]
    a1 = pd.Series([tlt.iloc[i + 3] / tlt.iloc[i] - 1 for i in ev], index=[cal[i] for i in ev])
    a2 = pd.Series([tlt.iloc[i - 1] / tlt.iloc[i - 6] - 1 for i in ev], index=[cal[i] for i in ev])
    allw = (tlt.shift(-3) / tlt - 1).dropna()
    allw5 = (tlt.shift(-5) / tlt - 1).dropna()

    def ex(x, base, a, b):
        x = x[(x.index >= a) & (x.index <= b)]
        m = base[(base.index >= a) & (base.index <= b)].mean()
        e = x - m
        z = e.mean() / (x.std(ddof=1) / math.sqrt(len(x)))
        return len(x), x.mean(), m, e.mean(), 0.5 * math.erfc(z / math.sqrt(2)), (x > 0).mean()
    print("=== TLT around 10/20/30-year auctions ===")
    out = {}
    for lab, x, base in (("A1 post-auction (event close -> +3 sessions) PRIMARY", a1, allw), ("A2 pre-auction (-6 -> -1 close)", a2, allw5)):
        for per, a, b in (("2002-2026", "2002-01-01", "2026-12-31"), ("2002-2013", "2002-01-01", "2013-12-31"), ("2014-2026", "2014-01-01", "2026-12-31")):
            n, m, mb, e, p, up = ex(x, base, a, b)
            out[(lab[:2], per)] = (e, p)
            print(f"{lab:52s} {per}: n{n:3d} up {100*up:3.0f}% mean {100*m:+.3f}% vs any window {100*mb:+.3f}% | excess {100*e:+.3f}% p {p:.4f}")
    ok = out[("A1", "2002-2026")][0] > 0 and out[("A1", "2002-2026")][1] < 0.05 and out[("A1", "2002-2013")][0] > 0 and out[("A1", "2014-2026")][0] > 0
    print("A1 verdict:", "PASS" if ok else "FAILED")
    if not ok:
        return
    Praw = {s: R.px(s, False) for s in R.LEV}
    P = {s: R.px(s, True) for s in list(R.LEV) + list(R.LEV.values()) + ["TMF"]}
    c2 = P["SPY"].index[(P["SPY"].index >= R.W0) & (P["SPY"].index <= R.W1)]
    pos = R.signals(Praw) + lever3x.holiday_positions(R.W0, R.W1) + lever3x.bond_positions(R.W0, R.W1)
    k = list(P["TMF"].index)
    adds = []
    for i in ev:
        d = cal[i]
        if d in P["TMF"].index and R.W0 <= str(d.date()) <= R.W1:
            j = k.index(d)
            if j + 3 < len(k):
                adds.append(("hold", d, k[j + 3], "TMF"))
    res = {}
    for name, pp in (("live system", pos), ("live + TMF after auctions", pos + adds)):
        cv = R.run(pp, P, c2)
        yrs = (cv.index[-1] - cv.index[0]).days / 365.25
        c = (cv.iloc[-1] / 300) ** (1 / yrs) - 1
        dd = (cv / cv.cummax() - 1).min()
        res[name] = (c, dd)
        print(f"{name:28s} ${cv.iloc[-1]:9,.0f} {100*c:5.1f}%/yr worst {100*dd:4.0f}%")
    (c0, d0), (c1, d1) = res.values()
    print("account rule:", "KEEP (candidate)" if c1 > c0 and d1 >= d0 - 0.03 else "do not add")


if __name__ == "__main__":
    main()
