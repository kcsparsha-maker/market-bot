"""Round 25 (history/preregistered_round25.md): exhaustion fade, relative strength, time-of-day habit."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_round22 as R
import backtest_round23 as R23

H = Path(__file__).resolve().parent / "history"


def sgn(up, dn, idx):
    return pd.Series(np.where(up, 1, np.where(dn, -1, 0)), index=idx)


def main():
    stocks = [x for x in R23.STOCKS if (R.LONG / f"{x}_5m_stock.pkl").exists()]
    idx = R.US + R.FOREIGN
    T = {m: R.days_table(m) for m in idx + stocks}
    spx_z = T["SPX"].z_T90
    tests = {
        "R25-1 exhaustion fade": (idx + stocks, "y_T150",
                                  lambda d, m: sgn((d.rng_T150 >= 1.2) & (d.pos_T150 <= 0.15),
                                                   (d.rng_T150 >= 1.2) & (d.pos_T150 >= 0.85), d.index)),
        "R25-2 relative strength": (stocks, "y_T90",
                                    lambda d, m: (lambda rel: sgn(rel >= 1.0, rel <= -1.0, d.index))(d.z_T90 - spx_z.reindex(d.index))),
        "R25-3 time-of-day habit": (idx + stocks, "y_last30",
                                    lambda d, m: (lambda a: sgn(a > 0, a < 0, d.index))(d.y_last30.rolling(20, min_periods=15).mean().shift())),
    }
    res = {"tests": {}}
    for name, (mk, ycol, fn) in tests.items():
        per = {m: {h: R.score(dd, fn(dd, m), ycol) for h, dd in R.halves(T[m]).items()} for m in mk}
        allm = {m: R.pool(list(per[m].values())) for m in mk}
        pooled = R.pool([per[m][h] for m in mk for h in per[m]])
        early = R.pool([per[m]["2015_2020"] for m in mk])
        late = R.pool([per[m]["2021_2026"] for m in mk])
        elig = [m for m in mk if allm[m].get("n", 0) >= 10]
        right = sum(allm[m]["hit"] > allm[m]["exp"] for m in elig)
        res["tests"][name] = {"per": per, "pooled": pooled, "early": early, "late": late,
                              "right": f"{right} of {len(elig)}", "right_frac": right / max(len(elig), 1)}
    names = list(res["tests"])
    ps = np.array([res["tests"][n]["pooled"].get("p", 1.0) for n in names])
    order = np.argsort(ps)
    bh = np.zeros(len(ps), bool)
    for rank, i in enumerate(order, 1):
        if ps[i] <= 0.10 * rank / len(ps):
            bh[order[:rank]] = True
    for i, n in enumerate(names):
        t = res["tests"][n]
        p, e, l = t["pooled"], t["early"], t["late"]
        ok = (p.get("p", 1) < 0.01 and e.get("p", 1) < 0.05 and l.get("p", 1) < 0.05 and bh[i]
              and t["right_frac"] >= 0.6 and p.get("bp", 0) > 2)
        clear = ok and p.get("hit", 0) >= 57 and p.get("bp", 0) >= 5
        t["verdict"] = {"pass": bool(ok), "clear_edge": bool(clear)}
        print(f"{n:26s} {p.get('hit')}% vs {p.get('exp')}% n={p.get('n')} p={p.get('p', 1):.4f} bp={p.get('bp')} | "
              f"early {e.get('hit')}/{e.get('exp')} p={e.get('p', 1):.3f} | late {l.get('hit')}/{l.get('exp')} p={l.get('p', 1):.3f} "
              f"| right {t['right']} PASS={ok} CLEAR={clear}")
    (H / "round25_results.json").write_text(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
