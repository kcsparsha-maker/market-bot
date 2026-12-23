"""Round 31 (history/preregistered_round31.md): profit targets of +80% / +100% on dip-buy options."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_round29 as R29
import portfolio_sim as PS

ROOT = Path(__file__).resolve().parent


def value_ret(name, S0, S1, v0, v1, d):
    if name == "D5":
        T0 = 30 / 365
        T1 = T0 - d * 1.4 / 365
        p0 = (R29.bs(S0, S0, T0, v0) - R29.bs(S0, S0 * 1.05, T0, v0)) * (1 + R29.COST)
        p1 = (R29.bs(S1, S0, T1, v1) - R29.bs(S1, S0 * 1.05, T1, v1)) * (1 - R29.COST)
        return float(p1 / p0 - 1)
    return float(R29.structure_ret(name, S0, S1, v0, v1, d))


def main():
    res, trades = {}, {}
    for tk, vx in (("SPY", "^VIX"), ("QQQ", "^VXN")):
        c = R29.get(tk)
        v = (R29.get(vx) / 100).reindex(c.index).ffill()
        C, V = c.values, v.values
        s5 = c.rolling(5).mean().values
        tr, _ = R29.signals(c, 5)
        for i, j in tr:
            if c.index[i] < pd.Timestamp("2009-01-01"):
                continue
            for st in ("D", "D5", "A"):
                for ex in ("BASE", "T80", "T100", "H100"):
                    tgt = {"T80": 0.8, "T100": 1.0, "H100": 1.0}.get(ex)
                    end = j if ex != "H100" else min(i + 20, len(C) - 1)
                    r, hit = None, False
                    for k in range(i + 1, end + 1):
                        val = value_ret(st, C[i], C[k], V[i], V[k], float(k - i))
                        if tgt is not None and val >= tgt:
                            r, hit = val, True
                            break
                        r = val
                    trades.setdefault(f"{st} {ex}", []).append((c.index[i], c.index[end], r, hit))
    for key, t in trades.items():
        res[key] = {}
        for h, lo, hi in R29.HALVES:
            sel = [x for x in t if pd.Timestamp(lo) <= x[0] < pd.Timestamp(hi)]
            s = R29.summarize([x[2] for x in sel])
            s["hit_target_pct"] = round(100 * np.mean([x[3] for x in sel]), 1)
            res[key][h] = s
        by = PS.yearly([(a, b, r) for a, b, r, _ in t], 0.05, 4)
        res[key]["acct_avg_year"] = round(float(np.mean(list(by.values()))), 1)
        res[key]["years_up"] = f"{sum(x > 0 for x in by.values())} of {len(by)}"
        res[key]["worst_year"] = min(by.values())
        a, b = res[key]["2009_2017"], res[key]["2018_2026"]
        print(f"{key:9s} 09-17 win{a['win']} hit{a['hit_target_pct']} avg{a['avg_pct']}% pf{a['pf']} | 18-26 win{b['win']} hit{b['hit_target_pct']} "
              f"avg{b['avg_pct']}% pf{b['pf']} | acct {res[key]['acct_avg_year']}%/yr up {res[key]['years_up']} worst {res[key]['worst_year']}", flush=True)
    (ROOT / "history" / "round31_results.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
