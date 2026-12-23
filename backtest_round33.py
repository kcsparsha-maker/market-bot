"""Round 33 (history/preregistered_round33.md): calibrated-price dip-buy call-spread plans, 6 tickers."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_round29 as R29

ROOT = Path(__file__).resolve().parent
rng = np.random.default_rng(33)
TK = {"SPY": "^VIX", "QQQ": "^VXN", "AAPL": "^VXAPL", "GOOGL": "^VXGOG", "AMZN": "^VXAZN", "GS": "^VXGS"}
PLANS = ("BASE", "H100", "H50", "H20")


def spread_val(S0, S, vix, days_left, entry):
    T = max(days_left / 365, 1e-6)
    a = 0.92 * vix
    b = a - 0.0107 * 3
    v = R29.bs(S, S0, T, a) - R29.bs(S, S0 * 1.03, T, max(b, 0.05))
    return float(v * ((1 + R29.COST) * 1.04 if entry else (1 - R29.COST)))


def run_trade(C, V, S5, i, plan, j_norm):
    p0 = spread_val(C[i], C[i], V[i], 30, True)
    tgt = {"H100": 1.0, "H50": 0.5}.get(plan)
    end = j_norm if plan == "BASE" else min(i + 20, len(C) - 1)
    r = None
    for k in range(i + 1, end + 1):
        r = spread_val(C[i], C[k], V[k], 30 - (k - i) * 1.4, False) / p0 - 1
        if tgt is not None and r >= tgt:
            break
    return r


def main():
    res, pooled = {}, {p: {h: {"sig": [], "rnd": []} for h in ("early", "late")} for p in PLANS}
    for tk, vx in TK.items():
        c = R29.get(tk)
        v = (R29.get(vx) / 100).reindex(c.index).ffill()
        C, V = c.values, v.values
        S5 = c.rolling(5).mean().values
        tr, above = R29.signals(c, 5)
        start = "2009-01-01" if tk in ("SPY", "QQQ") else "2011-02-01"
        res[tk] = {}
        for plan in PLANS:
            res[tk][plan] = {}
            for h, lo, hi in (("early", start, "2018-01-01"), ("late", "2018-01-01", "2026-12-12")):
                sel = [(i, j) for i, j in tr if lo <= str(c.index[i].date()) < hi and not np.isnan(V[i])]
                elig = np.array([k for k in range(len(c) - 21) if above[k] and lo <= str(c.index[k].date()) < hi
                                 and not np.isnan(V[k])])
                sig, rnd = [], []
                for i, j in sel:
                    sig.append(run_trade(C, V, S5, i, plan, j))
                    hold = j - i
                    for k in rng.choice(elig, 40):
                        # random start uses its own normal-exit length equal to this trade's for BASE
                        rnd.append(run_trade(C, V, S5, k, plan, min(k + hold, len(C) - 1)))
                sig = [x for x in sig if x is not None]
                rnd = [x for x in rnd if x is not None]
                if not sig:
                    continue
                s = R29.summarize(sig)
                s["random_avg_pct"] = round(float(np.mean(rnd)) * 100, 2)
                res[tk][plan][h] = s
                pooled[plan][h]["sig"] += sig
                pooled[plan][h]["rnd"] += rnd
    out = {"per_ticker": res, "pooled": {}}
    for plan in PLANS:
        P = {}
        for h in ("early", "late"):
            s = R29.summarize(pooled[plan][h]["sig"])
            s["random_avg_pct"] = round(float(np.mean(pooled[plan][h]["rnd"])) * 100, 2)
            P[h] = s
        beats = sum(1 for tk in TK if all(res[tk][plan].get(h, {}).get("avg_pct", -99) > res[tk][plan].get(h, {}).get("random_avg_pct", 99)
                                          for h in ("early", "late")))
        P["tickers_beating_random_both_halves"] = beats
        P["pass"] = bool(all(P[h]["avg_pct"] > 0 and P[h]["pf"] > 1.3 and P[h]["avg_pct"] >= P[h]["random_avg_pct"] + 5
                             for h in ("early", "late")) and beats >= 4)
        out["pooled"][plan] = P
        e, l = P["early"], P["late"]
        print(f"{plan:5s} early n{e['n']} win{e['win']} avg{e['avg_pct']}% pf{e['pf']} rnd{e['random_avg_pct']} | late n{l['n']} win{l['win']} "
              f"avg{l['avg_pct']}% pf{l['pf']} rnd{l['random_avg_pct']} | tickers {beats}/6 | PASS={P['pass']}", flush=True)
    for tk in TK:
        print(tk, {p: (res[tk][p].get("late", {}).get("avg_pct"), res[tk][p].get("late", {}).get("random_avg_pct")) for p in PLANS})
    (ROOT / "history" / "round33_results.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
