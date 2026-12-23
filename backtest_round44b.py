"""Round 44 test B: overnight-bounce nights traded with next-expiry calls (real ThetaData 5-min bid/ask).
See history/preregistered_round44.md."""
import math
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_round44a as A

ROOT = Path(__file__).resolve().parent
FEE = A.FEE


class Q(A.Quotes):
    def __init__(self, etf, exp, day):
        f = ROOT / "history" / "theta" / etf / f"q_{exp}_{day:%Y-%m-%d}_5m.pkl"
        self.ok = f.exists()
        if not self.ok:
            return
        q = pd.read_pickle(f)
        if not len(q) or "bid" not in q.columns:
            self.ok = False
            return
        q = q[(q.bid > 0) | (q.ask > 0)].copy()
        q["hm"] = q.timestamp.str.slice(11, 16)
        q["right"] = q.right.str.upper()
        self.q = q.set_index(["hm", "strike", "right"])[["bid", "ask"]].sort_index()
        self.ok = len(q) > 0


def pclust(g):
    x = g.groupby("day").ret.mean()
    n = len(x)
    if n < 3 or x.std() == 0:
        return float("nan")
    t = x.mean() / x.std(ddof=1) * math.sqrt(n)
    return 0.5 * math.erfc(t / math.sqrt(2))


def line(lab, g):
    if not len(g):
        return f"{lab:34s} n0"
    r = g.ret
    h1, h2 = r[g.day < "2023-01-01"].mean(), r[g.day >= "2023-01-01"].mean()
    pf = r[r > 0].sum() / max(-r[r < 0].sum(), 1e-9)
    return (f"{lab:34s} n{len(g):4d} win {100*(r > 0).mean():3.0f}% mean {100*r.mean():+6.1f}% med {100*r.median():+6.1f}% "
            f"pf {pf:4.2f} cost ${g.cost.mean():4.0f} | 20-22 {100*h1:+6.1f}% 23-26 {100*h2:+6.1f}% | p {pclust(g):.4f}")


def main():
    rows = []
    for etf in ("SPY", "QQQ"):
        fp = ROOT / "history" / "long" / f"overnight_nights_{etf}.pkl"
        if not fp.exists():
            print("no data yet for", etf)
            continue
        n = pd.read_pickle(fp)
        for d, r in n.iterrows():
            if r.exp is None or pd.isna(r.next_day):
                continue
            q0, q1 = Q(etf, r.exp, d), Q(etf, r.exp, r.next_day)
            if not (q0.ok and q1.ok):
                continue
            for ent in ("15:55", "16:00"):
                S = q0.spot("15:55")
                ks = q0.strikes(ent, "CALL")
                if S is None or not ks:
                    continue
                up = [k for k in ks if k >= S]
                if not up:
                    continue
                K = up[0]
                a = q0.px(ent, K, "CALL", "ask")
                if not a or a <= 0:
                    continue
                for ex in ("09:35", "09:45", "10:00", "15:55"):
                    b = q1.px(ex, K, "CALL", "bid")
                    b = 0.0 if b is None else b
                    cost = a + FEE
                    rows.append({"etf": etf, "day": d, "tier": r.tier, "entry": ent, "exit": ex, "K": K, "S": S,
                                 "dte": (pd.Timestamp(r.exp) - d).days, "cost": a * 100,
                                 "ret": (max(b - FEE, 0) - cost) / cost,
                                 "gap": float(r.get("open", np.nan))})
    t = pd.DataFrame(rows)
    t.to_pickle(ROOT / "history" / "long" / "r44b_trades.pkl")
    print("=== TEST B: overnight-bounce nights, next-expiry call, 2020-2026 (real bid/ask) ===")
    base = t[(t.entry == "15:55")]
    sg = base[base.tier.isin(["STRONG", "GOOD"])]
    ct = base[base.tier == "CONTROL"]
    for ex in ("09:45", "09:35", "10:00", "15:55"):
        g, c = sg[sg.exit == ex], ct[ct.exit == ex]
        tag = " (PRIMARY)" if ex == "09:45" else ""
        print(line(f"B STRONG+GOOD sell {ex}{tag}", g))
        if ex == "09:45":
            for etf in ("SPY", "QQQ"):
                print(line(f"   {etf}", g[g.etf == etf]))
            print(line("   STRONG only", g[g.tier == "STRONG"]))
            print(line("   BASIC tier", base[(base.tier == "BASIC") & (base.exit == ex)]))
            for dte, lab in ((1, "1 day to expiry"), (3, "weekend (3 days)")):
                print(line(f"   {lab}", g[g.dte == dte]))
        print(line(f"   control nights sell {ex}", c))
        a, b = g.groupby("day").ret.mean(), c.groupby("day").ret.mean()
        z = (a.mean() - b.mean()) / math.sqrt(a.var() / len(a) + b.var() / len(b))
        print(f"   signal minus control {100*(a.mean()-b.mean()):+.1f} pts, p {0.5*math.erfc(z/math.sqrt(2)):.4f}")
    g = t[(t.entry == "16:00") & (t.exit == "09:45")]
    print(line("info: entry at 16:00 quote, STRONG+GOOD", g[g.tier.isin(["STRONG", "GOOD"])]))


if __name__ == "__main__":
    main()
