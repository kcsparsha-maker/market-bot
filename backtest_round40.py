"""Round 37 (history/preregistered_round37.md): learn what makes 0DTE long winners on 2020-2023H1, score once on sealed
2023H2-2026. p-values are day-clustered (all trades of one day averaged first) because same-day trades move together."""
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from ml_walkforward import GBM

ROOT = Path(__file__).resolve().parent
SPLIT = pd.Timestamp("2023-07-01")
TARGET = sys.argv[1] if len(sys.argv) > 1 else "X1"
LEARN = sys.argv[2] if len(sys.argv) > 2 else "SPY"
TEST = "QQQ" if LEARN == "SPY" else "SPY"
L = pd.read_pickle(ROOT / "history" / "long" / f"odte_trades_{LEARN}.pkl").reset_index(drop=True)
S = pd.read_pickle(ROOT / "history" / "long" / f"odte_trades_{TEST}.pkl").reset_index(drop=True)
for _x in (L, S):
    _x["f_side"] = _x.side.astype(float)
F = [c for c in L.columns if c.startswith("f_")]


def pnorm_up(t):
    return 0.5 * math.erfc(t / math.sqrt(2))


def day_stats(g, col=TARGET):
    per_day = g.groupby("day")[col].mean()
    n = len(per_day)
    m = per_day.mean()
    se = per_day.std(ddof=1) / math.sqrt(n) if n > 1 else np.inf
    r = g[col].values
    pf = r[r > 0].sum() / max(-r[r < 0].sum(), 1e-9)
    return {"trades": len(g), "days": n, "avg_pct": round(m * 100, 2), "win": round(float((r > 0).mean()) * 100, 1),
            "pf": round(float(pf), 2), "p": pnorm_up(m / se) if se > 0 else 1.0,
            "X2_avg": round(float(g.X2.mean()) * 100, 2), "X3_avg": round(float(g.X3.mean()) * 100, 2),
            "per_week": round(len(g) / ((g.day.max() - g.day.min()).days / 7 + 1), 2)}


def conds(frame, edges):
    out = {}
    for f in F:
        col = frame[f].values
        for k, e in enumerate(edges[f]):
            out[(f, ">=", e)] = col >= e
            out[(f, "<", e)] = col < e
    return out


def main():
    edges = {f: sorted(set(np.nanquantile(L[f], [0.2, 0.4, 0.6, 0.8]).round(4))) for f in F}
    CL, CS = conds(L, edges), conds(S, edges)
    keys = list(CL)
    y = L[TARGET].values
    cand = []
    for a, b in itertools.chain(((k, None) for k in keys), itertools.combinations(keys, 2)):
        if b is not None and a[0] == b[0]:
            continue
        m = CL[a] if b is None else CL[a] & CL[b]
        n = int(m.sum())
        if n < 150:
            continue
        r = y[m]
        lb = r.mean() - 1.2816 * r.std(ddof=1) / math.sqrt(n)
        cand.append((lb, r.mean(), n, a, b))
    cand.sort(key=lambda x: -x[0])
    picks, seen = [], []
    for lb, mu, n, a, b in cand:
        m = CL[a] if b is None else CL[a] & CL[b]
        if any((m & s).sum() > 0.8 * min(m.sum(), s.sum()) for s in seen):     # skip near-duplicate rules
            continue
        seen.append(m)
        picks.append((a, b, lb, mu, n))
        if len(picks) == 10:
            break
    # GBM
    gbm = GBM(200, 0.05, 3, 100, 1.0, 32).fit(L[F].values.astype(float), (L[TARGET].values > 0).astype(float))
    pl = gbm.predict(L[F].values.astype(float))
    thr = float(np.quantile(pl, 0.9))
    ps = gbm.predict(S[F].values.astype(float))
    # baselines: unfiltered same side+time average in sealed years
    base = S.groupby(["side", "t"])[TARGET].mean()
    tests = []
    for a, b, lb, mu, n in picks:
        m = CS[a] if b is None else CS[a] & CS[b]
        name = " & ".join(f"{k[0]}{k[1]}{k[2]:g}" for k in (a, b) if k)
        tests.append((name, S[m], {"learn_avg_pct": round(mu * 100, 2), "learn_n": n}))
    tests.append(("GBM top10%", S[ps >= thr], {"learn_avg_pct": round(float(L[TARGET][pl >= thr].mean()) * 100, 2),
                                               "learn_n": int((pl >= thr).sum())}))
    res = []
    for name, g, info in tests:
        if len(g) < 5:
            res.append({"rule": name, **info, "sealed": None})
            continue
        st = day_stats(g)
        exp_base = float(np.mean([base[(s, t)] for s, t in zip(g.side, g.t)])) * 100
        res.append({"rule": name, **info, "sealed": st, "base_pct": round(exp_base, 2)})
    ps_ = [r["sealed"]["p"] if r["sealed"] else 1.0 for r in res]
    order = np.argsort(ps_)
    m_ = len(ps_)
    bh = [False] * m_
    for rank, i in enumerate(order, 1):
        if ps_[i] <= 0.10 * rank / m_:
            for j in order[:rank]:
                bh[j] = True
    for r, ok in zip(res, bh):
        s = r["sealed"]
        r["pass"] = bool(s and ok and s["p"] < 0.01 and s["avg_pct"] > 5 and s["pf"] > 1.3 and s["per_week"] >= 0.5
                         and s["avg_pct"] > r["base_pct"])
        if s:
            print(f"{LEARN}->{TEST} {TARGET} {r['rule'][:55]:55s} learn {r['learn_avg_pct']:+6.1f}% n{r['learn_n']:5d} | SEALED {s['avg_pct']:+6.1f}% "
                  f"win{s['win']:5.1f} pf{s['pf']:.2f} n{s['trades']} p{s['p']:.3f} base{r['base_pct']:+.1f} "
                  f"X2{s['X2_avg']:+.1f} X3{s['X3_avg']:+.1f} | PASS={r['pass']}", flush=True)
    imp = {}
    (ROOT / "history" / f"round40_{LEARN}_{TARGET}.json").write_text(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
