"""Round 62-B: pre-auction dip as a TMV trade. Fresh check 1986-2001 (VUSTX) + 2013-26 account. preregistered_round62.md"""
import json
import math
from pathlib import Path

import pandas as pd
import yfinance as yf

import backtest_round46 as R
import backtest_round62 as A
import lever3x

ROOT = Path(__file__).resolve().parent


def old_events(cal):
    a = json.loads((ROOT / "history" / "treasury" / "auctions_1985_2001.json").read_text())
    d = sorted({pd.Timestamp(x["auction_date"]) for x in a if x.get("inflation_index_security") != "Yes"
                and x["original_security_term"] in ("10-Year", "20-Year", "30-Year")})
    idx = [cal.get_loc(x) for x in d if x in cal]
    ev = []
    for i in idx:
        if ev and i - ev[-1] <= 3:
            ev[-1] = i
        else:
            ev.append(i)
    return ev


def main():
    v = yf.Ticker("VUSTX").history(start="1986-01-01", end="2002-01-01", auto_adjust=True).Close
    v.index = pd.to_datetime(v.index.date)
    cal = v.index
    ev = [i for i in old_events(cal) if i >= 6]
    pre = pd.Series([v.iloc[i - 1] / v.iloc[i - 6] - 1 for i in ev], index=[cal[i] for i in ev])
    base = (v.shift(-5) / v - 1).dropna().mean()
    e = pre - base
    z = e.mean() / (pre.std(ddof=1) / math.sqrt(len(pre)))
    p_neg = 0.5 * math.erfc(-z / math.sqrt(2))
    print(f"FRESH 1986-2001 VUSTX pre-auction: n{len(pre)} up {100*(pre > 0).mean():.0f}% mean {100*pre.mean():+.3f}% vs any 5 sessions "
          f"{100*base:+.3f}% | excess {100*e.mean():+.3f}% p(dip) {p_neg:.4f}")
    ok1 = e.mean() < 0 and p_neg < 0.05
    print("PASS-1:", "yes" if ok1 else "no")
    Praw = {s: R.px(s, False) for s in R.LEV}
    P = {s: R.px(s, True) for s in list(R.LEV) + list(R.LEV.values()) + ["TMF", "TMV", "TLT"]}
    c2 = P["SPY"].index[(P["SPY"].index >= R.W0) & (P["SPY"].index <= R.W1)]
    pos = R.signals(Praw) + lever3x.holiday_positions(R.W0, R.W1) + lever3x.bond_positions(R.W0, R.W1)
    tl = P["TLT"].index
    adds = []
    for i in A.events(tl):
        if 6 <= i and R.W0 <= str(tl[i - 6].date()) <= R.W1:
            adds.append(("hold", tl[i - 6], tl[i - 1], "TMV"))
    tr = pd.Series([P["TMV"].Close[b] / P["TMV"].Close[a] - 1 for _, a, b, _ in adds if a in P["TMV"].index and b in P["TMV"].index])
    print(f"TMV per window 2013-26: n{len(tr)} up {100*(tr > 0).mean():.0f}% mean {100*tr.mean():+.2f}% worst {100*tr.min():+.1f}%")
    res = {}
    for name, pp in (("live system", pos), ("live + TMV before auctions", pos + adds)):
        cv = R.run(pp, P, c2)
        yrs = (cv.index[-1] - cv.index[0]).days / 365.25
        c = (cv.iloc[-1] / 300) ** (1 / yrs) - 1
        dd = (cv / cv.cummax() - 1).min()
        res[name] = (c, dd)
        print(f"{name:30s} ${cv.iloc[-1]:9,.0f} {100*c:5.1f}%/yr worst {100*dd:4.0f}%")
    (c0, d0), (c1, d1) = res.values()
    ok2 = c1 > c0 and d1 >= d0 - 0.03
    print("account rule:", "met" if ok2 else "NOT met", "| R62-B verdict:", "KEEP (candidate)" if ok1 and ok2 else "do not add")


if __name__ == "__main__":
    main()
