"""Round 46: evolve the 3x-ETF timing account (see history/preregistered_round46.md).
Half-session simulation (day = open->close, night = close->next open), weights per half-session, cost = slippage x turnover,
total-return (dividend-adjusted) prices."""
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

from fetch_overnight import nights, rsi2

ROOT = Path(__file__).resolve().parent
SLIP = 0.0005
LEV = {"SPY": "UPRO", "QQQ": "TQQQ", "IWM": "TNA", "DIA": "UDOW"}
W0, W1 = "2013-01-01", "2026-12-10"


def px(sym, adj):
    for _ in range(3):
        d = yf.Ticker(sym).history(start="2011-06-01", auto_adjust=adj)
        if len(d):
            d.index = pd.to_datetime(d.index.date)
            return d
    raise RuntimeError(sym)


def signals(Praw, funds_night=("SPY", "QQQ"), w0=None, w1=None):
    """Returns list of (start_day, start_part, end_day, end_part, inst). A position is held over the half-sessions
    after the close of start_day through the close/open noted."""
    a0, a1 = w0 or W0, w1 or W1
    pos = []
    for one in funds_night:                                   # E1 nights: N(d)
        n = nights(one, start="2011-06-01")
        for d, r in n.iterrows():
            if isinstance(r.tier, str) and r.tier in ("STRONG", "GOOD") and a0 <= str(d.date()) <= a1:
                pos.append(("night", d, d, LEV[one]))
    for one, three in LEV.items():                            # E2 dip-buy: N(d) .. D(exit)
        c = Praw[one].Close
        s5, s200, r2 = c.rolling(5).mean(), c.rolling(200).mean(), rsi2(c)
        idx = list(c.index)
        i = 0
        while i < len(idx):
            d = idx[i]
            if a0 <= str(d.date()) <= a1 and c.iloc[i] > s200.iloc[i] and r2.iloc[i] < 5:
                j = i + 1
                while j < len(idx) and not (c.iloc[j] > s5.iloc[j] or j - i >= 10):
                    j += 1
                if j >= len(idx):
                    break
                pos.append(("hold", d, idx[j], three))
                i = j + 1
                continue
            i += 1
    spy_a, tlt_a = px("SPY", True).Close, px("TLT", True).Close   # E3 month-end
    s = spy_a[spy_a.index >= "2012-12-01"]
    for (y, m), g in s.groupby([s.index.year, s.index.month]):
        if len(g) < 6:
            continue
        prev = spy_a[spy_a.index < g.index[0]]
        if not len(prev):
            continue
        p0, sd, ed = prev.index[-1], g.index[-4], g.index[-1]
        gap = (spy_a[sd] / spy_a[p0] - 1) - (tlt_a[sd] / tlt_a[p0] - 1)
        if gap <= -0.0168 and a0 <= str(sd.date()) <= a1:
            pos.append(("hold", sd, ed, "UPRO"))
    return pos


def run(pos, P, cal, base=None, base_cond=None, only_base=False, alloc=1.0):
    """base: instrument held when no signal is open (if base_cond(close_day) True). only_base: ignore signals."""
    halves = [(d, h) for d in cal for h in ("D", "N")]
    w = {hs: [] for hs in halves}
    k = {d: i for i, d in enumerate(cal)}
    if not only_base:
        for kind, a, b, inst in pos:
            if a not in k:
                continue
            if kind == "night":
                w[(a, "N")].append(inst)
            else:
                ia, ib = k[a], k.get(b, None)
                if ib is None:
                    continue
                for i in range(ia, ib + 1):
                    if i > ia:
                        w[(cal[i], "D")].append(inst)
                    if i < ib:
                        w[(cal[i], "N")].append(inst)
    rN = {i: (P[i].Open.shift(-1) / P[i].Close - 1) for i in P}
    rD = {i: (P[i].Close / P[i].Open - 1) for i in P}
    eq, prev, curve = 300.0, {}, []
    for (d, h) in halves:
        lst = w[(d, h)]
        if lst:
            a_ = alloc(d if h == "N" else cal[max(k[d] - 1, 0)]) if callable(alloc) else alloc   # decided at the last close
            wt = {i: a_ * lst.count(i) / len(lst) for i in set(lst)}
        elif base:
            cd = d if h == "N" else cal[max(k[d] - 1, 0)]       # decision at the last close
            wt = {base: 1.0} if (base_cond is None or base_cond(cd)) else {}
        else:
            wt = {}
        turn = sum(abs(wt.get(i, 0) - prev.get(i, 0)) for i in set(wt) | set(prev))
        r = sum(v * (rN if h == "N" else rD)[i].get(d, 0.0) for i, v in wt.items())
        r = 0.0 if not np.isfinite(r) else r
        eq *= 1 + r - SLIP * turn
        prev = wt
        if h == "N":
            curve.append((d, eq))
    return pd.Series(dict(curve))


