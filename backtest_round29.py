"""Round 29 (history/preregistered_round29.md): dip-buy signals with Black-Scholes-priced swing options."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

from signals import _rsi2

ROOT = Path(__file__).resolve().parent
R, COST = 0.03, 0.015
rng = np.random.default_rng(29)
HALVES = (("2009_2017", "2009-01-01", "2018-01-01"), ("2018_2026", "2018-01-01", "2026-12-12"))


def ncdf(x):
    return 0.5 * (1 + np.vectorize(math.erf)(np.asarray(x) / math.sqrt(2)))


def bs(S, K, T, v, call=True):
    S, K, T, v = map(np.asarray, (S, K, T, v))
    T = np.maximum(T, 1e-6)
    d1 = (np.log(S / K) + (R + v * v / 2) * T) / (v * np.sqrt(T))
    d2 = d1 - v * np.sqrt(T)
    if call:
        return S * ncdf(d1) - K * np.exp(-R * T) * ncdf(d2)
    return K * np.exp(-R * T) * ncdf(-d2) - S * ncdf(-d1)


def get(tk):
    d = yf.Ticker(tk).history(start="2007-01-01", auto_adjust=False)
    d = d[d.index < "2026-12-12"]
    d.index = pd.to_datetime(d.index.date)
    return d.Close


def structure_ret(name, S0, S1, v0, v1, days):
    """Return per trade for arrays of entries. days = trading days held."""
    t = days / 252
    if name == "S":
        return S1 / S0 - 1 - 0.0002
    if name in ("A", "B", "C"):
        T0 = 7 / 365 if name == "C" else 30 / 365
        K = S0 * (0.95 if name == "B" else 1.0)
        p0 = bs(S0, K, T0, v0) * (1 + COST)
        p1 = bs(S1, K, np.maximum(T0 - days * 1.4 / 365, 0), v1) * (1 - COST)
        if name == "C":
            p1 = np.where(T0 - days * 1.4 / 365 <= 0, np.maximum(S1 - K, 0) * (1 - COST), p1)
        return p1 / p0 - 1
    if name == "D":
        T0 = 30 / 365
        T1 = T0 - days * 1.4 / 365
        p0 = (bs(S0, S0, T0, v0) - bs(S0, S0 * 1.03, T0, v0)) * (1 + COST)
        p1 = (bs(S1, S0, T1, v1) - bs(S1, S0 * 1.03, T1, v1)) * (1 - COST)
        return p1 / p0 - 1
    if name == "E":
        T0 = 30 / 365
        K = S0 * 0.95
        c0 = bs(S0, K, T0, v0, call=False) * (1 - COST)
        c1 = bs(S1, K, T0 - days * 1.4 / 365, v1, call=False) * (1 + COST)
        return (c0 - c1) / K
    raise ValueError(name)


def signals(c, thr):
    s200, s5, r2 = c.rolling(200).mean(), c.rolling(5).mean(), _rsi2(c)
    C, S200, S5, R2 = c.values, s200.values, s5.values, r2.values
    out, i, n = [], 0, len(c)
    while i < n - 1:
        if C[i] > S200[i] and R2[i] < thr:
            j = i + 1
            while j < n - 1 and j - i < 10 and not C[j] > S5[j]:
                j += 1
            out.append((i, j))
            i = j + 1
        else:
            i += 1
    return out, (c > s200).values


def summarize(r):
    r = np.asarray(r)
    g, l = r[r > 0].sum(), -r[r <= 0].sum()
    return {"n": int(len(r)), "win": round(float((r > 0).mean()) * 100, 1), "avg_pct": round(float(r.mean()) * 100, 2),
            "pf": round(float(g / l), 2) if l > 0 else 99.0, "worst_pct": round(float(r.min()) * 100, 1),
            "per_1000": round(float(r.mean()) * 1000, 1)}


def main():
    res = {}
    for tk, vx in (("SPY", "^VIX"), ("QQQ", "^VXN")):
        c = get(tk)
        v = (get(vx) / 100).reindex(c.index).ffill()
        C, V = c.values, v.values
        for tier, thr in (("normal", 5), ("STRONG", 2)):
            tr, above = signals(c, thr)
            for name in ("S", "A", "B", "C", "D", "E"):
                key = f"{tk} {tier} {name}"
                res[key] = {}
                for h, lo, hi in HALVES:
                    sel = [(i, j) for i, j in tr if lo <= str(c.index[i].date()) < hi]
                    if not sel:
                        continue
                    I = np.array([i for i, _ in sel]); J = np.array([j for _, j in sel])
                    rr = structure_ret(name, C[I], C[J], V[I], V[J], (J - I).astype(float))
                    # random baseline
                    elig = np.array([k for k in range(len(c)) if above[k] and lo <= str(c.index[k].date()) < hi])
                    br = []
                    for i, j in sel:
                        st = rng.choice(elig, 200)
                        st = st[st + (j - i) < len(c)]
                        br.append(structure_ret(name, C[st], C[st + (j - i)], V[st], V[st + (j - i)],
                                                np.full(len(st), float(j - i))).mean())
                    s = summarize(rr)
                    s["random_avg_pct"] = round(float(np.mean(br)) * 100, 2)
                    res[key][h] = s
                ok = all(res[key][h]["avg_pct"] > 0 and res[key][h]["pf"] > 1.3 and
                         res[key][h]["avg_pct"] > res[key][h]["random_avg_pct"] for h in res[key])
                res[key]["pass"] = bool(ok and len(res[key]) == 2)
                a, b = res[key].get("2009_2017", {}), res[key].get("2018_2026", {})
                print(f"{key:18s} 09-17: n{a.get('n')} win{a.get('win')} avg{a.get('avg_pct')}% pf{a.get('pf')} worst{a.get('worst_pct')} rnd{a.get('random_avg_pct')} | "
                      f"18-26: n{b.get('n')} win{b.get('win')} avg{b.get('avg_pct')}% pf{b.get('pf')} worst{b.get('worst_pct')} rnd{b.get('random_avg_pct')} | PASS={res[key]['pass']}", flush=True)
    (ROOT / "history" / "round29_results.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
