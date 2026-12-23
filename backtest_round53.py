"""Round 53: pre-holiday, turn-of-month and FOMC-eve timing, then added to the E4 3x account if they pass.
See history/preregistered_round53.md."""
import json
import math
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

import backtest_round46 as R

ROOT = Path(__file__).resolve().parent
UNSCHEDULED = {"2001-01-03", "2001-04-18", "2001-09-17", "2008-01-22", "2008-10-08", "2020-03-03", "2020-03-15",
               "2020-03-16", "2010-05-09"}


def easter(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    return date(y, (h + l - 7 * m + 114) // 31, ((h + l - 7 * m + 114) % 31) + 1)


def nth(y, m, wd, n):
    if n > 0:
        d = date(y, m, 1)
        d += timedelta((wd - d.weekday()) % 7)
        return d + timedelta(7 * (n - 1))
    d = (date(y, m + 1, 1) if m < 12 else date(y + 1, 1, 1)) - timedelta(1)
    return d - timedelta((d.weekday() - wd) % 7)


def obs(d, newyear=False):
    if d.weekday() == 5:
        return None if newyear else d - timedelta(1)
    if d.weekday() == 6:
        return d + timedelta(1)
    return d


def holidays(y):
    out = [obs(date(y, 1, 1), True)]
    if y >= 1998:
        out.append(nth(y, 1, 0, 3))
    out.append(nth(y, 2, 0, 3) if y >= 1971 else obs(date(y, 2, 22)))
    out.append(easter(y) - timedelta(2))
    out.append(nth(y, 5, 0, -1) if y >= 1971 else obs(date(y, 5, 30)))
    if y >= 2022:
        out.append(obs(date(y, 6, 19)))
    out += [obs(date(y, 7, 4)), nth(y, 9, 0, 1), nth(y, 11, 3, 4), obs(date(y, 12, 25))]
    return [pd.Timestamp(d) for d in out if d]


def hist(sym, start):
    for _ in range(3):
        d = yf.Ticker(sym).history(start=start, auto_adjust=True)
        if len(d):
            d.index = pd.to_datetime(d.index.date)
            return d
    raise RuntimeError(sym)


def trades(cal, kind):
    """Position tuples (kind, start, end) on trading calendar cal (DatetimeIndex)."""
    cal = pd.DatetimeIndex(cal)
    s = set(cal)
    out = []
    if kind == "H1":
        for y in range(cal[0].year, cal[-1].year + 1):
            for h in holidays(y):
                if h in s or h.weekday() >= 5 or h <= cal[1] or h > cal[-1]:
                    continue
                i = cal.searchsorted(h) - 1           # L = last trading day before the holiday
                out.append(("hold", cal[i - 1], cal[i]))
    elif kind == "H2":
        ym = pd.Series(cal.year * 100 + cal.month, index=cal)
        last = ym.index[(ym != ym.shift(-1)).values][:-1]     # last trading day of each month (complete months)
        for t in last:
            i = cal.get_loc(t)
            if i - 1 >= 0 and i + 3 < len(cal):
                out.append(("hold", cal[i - 1], cal[i + 3]))
    elif kind == "H3":
        f = sorted(pd.Timestamp(d) for d in json.loads((ROOT / "history" / "long" / "fomc_dates.json").read_text()))
        f = [d for i, d in enumerate(f) if not (i + 1 < len(f) and (f[i + 1] - d).days <= 1)]
        for d in f:
            if str(d.date()) in UNSCHEDULED or d not in s:
                continue
            i = cal.get_loc(d)
            if i >= 1:
                out.append(("night", cal[i - 1], cal[i - 1]))
    return out


def ret1x(p, t):
    k, a, b = t
    if k == "night":
        i = p.index.get_loc(a)
        return p.Open.iloc[i + 1] / p.Close.iloc[i] - 1 if i + 1 < len(p) else np.nan
    return p.Close[b] / p.Close[a] - 1


def stat(x):
    x = pd.Series(x).dropna()
    if len(x) < 3:
        return len(x), np.nan, np.nan, np.nan
    t = x.mean() / x.std(ddof=1) * math.sqrt(len(x))
    return len(x), x.mean(), (x > 0).mean(), 0.5 * math.erfc(t / math.sqrt(2))


def per_trade():
    spy = hist("SPY", "1993-01-01")
    gspc = hist("^GSPC", "1950-01-01")
    res = {}
    print("=== per-trade, 1x SPY (real) ===")
    for k, lab in (("H1", "pre-holiday"), ("H2", "turn-of-month"), ("H3", "FOMC eve night")):
        tr = [t for t in trades(spy.index, k) if t[1] >= pd.Timestamp("2000-01-01")]
        r = pd.Series([ret1x(spy, t) for t in tr], index=[t[1] for t in tr])
        n, m, w, p = stat(r)
        h1, h2 = r[r.index < "2013-01-01"].mean(), r[r.index >= "2013-01-01"].mean()
        res[k] = (p, m, h1, h2)
        # all other days for comparison (average 1x day / night)
        base = (spy.Close.pct_change() if k != "H3" else spy.Open / spy.Close.shift() - 1)
        base = base[base.index >= "2000-01-01"].mean()
        days = {"H1": 1, "H2": 4, "H3": 0}[k]
        print(f"{k} {lab:16s} n{n:4d} win {100*w:3.0f}% mean {100*m:+.3f}% | 2000-12 {100*h1:+.3f}% 2013-26 {100*h2:+.3f}% "
              f"| p {p:.4f} | a random {'night' if k=='H3' else str(days)+'-day hold'} averages "
              f"{100*base*max(days,1):+.3f}%")
        if k in ("H1", "H2"):
            tg = [t for t in trades(gspc.index, k) if t[1] < pd.Timestamp("2000-01-01")]
            rg = pd.Series([ret1x(gspc, t) for t in tg])
            n2, m2, w2, p2 = stat(rg)
            print(f"   info: S&P index 1950-1999 n{n2:4d} win {100*w2:3.0f}% mean {100*m2:+.3f}% p {p2:.4f}")
    # Benjamini-Hochberg at 0.05
    ps = sorted((v[0], k) for k, v in res.items())
    passed = set()
    for rank, (p, k) in enumerate(ps, 1):
        if p <= 0.05 * rank / len(ps):
            passed = {kk for _, kk in ps[:rank]}
    final = [k for k in res if k in passed and res[k][1] > 0 and res[k][2] > 0 and res[k][3] > 0]
    print("BH passers with both halves > 0:", final or "none")
    return final


def account(extra_kinds):
    Praw = {s: R.px(s, False) for s in R.LEV}
    P = {s: R.px(s, True) for s in list(R.LEV) + list(R.LEV.values())}
    cal = P["SPY"].index[(P["SPY"].index >= R.W0) & (P["SPY"].index <= R.W1)]
    base = R.signals(Praw)
    out = {"E4": R.run(base, P, cal)}
    for k in extra_kinds:
        ex = [(kd, a, b, "UPRO") for kd, a, b in trades(P["SPY"].index, k) if R.W0 <= str(a.date()) <= R.W1]
        out[f"E4 + {k}"] = R.run(base + ex, P, cal)
    if len(extra_kinds) > 1:
        ex = [(kd, a, b, "UPRO") for k in extra_kinds for kd, a, b in trades(P["SPY"].index, k)
              if R.W0 <= str(a.date()) <= R.W1]
        out["E4 + all passers"] = R.run(base + ex, P, cal)
    return out


def account_synth(extra_kinds):
    import backtest_round46b as B
    import fetch_overnight as FO
    one = ["SPY", "QQQ", "IWM", "DIA"]
    Praw = {s: B.px(s, False) for s in one}
    P1 = {s: B.px(s, True) for s in one}
    P = dict(P1)
    for s in one:
        d = P1[s]
        rn = (d.Open / d.Close.shift() - 1).fillna(0)
        rd = (d.Close / d.Open - 1).fillna(0)
        o, c, lvl = [], [], 100.0
        for a, b in zip(rn, rd):
            lvl *= 1 + 3 * a - B.DRAG
            o.append(lvl)
            lvl *= 1 + 3 * b
            c.append(lvl)
        P[R.LEV[s]] = pd.DataFrame({"Open": o, "Close": c}, index=d.index)
    saved = (R.W0, R.W1, R.px, R.nights)
    R.W0, R.W1, R.px = B.W0, B.W1, B.px
    orig = FO.nights
    R.nights = lambda sym, start=None: orig(sym, start="1997-01-01")
    try:
        base = R.signals(Praw)
        cal = P["SPY"].index[(P["SPY"].index >= B.W0) & (P["SPY"].index <= B.W1)]
        out = {"E4 (1999-2012 sim)": R.run(base, P, cal)}
        for k in extra_kinds:
            ex = [(kd, a, b, "UPRO") for kd, a, b in trades(P["SPY"].index, k) if B.W0 <= str(a.date()) <= B.W1]
            out[f"E4 + {k} (1999-2012 sim)"] = R.run(base + ex, P, cal)
        if len(extra_kinds) > 1:
            ex = [(kd, a, b, "UPRO") for k in extra_kinds for kd, a, b in trades(P["SPY"].index, k)
                  if B.W0 <= str(a.date()) <= B.W1]
            out["E4 + all passers (1999-2012 sim)"] = R.run(base + ex, P, cal)
    finally:
        R.W0, R.W1, R.px, R.nights = saved
    return out


def show(runs):
    rows = {}
    for name, cv in runs.items():
        yrs = (cv.index[-1] - cv.index[0]).days / 365.25
        cagr = (cv.iloc[-1] / 300) ** (1 / yrs) - 1
        dd = (cv / cv.cummax() - 1).min()
        rows[name] = (cagr, dd)
        print(f"{name:36s} ${cv.iloc[-1]:9,.0f} CAGR {100*cagr:5.1f}% worst drop {100*dd:4.0f}%")
    return rows


def main(force=None):
    final = per_trade() if force is None else force
    if not final:
        print("nothing to add to E4")
        return
    print("\n=== account: 2013-2026 real 3x ===")
    a = show(account(final))
    print("\n=== account: 1999-2012 simulated 3x ===")
    b = show(account_synth(final))
    for k in final:
        ok = (a[f"E4 + {k}"][0] > a["E4"][0] and a[f"E4 + {k}"][1] >= a["E4"][1] - 0.03
              and b[f"E4 + {k} (1999-2012 sim)"][0] >= b["E4 (1999-2012 sim)"][0])
        print(f"{k}: {'KEEP (candidate)' if ok else 'do not add'}")


if __name__ == "__main__":
    import sys
    main(sys.argv[1:] or None)