def stats(cv):
    yrs = lambda c: (c.index[-1] - c.index[0]).days / 365.25
    cagr = lambda c: (c.iloc[-1] / c.iloc[0]) ** (1 / yrs(c)) - 1
    a, b = cv[cv.index < "2020-01-01"], cv[cv.index >= "2019-12-31"]
    dd = (cv / cv.cummax() - 1).min()
    yearly = cv.groupby(cv.index.year).last().pct_change()
    yearly.iloc[0] = cv.groupby(cv.index.year).last().iloc[0] / 300 - 1
    return cagr(pd.concat([pd.Series({cv.index[0] - pd.Timedelta(days=1): 300.0}), cv])), cagr(a), cagr(b), dd, yearly


def main():
    Praw = {s: px(s, False) for s in LEV}
    P = {s: px(s, True) for s in list(LEV) + list(LEV.values())}
    cal = P["SPY"].index[(P["SPY"].index >= W0) & (P["SPY"].index <= W1)]
    spy = P["SPY"].Close
    above = (spy > spy.rolling(200).mean())
    qqq = P["QQQ"].Close
    q_above = (qqq > qqq.rolling(200).mean())
    pos2 = signals(Praw)
    pos4 = signals(Praw, funds_night=("SPY", "QQQ", "IWM", "DIA"))
    runs = {
        "E4 baseline (Round 45 system)": run(pos2, P, cal),
        "V1 + IWM/DIA nights": run(pos4, P, cal),
        "V2 core SPY + 3x on signals": run(pos2, P, cal, base="SPY"),
        "V3 UPRO above 200d (published)": run([], P, cal, base="UPRO", base_cond=lambda d: bool(above.get(d, False)), only_base=True),
        "V3b TQQQ above 200d": run([], P, cal, base="TQQQ", base_cond=lambda d: bool(q_above.get(d, False)), only_base=True),
        "V4 core SPY above 200d + 3x signals": run(pos2, P, cal, base="SPY", base_cond=lambda d: bool(above.get(d, False))),
        "buy & hold SPY": run([], P, cal, base="SPY", only_base=True),
        "buy & hold UPRO": run([], P, cal, base="UPRO", only_base=True),
        "buy & hold TQQQ": run([], P, cal, base="TQQQ", only_base=True),
    }
    print(f"{'system ($300 start, 2013-2026)':38s} {'final':>9s} {'CAGR':>6s} {'13-19':>6s} {'20-26':>6s} {'worstDD':>7s}  worst yr")
    out = {}
    for name, cv in runs.items():
        c, a, b, dd, yearly = stats(cv)
        out[name] = cv
        print(f"{name:38s} ${cv.iloc[-1]:8,.0f} {100*c:5.1f}% {100*a:5.1f}% {100*b:5.1f}% {100*dd:6.0f}%  "
              f"{int(yearly.idxmin())} {100*yearly.min():+.0f}%")
    print("\nyearly returns:")
    for name in ("E4 baseline (Round 45 system)", "V1 + IWM/DIA nights", "V2 core SPY + 3x on signals", "V4 core SPY above 200d + 3x signals", "V3 UPRO above 200d (published)"):
        _, _, _, _, y = stats(out[name])
        print(f"  {name[:30]:30s} " + " ".join(f"{yy % 100:02d}:{100*v:+4.0f}" for yy, v in y.items()))
    pd.to_pickle(out, ROOT / "history" / "long" / "r46_curves.pkl")


if __name__ == "__main__":
    main()
