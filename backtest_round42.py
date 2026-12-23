"""Round 42 scoring (history/preregistered_round42.md)."""
import itertools
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from ml_walkforward import GBM

ROOT = Path(__file__).resolve().parent
d = pd.read_pickle(ROOT / "history" / "long" / "breaks.pkl")
d["f_side"] = d.side.astype(float)
F = [c for c in d.columns if c.startswith("f_")]
SP = pd.Timestamp("2022-01-01")
L, S = d[d.day < SP].reset_index(drop=True), d[d.day >= SP].reset_index(drop=True)
print("events learn", len(L), "sealed", len(S), "| base PUSH learn %.1f%% sealed %.1f%%" % (L.push.mean() * 100, S.push.mean() * 100))
print("base by type sealed:", (S.groupby(["type", "side"]).push.mean() * 100).round(1).to_dict(),
      "| STAYS sealed %.1f%%" % (S.stays.mean() * 100))


def pup(z):
    return 0.5 * math.erfc(z / math.sqrt(2))


edges = {f: sorted(set(np.nanquantile(L[f], [0.2, 0.4, 0.6, 0.8]).round(4))) for f in F}


def conds(X):
    o = {}
    for f in F:
        c = X[f].values
        for e in edges[f]:
            o[(f, ">=", e)] = c >= e
            o[(f, "<", e)] = c < e
    return o


CL, CS = conds(L), conds(S)
y = L.push.values.astype(float)
cand = []
for a, b in itertools.chain(((k, None) for k in CL), itertools.combinations(list(CL), 2)):
    if b is not None and a[0] == b[0]:
        continue
    m = CL[a] if b is None else CL[a] & CL[b]
    n = int(m.sum())
    if n < 200:
        continue
    p = y[m].mean()
    cand.append((p - 1.2816 * math.sqrt(p * (1 - p) / n), p, n, a, b))
cand.sort(key=lambda x: -x[0])
picks, seen = [], []
for lb, p, n, a, b in cand:
    m = CL[a] if b is None else CL[a] & CL[b]
    if any((m & s).sum() > 0.8 * min(m.sum(), s.sum()) for s in seen):
        continue
    seen.append(m)
    picks.append((a, b, p, n))
    if len(picks) == 10:
        break
g = GBM(200, 0.05, 3, 100, 1.0, 32).fit(L[F].values.astype(float), y)
pl = g.predict(L[F].values.astype(float))
thr = float(np.quantile(pl, 0.9))
psd = g.predict(S[F].values.astype(float))
tests = [(" & ".join(f"{k[0]}{k[1]}{k[2]:g}" for k in (a, b) if k), CS[a] if b is None else CS[a] & CS[b], p, n)
         for a, b, p, n in picks]
tests.append(("GBM top10%", psd >= thr, float(y[pl >= thr].mean()), int((pl >= thr).sum())))
base_t = S.groupby(["type", "side"]).push.mean()
weeks = (S.day.max() - S.day.min()).days / 7
res = []
for name, m, lp, ln in tests:
    G = S[m]
    if len(G) < 20:
        res.append({"rule": name, "n": len(G)})
        continue
    rate = G.push.mean()
    base = float(np.mean([base_t[(t, s)] for t, s in zip(G["type"], G.side)]))
    # day-clustered: treat each (day) as one unit
    per = G.groupby("day").push.mean()
    se = per.std(ddof=1) / math.sqrt(len(per))
    p = pup((per.mean() - base) / se) if se > 0 else 1
    spx = G[G.mkt == "SPX"].push.mean() if (G.mkt == "SPX").sum() >= 10 else float("nan")
    ndx = G[G.mkt == "NDX"].push.mean() if (G.mkt == "NDX").sum() >= 10 else float("nan")
    wk = ((G.mkt == "SPX") | (G.mkt == "NDX")).sum() / weeks
    res.append({"rule": name, "learn_rate": lp, "learn_n": ln, "n": len(G), "rate": rate, "base": base, "p": p,
                "spx": spx, "ndx": ndx, "per_week_spx_ndx": wk, "stays": G.stays.mean()})
ps = [r.get("p", 1) for r in res]
o = np.argsort(ps)
k = max([i + 1 for i, j in enumerate(o) if ps[j] <= 0.10 * (i + 1) / len(ps)], default=0)
ok = set(o[:k])
for i, r in enumerate(res):
    if "rate" not in r:
        print(r)
        continue
    r["pass"] = bool(i in ok and r["p"] < 0.01 and r["rate"] >= 0.65 and r["rate"] - r["base"] >= 0.12
                     and r["spx"] >= 0.60 and r["ndx"] >= 0.60 and r["per_week_spx_ndx"] >= 0.5)
    print(f"{r['rule'][:60]:60s} learn {r['learn_rate']*100:4.0f}% n{r['learn_n']:5d} | SEALED {r['rate']*100:4.0f}% "
          f"base {r['base']*100:3.0f}% n{r['n']:4d} SPX {r['spx']*100:3.0f}% NDX {r['ndx']*100:3.0f}% "
          f"stays {r['stays']*100:3.0f}% /wk {r['per_week_spx_ndx']:.2f} p{r['p']:.4f} | PASS={r['pass']}")
(ROOT / "history" / "round42_results.json").write_text(json.dumps(res, indent=1, default=float))
