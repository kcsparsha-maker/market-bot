"""Round 38 (history/preregistered_round38.md): round-37 lessons scored on unseen QQQ 0DTE; Fed 13:55 straddle."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
LONG = ROOT / "history" / "long"


def pnorm_up(t):
    return 0.5 * math.erfc(t / math.sqrt(2))


def stats(g, col):
    per_day = g.groupby("day")[col].mean()
    n = len(per_day)
    m = float(per_day.mean())
    se = float(per_day.std(ddof=1) / math.sqrt(n)) if n > 1 else float("inf")
    r = g[col].values
    pf = r[r > 0].sum() / max(-r[r < 0].sum(), 1e-9)
    return {"trades": len(g), "days": n, "avg_pct": round(m * 100, 2), "win": round(float((r > 0).mean()) * 100, 1),
            "pf": round(float(pf), 2), "p": round(pnorm_up(m / se), 4) if se > 0 else 1.0,
            "per_week": round(len(g) / ((g.day.max() - g.day.min()).days / 7 + 1), 2) if len(g) else 0}


def main():
    q = pd.read_pickle(LONG / "odte_trades_QQQ.pkl")
    trend = (q.f_z >= 0.45) & (q.f_pos >= 0.84)
    tests = [("H1 trend-aligned, -20% stop, hold", q[trend], "X1"),
             ("H2 trend-aligned, -20% stop, +100% target", q[trend], "X2"),
             ("H3 trend-aligned, -20%/+50%/2h", q[trend], "X4"),
             ("H4 any entry, -20%/+50%/2h", q, "X4")]
    out = []
    for name, g, col in tests:
        s = stats(g, col)
        base = q.groupby(["side", "t"])[col].mean()
        s["base_pct"] = round(float(np.mean([base[(a, b)] for a, b in zip(g.side, g.t)])) * 100, 2)
        out.append({"test": name, **s})
    ps = [o["p"] for o in out]
    order = np.argsort(ps)
    bh = [False] * len(ps)
    for rank, i in enumerate(order, 1):
        if ps[i] <= 0.10 * rank / 5:
            for j in order[:rank]:
                bh[j] = True
    for o, ok in zip(out, bh):
        o["pass"] = bool(ok and o["p"] < 0.01 and o["avg_pct"] > 5 and o["pf"] > 1.3 and o["avg_pct"] > o["base_pct"])
        print(f"{o['test']:44s} n{o['trades']:5d} win{o['win']:5.1f} avg{o['avg_pct']:+6.1f}% pf{o['pf']:.2f} "
              f"p{o['p']:.3f} base{o['base_pct']:+.1f} | PASS={o['pass']}", flush=True)
    fed = pd.concat([pd.read_pickle(LONG / f"odte_fed_{s}.pkl") for s in ("SPY", "QQQ")])
    hs = {}
    for c in [c for c in fed.columns if c.startswith("r_")]:
        r = fed[c].values
        t = r.mean() / (r.std(ddof=1) / math.sqrt(len(r)))
        hs[c] = {"n": len(r), "avg_pct": round(r.mean() * 100, 1), "win": round((r > 0).mean() * 100, 1), "p": round(pnorm_up(t), 3)}
    h5 = hs["r_14:30"]
    h5["pass"] = bool(h5["avg_pct"] > 0 and h5["p"] < 0.05)
    print("H5 Fed straddle 13:55 ->", json.dumps(hs), "| PASS(14:30)=", h5["pass"], flush=True)
    print("  by symbol 14:30:", fed.groupby("sym")["r_14:30"].agg(["count", "mean"]).round(3).to_dict(), flush=True)
    print("  avg straddle cost $", round(fed.cost.mean(), 2), flush=True)
    (ROOT / "history" / "round38_results.json").write_text(json.dumps({"qqq": out, "fed": hs}, indent=1))
    # descriptive: did round 37's "winners are trend-aligned" pattern still describe SPY winners in 2023-26?
    sp = pd.read_pickle(LONG / "odte_trades_SPY.pkl")
    for lab, g in (("SPY 2020-23", sp[sp.day < "2023-07-01"]), ("SPY 2023-26", sp[sp.day >= "2023-07-01"]), ("QQQ all", q)):
        w = g.X1 > 0
        row = []
        for f in ("f_z", "f_pos", "f_orb"):
            a, b = g.loc[w, f], g.loc[~w, f]
            row.append(f"{f} t={(a.mean() - b.mean()) / math.sqrt(a.var() / len(a) + b.var() / len(b)):.1f}")
        print("winners vs losers", lab, "|", ", ".join(row), f"| win {w.mean() * 100:.1f}% avg {g.X1.mean() * 100:+.1f}%")


if __name__ == "__main__":
    main()
