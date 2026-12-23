"""Round 57: FOMC-cycle even weeks (Cieslak-Morse-Vissing-Jorgensen 2019) and OPEX week. history/preregistered_round57.md"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_round46 as R
import backtest_round53 as T
import lever3x

ROOT = Path(__file__).resolve().parent
EVEN = set(range(-1, 4)) | set(range(9, 14)) | set(range(19, 24)) | set(range(29, 34))


def fomc():
    f = sorted(pd.Timestamp(d) for d in json.loads((ROOT / "history" / "long" / "fomc_dates.json").read_text()))
    f = [d for i, d in enumerate(f) if not (i + 1 < len(f) and (f[i + 1] - d).days <= 1)]
    return [d for d in f if str(d.date()) not in T.UNSCHEDULED]


def even_days(cal):
    """Boolean Series on trading calendar cal: True on FOMC-cycle even-week days."""
    cal = pd.DatetimeIndex(cal)
    f = [d for d in fomc() if cal[0] <= d <= cal[-1] + pd.Timedelta(days=60)]
    pos = {}
    for d in f:
        i = cal.searchsorted(d)              # index of day 0 (or the next session if d isn't one)
        pos[i] = d
    starts = sorted(pos)
    cyc = pd.Series(np.nan, index=cal)
    for j, i0 in enumerate(starts):
        i1 = starts[j + 1] if j + 1 < len(starts) else len(cal) + 1
        for i in range(max(i0 - 1, 0), min(i1 - 1, len(cal))):       # from day -1 to the day before next day -1
            cyc.iloc[i] = i - i0
    return cyc.isin(EVEN) & cyc.notna(), cyc


def opex_days(cal):
    cal = pd.DatetimeIndex(cal)
    s = pd.Series(False, index=cal)
    for (y, m), g in pd.Series(cal, index=cal).groupby([cal.year, cal.month]):
        fr = pd.Timestamp(y, m, 1) + pd.Timedelta(days=(4 - pd.Timestamp(y, m, 1).weekday()) % 7 + 14)
        wk = (cal >= fr - pd.Timedelta(days=4)) & (cal <= fr)
        s[wk] = True
    return s


def test(r, flag, a, b):
    x, f = r[(r.index >= a) & (r.index <= b)], flag[(flag.index >= a) & (flag.index <= b)]
    i, o = x[f.reindex(x.index).fillna(False)], x[~f.reindex(x.index).fillna(False)]
    diff = i.mean() - o.mean()
    se = math.sqrt(i.var(ddof=1) / len(i) + o.var(ddof=1) / len(o))
    p = 0.5 * math.erfc(diff / se / math.sqrt(2))
    return len(i), i.mean(), o.mean(), diff, p


def main():
    spy = T.hist("SPY", "1993-01-01")
    r = spy.Close.pct_change().dropna()
    ev, cyc = even_days(spy.index)
    ox = opex_days(spy.index)
    print("=== per day, SPY close-to-close ===")
    res = {}
    for k, flag, periods in (("K1 FOMC even weeks", ev, (("1994-2016 (paper's years)", "1994-02-01", "2016-12-31"),
                                                          ("2017-2026 OUT OF SAMPLE", "2017-01-01", "2026-12-31"))),
                             ("K2 OPEX week", ox, (("2000-2012", "2000-01-01", "2012-12-31"), ("2013-2026", "2013-01-01", "2026-12-31"),
                                                   ("2000-2026 pooled", "2000-01-01", "2026-12-31")))):
        for lab, a, b in periods:
            n, mi, mo, d, p = test(r, flag, a, b)
            res[(k, lab)] = (d, p)
            print(f"{k:20s} {lab:28s} days {n:4d} | in {100*mi:+.3f}%/day vs other {100*mo:+.3f}%/day | diff {100*d:+.3f} p {p:.4f}")
    # by-week detail out of sample
    x = pd.DataFrame({"r": r, "c": cyc.reindex(r.index)}).dropna()
    x = x[x.index >= "2017-01-01"]
    x["wk"] = pd.cut(x.c, [-2, 3, 8, 13, 18, 23, 28, 33, 99], labels=["w0", "w1", "w2", "w3", "w4", "w5", "w6", "w7+"])
    print("2017-26 by FOMC week (avg %/day):", " ".join(f"{k}:{100*v:+.3f}" for k, v in x.groupby("wk", observed=True).r.mean().items()))
    k1 = res[("K1 FOMC even weeks", "2017-2026 OUT OF SAMPLE")]
    k1r = res[("K1 FOMC even weeks", "1994-2016 (paper's years)")]
    k2 = [res[("K2 OPEX week", l)] for l in ("2000-2012", "2013-2026", "2000-2026 pooled")]
    passers = []
    if k1[0] > 0 and k1[1] < 0.05 and k1r[0] > 0:
        passers.append("K1")
    if k2[0][0] > 0 and k2[1][0] > 0 and k2[2][1] < 0.05:
        passers.append("K2")
    print("per-day passers:", passers or "none")
    if not passers:
        return
    Praw = {s: R.px(s, False) for s in R.LEV}
    P = {s: R.px(s, True) for s in list(R.LEV) + list(R.LEV.values())}
    cal = P["SPY"].index[(P["SPY"].index >= R.W0) & (P["SPY"].index <= R.W1)]
    pos = R.signals(Praw) + lever3x.holiday_positions(R.W0, R.W1)
    nxt = pd.Series(cal[1:].tolist() + [cal[-1]], index=cal)
    base_run = R.run(pos, P, cal)
    rows = {"live system (E4 + pre-holiday)": base_run}
    for k in passers:
        flag = (ev if k == "K1" else ox).reindex(cal).fillna(False)
        cond = lambda d, f=flag: bool(f.get(nxt.get(d, d), False))
        rows[f"  + UPRO on {k} days when idle"] = R.run(pos, P, cal, base="UPRO", base_cond=cond)
        rows[f"UPRO only on {k} days"] = R.run([], P, cal, base="UPRO", base_cond=cond, only_base=True)
    out = {}
    for name, cv in rows.items():
        yrs = (cv.index[-1] - cv.index[0]).days / 365.25
        c = (cv.iloc[-1] / 300) ** (1 / yrs) - 1
        dd = (cv / cv.cummax() - 1).min()
        out[name] = (c, dd)
        print(f"{name:36s} ${cv.iloc[-1]:9,.0f} {100*c:5.1f}%/yr worst {100*dd:4.0f}%")
    for k in passers:
        c0, d0 = out["live system (E4 + pre-holiday)"]
        c1, d1 = out[f"  + UPRO on {k} days when idle"]
        print(f"{k} 2013-26 account rule:", "met" if (c1 > c0 and d1 >= d0 - 0.03) else "NOT met",
              "(1999-2012 simulated check runs only if met)")


if __name__ == "__main__":
    main()
