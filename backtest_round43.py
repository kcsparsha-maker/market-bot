"""Round 43 test A (history/preregistered_round43.md): do volume/VWAP/profile/round-number features add to round 42?"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from ml_walkforward import GBM

ROOT = Path(__file__).resolve().parent
d = pd.read_pickle(ROOT / "history" / "long" / "breaks_v.pkl")
d["f_side"] = d.side.astype(float)
F0 = [c for c in d.columns if c.startswith("f_")]
V = [c for c in d.columns if c.startswith("v_")]
SP = pd.Timestamp("2022-01-01")
L, S = d[d.day < SP].reset_index(drop=True), d[d.day >= SP].reset_index(drop=True)
print("learn-years push rate by fifth of each new feature:")
for f in V:
    x = L[f]
    if x.nunique() <= 2:
        print(f"  {f:16s}", (L.groupby(x).push.mean() * 100).round(1).to_dict())
    else:
        q = pd.qcut(x.rank(method="first"), 5, labels=False)
        print(f"  {f:16s}", [round(L.push[q == k].mean() * 100, 1) for k in range(5)])
sel = {}
for nm, FF in (("old", F0), ("new", F0 + V)):
    g = GBM(200, 0.05, 3, 100, 1.0, 32).fit(L[FF].values.astype(float), L.push.values.astype(float))
    thr = np.quantile(g.predict(L[FF].values.astype(float)), 0.9)
    sel[nm] = g.predict(S[FF].values.astype(float)) >= thr
out = {}
for nm in ("old", "new"):
    m = sel[nm]
    out[nm] = {"all": S.push[m].mean(), "n": int(m.sum()), "SPX": S.push[m & (S.mkt == "SPX")].mean(),
               "NDX": S.push[m & (S.mkt == "NDX")].mean()}
    print(nm, {k: (round(v * 100, 1) if isinstance(v, float) else v) for k, v in out[nm].items()})
rng = np.random.default_rng(43)
days = S.day.unique()
idx = {dd: np.where(S.day.values == dd)[0] for dd in days}
diffs = []
for _ in range(2000):
    pick = np.concatenate([idx[x] for x in rng.choice(days, len(days))])
    a, b = sel["new"][pick], sel["old"][pick]
    y = S.push.values[pick]
    diffs.append(y[a].mean() - y[b].mean())
share = float((np.array(diffs) > 0).mean())
imp = out["new"]["all"] - out["old"]["all"]
ok = bool(imp >= 0.03 and out["new"]["SPX"] - out["old"]["SPX"] > 0 and out["new"]["NDX"] - out["old"]["NDX"] > 0 and share >= 0.95)
print(f"improvement {imp*100:+.1f} pts | bootstrap share>0 {share:.3f} | PASS A = {ok}")
(ROOT / "history" / "round43_results.json").write_text(json.dumps({"A": out, "share": share, "pass": ok}, default=float, indent=1))
