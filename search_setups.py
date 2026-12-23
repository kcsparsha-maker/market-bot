"""
Open search for higher-success setups (user asked for it, accepting luck risk).
Search ONLY on the train years (first 60%, 1994-2013). Test years (2013-2026) are sealed:
the top picks are scored there once at the end = "the backtest later".
Targets: overnight (close->next open) and day session (9:30->4:00), SPY, direction up or down.
Rules: base condition (any / selloff) AND up to 2 threshold filters on 13 features.
"""
import itertools
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_round3 as R

OUT = Path(__file__).resolve().parent / "history"
MIN_N = 80          # rule must fire at least 80 times in train (~4/yr) so it's usable
FEATS = ["r1", "r3", "r5", "rsi2", "streak", "vix", "vix_chg", "d20", "d200", "range_x"]
CAL = ["tom", "preh", "dow0", "dow1", "dow2", "dow3", "dow4"]


def wilson_lo(k, n, z=1.64):
    if n == 0:
        return 0
    p = k / n
    return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def main():
    spy, vix = R.load("SPY"), R.load("^VIX")["Close"]
    f = R.frame(spy, vix)
    cut = int(len(f) * 0.6)
    tr, te = f.iloc[:cut], f.iloc[cut:]
    sell = lambda d: (d.streak >= 3) | (d.rsi2 < 0.10) | (d.r1 <= -0.02) | (d.vix_chg >= 0.20)

    conds = []   # (name, fn) evaluated on any frame; thresholds fixed from TRAIN quantiles
    for c in FEATS:
        for q in (0.1, 0.2, 0.3, 0.5, 0.7, 0.8, 0.9):
            t = float(tr[c].quantile(q))
            conds.append((f"{c}<={t:.4g}", lambda d, c=c, t=t: d[c] <= t))
            conds.append((f"{c}>{t:.4g}", lambda d, c=c, t=t: d[c] > t))
    for c in CAL:
        conds.append((f"{c}", lambda d, c=c: d[c] == 1))
        conds.append((f"not {c}", lambda d, c=c: d[c] == 0))
    bases = [("any day", lambda d: pd.Series(True, index=d.index)), ("selloff", sell)]

    trc = {n: fn(tr).values for n, fn in conds}
    rows = []
    for tgt in ("y_on", "y_oc"):
        ytr = tr[tgt].values
        for bname, bfn in bases:
            b = bfn(tr).values
            combos = [()] + [(a,) for a in trc] + list(itertools.combinations(trc, 2))
            for combo in combos:
                m = b.copy()
                for nm in combo:
                    m &= trc[nm]
                n = int(m.sum())
                if n < MIN_N:
                    continue
                y = ytr[m]
                for side in (1, -1):
                    k = int((np.sign(y) == side).sum())
                    rows.append((tgt, bname, combo, side, n, k / n, wilson_lo(k, n), float((y * side).mean())))
    df = pd.DataFrame(rows, columns=["tgt", "base", "rule", "side", "n", "hit", "lo", "avg"])
    print("rules tried:", len(df))

    fnmap = dict(conds)
    bmap = dict(bases)
    picks = []
    for tgt in ("y_on", "y_oc"):
        top = df[df.tgt == tgt].sort_values("lo", ascending=False)
        seen = 0
        for _, r in top.iterrows():
            m = bmap[r.base](te)
            for nm in r.rule:
                m &= fnmap[nm](te)
            y = te[tgt][m]
            n = len(y)
            k = int((np.sign(y) == r.side).sum())
            base_side = float((np.sign(te[tgt]) == r.side).mean())
            picks.append({"target": "overnight" if tgt == "y_on" else "9:30-4:00", "rule": " & ".join((r.base,) + r.rule),
                          "call": "UP" if r.side > 0 else "DOWN",
                          "train_hit": round(r.hit * 100, 1), "train_n": int(r.n),
                          "train_per_week": round(r.n / len(tr) * 5, 2),
                          "test_hit": round(k / n * 100, 1) if n else None, "test_n": n,
                          "test_normal": round(base_side * 100, 1),
                          "test_avg_bp": round(float((y * r.side).mean()) * 1e4, 1) if n else None})
            seen += 1
            if seen >= 15:
                break
    (OUT / "search_results.json").write_text(json.dumps({"tried": len(df), "picks": picks}, indent=1))
    for p in picks:
        print(p)


if __name__ == "__main__":
    main()
