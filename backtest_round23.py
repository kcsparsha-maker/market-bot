"""Round 23 (history/preregistered_round23.md): round-22 follow-ups on unseen markets."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_round22 as R

H = Path(__file__).resolve().parent / "history"
NEW = ["AMZN", "FB", "GOOGL", "AMD", "NFLX", "JPM", "BA", "XOM", "INTC", "DIS", "BAC", "WMT"]
STOCKS = R.STOCKS + NEW
for s in NEW:
    R.MARKETS[s] = R.NY
R.STOCKS[:] = STOCKS
IDX_UNSEEN = ["DOW", "RUT", "DAX", "CAC", "FTSE", "NIKKEI"]


def side_z(d, k, thr, flip=1):
    z = d[f"z_{k}"]
    return pd.Series(np.where(z >= thr, flip, np.where(z <= -thr, -flip, 0)), index=d.index)


def side_extreme(d):
    z, pos = d.z_T90, d.pos_T90
    return pd.Series(np.where((z >= 0.6) & (pos >= 0.8), 1, np.where((z <= -0.6) & (pos <= 0.2), -1, 0)), index=d.index)


def main():
    have = [s for s in STOCKS if (R.LONG / f"{s}_5m_stock.pkl").exists()]
    T = {}
    for m in IDX_UNSEEN + ["SPX", "NDX"] + have:
        T[m] = R.days_table(m)
        print(m, len(T[m]), flush=True)
    res = {"stocks_used": have, "tests": {}}

    def run(name, mkts, fn, ycol, since=None):
        per = {}
        for m in mkts:
            d = T[m] if since is None else T[m][T[m].index >= since]
            per[m] = R.score(d, fn(d), ycol)
        pooled = R.pool(list(per.values()))
        elig = [m for m in mkts if per[m]["n"] >= 10]
        right = sum(per[m]["hit"] > per[m]["exp"] for m in elig)
        res["tests"][name] = {"per": per, "pooled": pooled, "right": f"{right} of {len(elig)}",
                              "right_frac": right / max(len(elig), 1)}
        print(name, pooled, f"right {right}/{len(elig)}", flush=True)

    run("R23-1 extreme T60", IDX_UNSEEN + have, lambda d: side_z(d, "T60", 1.5), "y_T60")
    run("R23-2 extreme T150", IDX_UNSEEN + have, lambda d: side_z(d, "T150", 1.5), "y_T150")
    run("R23-3 morning ends at extreme", ["SPX", "NDX"] + IDX_UNSEEN + have, side_extreme, "y_T90")
    run("R23-4 stocks late reversal", have, lambda d: side_z(d, "L30", 0.75, flip=-1), "y_last30", since="2021-01-01")

    names = list(res["tests"])
    ps = np.array([res["tests"][n]["pooled"].get("p", 1.0) for n in names])
    order = np.argsort(ps)
    bh = np.zeros(len(ps), bool)
    for rank, i in enumerate(order, 1):
        if ps[i] <= 0.10 * rank / len(ps):
            bh[order[:rank]] = True
    for i, n in enumerate(names):
        t = res["tests"][n]
        p = t["pooled"]
        ok = p.get("p", 1) < 0.01 and bh[i] and t["right_frac"] >= 0.6 and p.get("bp", 0) > 2
        clear = ok and p.get("hit", 0) >= 57 and p.get("bp", 0) >= 5
        t["verdict"] = {"pass": bool(ok), "clear_edge": bool(clear), "bh": bool(bh[i])}
        print(f"{n:32s} {p.get('hit')}% vs {p.get('exp')}% n={p.get('n')} p={p.get('p', 1):.4f} bp={p.get('bp')} "
              f"right {t['right']} PASS={ok} CLEAR={clear}")
    # descriptive: SPX/NDX/unseen by year for R23-1 (learning only)
    (H / "round23_results.json").write_text(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
