"""Rounds 47 + 48: earnings straddle run-up (buy before, sell before the report) and post-crush directional options.
See history/preregistered_round47.md and preregistered_round48.md."""
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "history" / "theta" / "eod_all"
FEE = 0.0003


def load(sym, exp, a, b):
    f = CACHE / f"{sym}_{exp}_{a:%Y%m%d}_{b:%Y%m%d}.pkl"
    if not f.exists():
        return None
    d = pd.read_pickle(f)
    if not len(d) or "bid" not in d.columns:
        return None
    d["right"] = d.right.str.upper()
    return d.set_index(["date", "strike", "right"])[["bid", "ask"]].sort_index()


def atm(q, day):
    try:
        s = q.loc[day]
    except KeyError:
        return None
    s = s[(s.bid > 0) & (s.ask > 0)]
    try:
        c, p = s.xs("CALL", level="right"), s.xs("PUT", level="right")
    except KeyError:
        return None
    k = c.index.intersection(p.index)
    if not len(k):
        return None
    diff = ((c.loc[k].bid + c.loc[k].ask) / 2 - (p.loc[k].bid + p.loc[k].ask) / 2).abs()
    return float(diff.idxmin())


def get(q, day, k, right, side):
    try:
        return float(q.loc[(day, k, right), side])
    except KeyError:
        return None


def pclust(g, col="ret", by="entry_day"):
    x = g.groupby(by)[col].mean()
    n = len(x)
    if n < 3 or x.std() == 0:
        return float("nan")
    t = x.mean() / x.std(ddof=1) * math.sqrt(n)
    return 0.5 * math.erfc(t / math.sqrt(2))


def line(lab, g, col="ret"):
    if not len(g):
        return f"{lab:36s} n0"
    r = g[col]
    h1, h2 = r[g.entry_day < "2023-01-01"].mean(), r[g.entry_day >= "2023-01-01"].mean()
    pf = r[r > 0].sum() / max(-r[r < 0].sum(), 1e-9)
    return (f"{lab:36s} n{len(g):4d} win {100*(r > 0).mean():3.0f}% mean {100*r.mean():+6.1f}% med {100*r.median():+6.1f}% "
            f"pf {pf:4.2f} cost ${g.cost.mean():4.0f} | 20-22 {100*h1:+6.1f}% 23-26 {100*h2:+6.1f}% | p {pclust(g, col):.4f}")


def r47():
    ev = pd.read_pickle(ROOT / "history" / "long" / "earn_events.pkl")
    rows = []
    for _, r in ev.iterrows():
        q = load(r.sym, r.exp, r.e5, r.P)
        if q is None:
            continue
        for lab, ed in (("e3", r.e3), ("e5", r.e5), ("e1", r.e1)):
            k = atm(q, ed)
            if k is None:
                continue
            ca, pa = get(q, ed, k, "CALL", "ask"), get(q, ed, k, "PUT", "ask")
            cb0, pb0 = get(q, ed, k, "CALL", "bid"), get(q, ed, k, "PUT", "bid")
            cb, pb = get(q, r.P, k, "CALL", "bid"), get(q, r.P, k, "PUT", "bid")
            ca1, pa1 = get(q, r.P, k, "CALL", "ask"), get(q, r.P, k, "PUT", "ask")
            if not ca or not pa or cb is None or pb is None:
                continue
            cost = ca + pa + 2 * FEE
            row = {"sym": r.sym, "entry_day": ed, "P": r.P, "v": lab, "cost": (ca + pa) * 100,
                   "ret": (max(cb - FEE, 0) + max(pb - FEE, 0) - cost) / cost,
                   "call": (max(cb - FEE, 0) - ca - FEE) / (ca + FEE)}
            if cb0 and pb0 and ca1 and pa1:
                row["mid"] = ((cb + ca1) / 2 + (pb + pa1) / 2) / ((cb0 + ca) / 2 + (pb0 + pa) / 2) - 1
            rows.append(row)
    t = pd.DataFrame(rows)
    t.to_pickle(ROOT / "history" / "long" / "r47_trades.pkl")
    print("=== R47 earnings straddle: buy before, sell at the last close before the report ===")
    g = t[t.v == "e3"]
    print(line("R47 entry 3 days before (PRIMARY)", g))
    print(line("   entry 5 days before", t[t.v == "e5"]))
    print(line("   entry 1 day before", t[t.v == "e1"]))
    print(line("   mid-price fills (info)", g.dropna(subset=["mid"]), "mid"))
    print(line("   call only (info)", g, "call"))
    for lo, hi, lab in ((0, 300, "<= $300"), (300, 700, "$300-700"), (700, 1e9, "> $700")):
        print(line(f"   straddle cost {lab}", g[(g.cost > lo) & (g.cost <= hi)]))
    by = g.groupby("sym").ret.agg(["mean", "size"])
    print(f"   tickers with mean > 0: {int((by['mean'] > 0).sum())} of {len(by)}")


def r48():
    f = ROOT / "history" / "long" / "earn_post.pkl"
    if not f.exists():
        print("R48: no data yet")
        return
    pe = pd.read_pickle(f)
    rows = []
    for _, r in pe.iterrows():
        q = load(r.sym, r.exp2, r.d1, r.d10)
        if q is None:
            continue
        k = atm(q, r.d1)
        if k is None:
            continue
        right = "CALL" if r.ret > 0 else "PUT"
        a = get(q, r.d1, k, right, "ask")
        if not a:
            continue
        for lab, xd in (("10d", r.d10), ("5d", r.d5)):
            b = get(q, xd, k, right, "bid")
            b = 0.0 if b is None else b
            rows.append({"sym": r.sym, "entry_day": r.d1, "v": lab, "big": abs(r.ret) >= 0.10, "cost": a * 100,
                         "ret": (max(b - FEE, 0) - a - FEE) / (a + FEE), "drift": float(np.sign(r.ret) * r.drift10)})
    t = pd.DataFrame(rows)
    t.to_pickle(ROOT / "history" / "long" / "r48_trades.pkl")
    print("\n=== R48 post-crush option in the reaction's direction (|move| >= 5%) ===")
    g = t[t.v == "10d"]
    print(line("R48 hold 10 days (PRIMARY)", g))
    print(line("   hold 5 days", t[t.v == "5d"]))
    print(line("   |move| >= 10%", g[g.big]))
    print(f"   stock's own 10-day drift in the reaction direction: {100*g.drift.mean():+.2f}% (n{len(g)}), "
          f"up-share {100*(g.drift > 0).mean():.0f}%")


if __name__ == "__main__":
    r47()
    r48()
