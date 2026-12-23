"""Round 24 (history/preregistered_round24.md): when does the morning trend keep going?"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_round22 as R
import backtest_round23 as R23

H = Path(__file__).resolve().parent / "history"


def base(d):
    return R23.side_z(d, "T90", 0.6)


def s(cond_up, cond_dn, idx):
    return pd.Series(np.where(cond_up, 1, np.where(cond_dn, -1, 0)), index=idx)


def r1(d):
    hv = d.atr_pct >= d.atr_pct.rolling(252, min_periods=120).quantile(0.7).shift()
    return base(d).where(hv, 0)


def r2(d):
    g, z = d.gap_atr, d.z_T90
    up = (g >= 0.3) & (z >= 0.6) & (d.p_T90 > d.open)
    dn = (g <= -0.3) & (z <= -0.6) & (d.p_T90 < d.open)
    return s(up, dn, d.index)


def r3(d):
    m30 = (d.p_T30 - d.open) / d.atr
    up = (m30 >= 0.4) & (d.pos_T30 >= 0.8) & (d.p_T90 > d.p_T30)
    dn = (m30 <= -0.4) & (d.pos_T30 <= 0.2) & (d.p_T90 < d.p_T30)
    return s(up, dn, d.index)


def r4(d):
    return base(d).where(d.rng_T90 >= 0.8, 0)


def main():
    stocks = [x for x in R23.STOCKS if (R.LONG / f"{x}_5m_stock.pkl").exists()]
    mk = R.US + R.FOREIGN + stocks
    T = {m: R.days_table(m) for m in mk}
    res = {"markets": mk, "tests": {}}
    for name, fn in [("R24-1 high-vol days", r1), ("R24-2 gap-and-go", r2), ("R24-3 opening drive", r3),
                     ("R24-4 wide morning", r4)]:
        per = {m: {h: R.score(dd, fn(dd), "y_T90") for h, dd in R.halves(T[m]).items()} for m in mk}
        allm = {m: R.pool(list(per[m].values())) for m in mk}
        pooled = R.pool([per[m][h] for m in mk for h in per[m]])
        early = R.pool([per[m]["2015_2020"] for m in mk])
        late = R.pool([per[m]["2021_2026"] for m in mk])
        elig = [m for m in mk if allm[m]["n"] >= 10]
        right = sum(allm[m]["hit"] > allm[m]["exp"] for m in elig)
        res["tests"][name] = {"per": {m: {"all": allm[m], **per[m]} for m in mk}, "pooled": pooled, "early": early,
                              "late": late, "right": f"{right} of {len(elig)}", "right_frac": right / max(len(elig), 1)}
        print(name, pooled, "| early", early.get("hit"), early.get("exp"), "| late", late.get("hit"), late.get("exp"),
              f"| right {right}/{len(elig)}", flush=True)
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
        ok = (t["early"].get("p", 1) < 0.01 and t["late"].get("p", 1) < 0.01 and bh[i] and t["right_frac"] >= 0.6
              and p.get("bp", 0) > 2)
        clear = ok and p.get("hit", 0) >= 57 and p.get("bp", 0) >= 5
        t["verdict"] = {"pass": bool(ok), "clear_edge": bool(clear)}
        print(f"{n:24s} {p.get('hit')}% vs {p.get('exp')}% n={p.get('n')} p={p.get('p', 1):.5f} bp={p.get('bp')} "
              f"early p={t['early'].get('p', 1):.4f} late p={t['late'].get('p', 1):.4f} right {t['right']} PASS={ok} CLEAR={clear}")
    (H / "round24_results.json").write_text(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
