"""Round 63-B: same signals, stop = 3-bar extreme, target 2R."""
import numpy as np
import pandas as pd

import backtest_round63 as A


def run(m):
    D = A.days(m)
    ks = sorted(D)
    cost = A.COST.get(m, 0.0004)
    rows = []
    for j in range(21, len(ks)):
        d, p = ks[j], ks[j - 1]
        if (d - p).days > 5:
            continue
        a, pa = D[d], D[p]
        if abs(a[0, 0] / pa[-1, 3] - 1) > 0.25:
            continue
        sig, _ = A.signals(a, pa[:, 1].max(), pa[:, 2].min())
        for (s, dr), i in sig.items():
            e = a[i + 1, 0]
            stop = a[max(0, i - 2):i + 1, 2].min() if dr == 1 else a[max(0, i - 2):i + 1, 1].max()
            risk = dr * (e - stop)
            if risk <= e * 0.0002:
                continue
            tgt = e + dr * 2 * risk
            x = a[-1, 3]
            for k in range(i + 1, 78):
                hitS = a[k, 2] <= stop if dr == 1 else a[k, 1] >= stop
                hitT = a[k, 1] >= tgt if dr == 1 else a[k, 2] <= tgt
                if hitS:
                    x = stop if not (k == i + 1 and dr * (a[k, 0] - stop) < 0) else a[k, 0]
                    break
                if hitT:
                    x = tgt
                    break
            g = dr * (x / e - 1)
            rows.append({"m": m, "day": d, "s": s, "ret": g - 2 * cost, "R": g / (risk / e)})
    return pd.DataFrame(rows)


T = pd.concat([run("SPX"), run("NDX"), run("NVDA")], ignore_index=True)
T["era"] = np.where(T.day < "2022-01-01", "LEARN", "SEALED")
res = []
for s in range(7):
    x = T[T.s == s]
    _, ml, _ = A.cl(x[x.era == "LEARN"])
    n, ms, ps = A.cl(x[x.era == "SEALED"])
    S = x[x.era == "SEALED"]
    res.append((s, ml, n, ms, ps, S.R.mean(), (S.R >= 1.99).mean(), (S.R <= -0.99).mean()))
adj = A.bh([r[4] for r in res])
for (s, ml, n, ms, ps, r, tw, sl), a in zip(res, adj):
    print(f"{A.SETUPS[s]:28s} LEARN {100*ml:+.3f}% | SEALED n{n:5d} {100*ms:+.3f}% p {ps:.3f} BH {a:.3f} avg {r:+.2f}R "
          f"target hit {100*tw:.0f}% stopped {100*sl:.0f}% -> {'PASS' if ms > 0 and a < 0.05 and ml > 0 else 'fail'}")
