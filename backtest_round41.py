"""Round 41 scoring (history/preregistered_round41.md)."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
SP = pd.Timestamp("2023-07-01")
KEY = ["t", "dist", "width", "shape", "mgmt"]


def st(g):
    pdx = g.groupby("day").r.mean()
    if len(pdx) < 5:
        return {"n": len(g)}
    m = pdx.mean()
    p = 0.5 * math.erfc(m / (pdx.std(ddof=1) / math.sqrt(len(pdx))) / math.sqrt(2))
    r = g.r.values
    return {"n": len(g), "avg_pct": round(m * 100, 2), "win": round((r > 0).mean() * 100, 1),
            "pf": round(r[r > 0].sum() / max(-r[r < 0].sum(), 1e-9), 2), "p": p, "worst": round(r.min() * 100)}


S = pd.read_pickle(ROOT / "history" / "long" / "spreads_SPY.pkl")
Q = pd.read_pickle(ROOT / "history" / "long" / "spreads_QQQ.pkl")
out = {}
# R41-1
c = Q[(Q.t == "10:00") & (Q.dist == 1.0) & (Q.width == 5.0) & (Q["shape"] == "condor") & (Q.mgmt == "hold")]
h1, h2 = st(c[c.day < SP]), st(c[c.day >= SP])
out["R41-1"] = {"H1": h1, "H2": h2, "pass": all(h["avg_pct"] > 0 and h["p"] < 0.05 for h in (h1, h2))}
print("R41-1 QQQ condor:", json.dumps(out["R41-1"], default=float))
# R41-2
learn = S[S.day < SP].groupby(KEY).r.agg(["mean", "count"])
learn = learn[learn["count"] >= 150].sort_values("mean", ascending=False)
top = learn.head(5)
scores = []
for cfg, row in top.iterrows():
    m = lambda X: X[(X[KEY] == pd.Series(cfg, index=KEY)).all(axis=1)]
    a, b = st(m(S)[m(S).day >= SP]), st(m(Q)[m(Q).day >= SP])
    scores.append((cfg, row["mean"], a, b))
ps = sorted([s[2]["p"] for s in scores] + [s[3]["p"] for s in scores])
k = max([i + 1 for i, p in enumerate(ps) if p <= 0.10 * (i + 1) / len(ps)], default=0)
cut = ps[k - 1] if k else -1
for cfg, mu, a, b in scores:
    ok = all(x["avg_pct"] > 0 and x["p"] < 0.01 and x["p"] <= cut and x["pf"] > 1.2 for x in (a, b))
    print("R41-2", cfg, f"learn {mu*100:+.1f}% | SPY23-26 {a['avg_pct']:+.1f}% win{a['win']} pf{a['pf']} p{a['p']:.4f} | "
          f"QQQ23-26 {b['avg_pct']:+.1f}% win{b['win']} pf{b['pf']} p{b['p']:.4f} | PASS={ok}")
    out.setdefault("R41-2", []).append({"cfg": list(map(str, cfg)), "learn": mu, "spy_h2": a, "qqq_h2": b, "pass": ok})
# descriptive grid
for nm, X in (("SPY", S), ("QQQ", Q)):
    g = X.groupby(KEY).r.agg(["mean", "count", lambda x: (x > 0).mean()]).rename(columns={"<lambda_0>": "win"})
    g.to_csv(ROOT / "history" / f"round41_grid_{nm}.csv")
both = (S.groupby(KEY).r.mean().rename("spy") .to_frame().join(Q.groupby(KEY).r.mean().rename("qqq")))
both["min"] = both.min(axis=1)
print("\nbest by worse-of-two-funds (all years, descriptive):")
print((both.sort_values("min", ascending=False).head(12) * 100).round(1).to_string())
print("\nby shape/mgmt (10:00, 1.0x, $5):")
for nm, X in (("SPY", S), ("QQQ", Q)):
    x = X[(X.t == "10:00") & (X.dist == 1.0) & (X.width == 5.0)]
    print(nm, (x.groupby(["shape", "mgmt"]).r.mean() * 100).round(1).to_dict())
(ROOT / "history" / "round41_results.json").write_text(json.dumps(out, indent=1, default=float))
