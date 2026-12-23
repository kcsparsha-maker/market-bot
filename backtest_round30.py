"""Round 30 (history/preregistered_round30.md): OTM calls and the ITM-on-STRONG mix."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_round29 as R29
import portfolio_sim as PS

ROOT = Path(__file__).resolve().parent
rng = np.random.default_rng(30)


def call_ret(S0, S1, v0, v1, days, kmult, dte):
    T0 = dte / 365
    T1 = np.maximum(T0 - days * 1.4 / 365, 0)
    K = S0 * kmult
    p0 = R29.bs(S0, K, T0, v0) * (1 + R29.COST)
    p1 = np.where(T1 <= 0, np.maximum(S1 - K, 0), R29.bs(S1, K, np.maximum(T1, 1e-6), v1)) * (1 - R29.COST)
    return p1 / p0 - 1


SPEC = {"O2": (1.02, 30), "O5": (1.05, 30), "O2s": (1.02, 14), "ITM": (0.95, 30)}


def main():
    rows = {k: [] for k in ("O2", "O5", "O2s", "MIX")}
    base = {k: [] for k in rows}
    for tk, vx in (("SPY", "^VIX"), ("QQQ", "^VXN")):
        c = R29.get(tk)
        v = (R29.get(vx) / 100).reindex(c.index).ffill()
        C, V, r2 = c.values, v.values, R29._rsi2(c).values
        tr, above = R29.signals(c, 5)
        elig = np.array([k for k in range(len(c)) if above[k] and c.index[k] >= pd.Timestamp("2009-01-01")])
        for i, j in tr:
            if c.index[i] < pd.Timestamp("2009-01-01"):
                continue
            h = float(j - i)
            for k in rows:
                spec = SPEC["ITM"] if (k == "MIX" and r2[i] < 2) else SPEC["O2"] if k == "MIX" else SPEC[k]
                r = float(call_ret(C[i], C[j], V[i], V[j], h, *spec))
                rows[k].append((c.index[i], c.index[j], r))
                st = rng.choice(elig, 200)
                st = st[st + int(h) < len(c)]
                base[k].append((c.index[i], float(call_ret(C[st], C[st + int(h)], V[st], V[st + int(h)], h, *spec).mean())))
    res = {}
    for k, t in rows.items():
        res[k] = {}
        for hname, lo, hi in R29.HALVES:
            sel = [x[2] for x in t if pd.Timestamp(lo) <= x[0] < pd.Timestamp(hi)]
            b = [x[1] for x in base[k] if pd.Timestamp(lo) <= x[0] < pd.Timestamp(hi)]
            s = R29.summarize(sel)
            s["random_avg_pct"] = round(float(np.mean(b)) * 100, 2)
            res[k][hname] = s
        res[k]["pass"] = all(res[k][h]["avg_pct"] > 0 and res[k][h]["pf"] > 1.3 and res[k][h]["avg_pct"] > res[k][h]["random_avg_pct"]
                             for h, _, _ in R29.HALVES)
        by = PS.yearly(t, 0.05, 4)
        res[k]["account_5pct"] = {"avg_year": round(float(np.mean(list(by.values()))), 1), "worst_year": min(by.values()),
                                  "best_year": max(by.values()), "years_up": f"{sum(v > 0 for v in by.values())} of {len(by)}",
                                  "by_year": by}
        a, b2 = res[k]["2009_2017"], res[k]["2018_2026"]
        print(f"{k:4s} 09-17 win{a['win']} avg{a['avg_pct']}% pf{a['pf']} rnd{a['random_avg_pct']} | 18-26 win{b2['win']} avg{b2['avg_pct']}% "
              f"pf{b2['pf']} rnd{b2['random_avg_pct']} | PASS={res[k]['pass']} | acct {res[k]['account_5pct']['avg_year']}%/yr "
              f"worst {res[k]['account_5pct']['worst_year']} up {res[k]['account_5pct']['years_up']}", flush=True)
    (ROOT / "history" / "round30_results.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
