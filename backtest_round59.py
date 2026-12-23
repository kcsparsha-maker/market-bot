"""Round 59: next-expiry ATM straddle bought at the open, sold at the close, on random days. preregistered_round59.md"""
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
FEE = 0.0003


def load(sym, exp, day):
    f = ROOT / "history" / "theta" / sym / f"q_{exp}_{day}_5m.pkl"
    if not f.exists():
        return None
    q = pd.read_pickle(f)
    if not len(q) or "bid" not in q:
        return None
    q["right"] = q["right"].str.upper().str[0]
    q["hm"] = q.timestamp.str.slice(11, 16)
    b = q.pivot_table(index="hm", columns=["right", "strike"], values="bid", aggfunc="last")
    a = q.pivot_table(index="hm", columns=["right", "strike"], values="ask", aggfunc="last")
    return b, a


def trade(b, a, t0, t1):
    if t0 not in b.index or t1 not in b.index:
        return None
    try:
        cb, ca, pb, pa = b.loc[t0]["C"], a.loc[t0]["C"], b.loc[t0]["P"], a.loc[t0]["P"]
    except KeyError:
        return None
    ks = [k for k in set(cb.index) & set(pb.index) if cb[k] > 0 and pb[k] > 0 and ca[k] > 0 and pa[k] > 0]
    if len(ks) < 5:
        return None
    k = min(ks, key=lambda x: abs((cb[x] + ca[x]) / 2 - (pb[x] + pa[x]) / 2))
    cost = ca[k] + pa[k] + 2 * FEE
    try:
        out = b.loc[t1]["C"][k] + b.loc[t1]["P"][k] - 2 * FEE
    except KeyError:
        return None
    if not (np.isfinite(cost) and np.isfinite(out)) or cost <= 0:
        return None
    return {"k": k, "cost": cost, "ret": max(out, 0) / cost - 1}


def main():
    rows = []
    for sym in ("SPY", "QQQ"):
        n = pd.read_pickle(ROOT / "history" / "long" / f"overnight_nights_{sym}.pkl")
        ctl = n[n.tier.fillna("CONTROL") == "CONTROL"] if n.tier.isna().any() else n[n.tier == "CONTROL"]
        for d, r in ctl.iterrows():
            exp = pd.Timestamp(r.exp)
            got = load(sym, str(exp.date()), str(pd.Timestamp(d).date()))
            if got is None:
                continue
            b, a = got
            for lab, t0, t1 in (("P 9:35->15:55", "09:35", "15:55"), ("10:00->15:55", "10:00", "15:55"),
                                ("9:35->12:00", "09:35", "12:00")):
                x = trade(b, a, t0, t1)
                if x:
                    rows.append({"sym": sym, "day": pd.Timestamp(d), "dte": (exp - pd.Timestamp(d)).days, "v": lab, **x})
    t = pd.DataFrame(rows)
    t.to_pickle(ROOT / "history" / "long" / "r59_trades.pkl")

    def line(lab, g):
        x = g.groupby("day").ret.mean()
        if len(x) < 5:
            return f"{lab:30s} n{len(x)}"
        p = 0.5 * math.erfc(x.mean() / (x.std(ddof=1) / math.sqrt(len(x))) / math.sqrt(2))
        h1, h2 = g[g.day < "2023-01-01"].ret.mean(), g[g.day >= "2023-01-01"].ret.mean()
        return (f"{lab:30s} n{len(g):4d} win {100*(g.ret > 0).mean():3.0f}% mean {100*g.ret.mean():+6.2f}% med "
                f"{100*g.ret.median():+6.2f}% cost ${100*g.cost.mean():4.0f} | 20-22 {100*h1:+6.2f}% 23-26 {100*h2:+6.2f}% | p {p:.4f}")
    for v, g in t.groupby("v", sort=False):
        print(line(v + (" (PRIMARY)" if v.startswith("P") else ""), g))
        if v.startswith("P"):
            for s, gg in g.groupby("sym"):
                print(line("   " + s, gg))
            print(line("   1 day to expiry", g[g.dte == 1]))
            print(line("   2-4 days (weekend etc.)", g[g.dte > 1]))
    g = t[t.v.str.startswith("P")]
    x = g.groupby("day").ret.mean()
    p = 0.5 * math.erfc(x.mean() / (x.std(ddof=1) / math.sqrt(len(x))) / math.sqrt(2))
    ok = x.mean() > 0 and p < 0.05 and g[g.day < "2023-01-01"].ret.mean() > 0 and g[g.day >= "2023-01-01"].ret.mean() > 0
    print("\nverdict:", "PASS (candidate)" if ok else "FAILED")


if __name__ == "__main__":
    main()
