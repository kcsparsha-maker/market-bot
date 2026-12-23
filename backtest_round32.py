"""Round 32 (history/preregistered_round32.md): 0DTE read vs VIX1D; real PutWrite index after our signals."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

import backtest_round22 as R
import backtest_round28 as R28
from signals import _rsi2

ROOT = Path(__file__).resolve().parent


def yd(tk, col="Close"):
    d = yf.Ticker(tk).history(start="1995-01-01", auto_adjust=False)
    d = d[d.index < "2026-12-12"]
    d.index = pd.to_datetime(d.index.date)
    return d[col]


def tstat(a, b):
    a, b = np.asarray(a), np.asarray(b)
    t = (a.mean() - b.mean()) / math.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    return float(t), 0.5 * math.erfc(t / math.sqrt(2))


def part_a():
    d = R28.frame()
    d = d[d.sym == "SPX"]
    r = json.loads((ROOT / "history" / "round28_results.json").read_text())["1000"]
    F = R28.FEATS["1000"]
    mu, sd, c = pd.Series(r["mu"]), pd.Series(r["sd"]), r["coef"]
    pred = c["bias"] + sum(c[k] * (d[k] - mu[k]) / sd[k] for k in F)
    d["group"] = np.searchsorted(r["cuts"], pred.values) + 1
    v1 = yd("^VIX1D", "Open").reindex(d.index)
    d = d.assign(v1=v1).dropna(subset=["v1"])
    d = d[d.v1 > 0]
    im1 = d.open * d.v1 / 100 / math.sqrt(252) * math.sqrt(6 / 6.5)
    pnl = 0.8 - (d.close - d.p_T30).abs() / im1
    d["pnl"] = pnl
    out = {"days": len(d), "from": str(d.index.min().date()), "all_days_seller_pnl": round(float(pnl.mean()), 3),
           "groups": {}}
    for g in range(1, 6):
        m = d.group == g
        out["groups"][g] = {"n": int(m.sum()), "seller_pnl_im": round(float(pnl[m].mean()), 3),
                            "seller_win_pct": round(float((pnl[m] > 0).mean()) * 100, 1),
                            "move_vs_im": round(float(((d.close - d.p_T30).abs() / im1)[m].mean()), 3)}
    q, l = pnl[d.group <= 2], pnl[d.group >= 4]
    t, p = tstat(q, l)
    out["quiet_minus_loud"] = {"quiet": round(float(q.mean()), 3), "loud": round(float(l.mean()), 3), "t": round(t, 2), "p": p}
    out["by_year"] = {int(y): {"quiet": round(float(pnl[(d.index.year == y) & (d.group <= 2)].mean()), 3),
                               "loud": round(float(pnl[(d.index.year == y) & (d.group >= 4)].mean()), 3),
                               "all": round(float(pnl[d.index.year == y].mean()), 3)} for y in sorted(set(d.index.year))}
    out["pass"] = bool(q.mean() > 0 and l.mean() < q.mean() and p < 0.01)
    return out


def part_b():
    put, spy, vix, v3 = yd("^PUT"), yd("SPY"), yd("^VIX"), yd("^VIX3M")
    spy_adj = yf.Ticker("SPY").history(start="1995-01-01", auto_adjust=True).Close
    spy_adj.index = pd.to_datetime(spy_adj.index.date)
    idx = put.index.intersection(spy_adj.index)
    put, spy_adj = put.reindex(idx), spy_adj.reindex(idx)
    s200 = spy_adj.rolling(200).mean()
    sig = {"dipbuy": (spy_adj > s200) & (_rsi2(spy_adj) < 5),
           "vix25": vix.reindex(idx) >= 25,
           "panic": (vix.reindex(idx) > v3.reindex(idx))}
    res = {}
    halves = (("1996_2010", "1996-01-01", "2011-01-01"), ("2011_2026", "2011-01-01", "2026-12-12"))
    for h in (10, 20):
        fwd_put = put.shift(-h) / put - 1
        fwd_spy = spy_adj.shift(-h) / spy_adj - 1
        for name, s in sig.items():
            key = f"{name} {h}d"
            res[key] = {}
            allp = []
            for hn, lo, hi in halves:
                m = (idx >= lo) & (idx < hi)
                days = [x for x in idx[m & s.fillna(False).values & fwd_put.notna().values]]
                thin, last = [], None
                for x in days:
                    if last is None or (idx.get_loc(x) - idx.get_loc(last)) >= h:
                        thin.append(x)
                        last = x
                if len(thin) < 5:
                    res[key][hn] = {"n": len(thin)}
                    continue
                a = fwd_put.reindex(thin)
                base = fwd_put[m].dropna()
                t, p = tstat(a, base)
                allp.append((a, base))
                res[key][hn] = {"n": len(thin), "put_pct": round(float(a.mean()) * 100, 2),
                                "base_put_pct": round(float(base.mean()) * 100, 2),
                                "put_win_pct": round(float((a > 0).mean()) * 100, 1),
                                "spy_pct": round(float(fwd_spy.reindex(thin).mean()) * 100, 2), "p": round(p, 4)}
            if len(allp) == 2:
                A = pd.concat([x[0] for x in allp])
                B = pd.concat([x[1] for x in allp])
                t, p = tstat(A, B)
                ok = all(res[key][hn]["put_pct"] > res[key][hn]["base_put_pct"] for hn, _, _ in halves) and p < 0.05
                res[key]["pooled_p"] = round(p, 4)
                res[key]["pass"] = bool(ok)
    return res


def main():
    a = part_a()
    print("R32-A", json.dumps(a, indent=1, default=float), flush=True)
    b = part_b()
    for k, v in b.items():
        print("R32-B", k, json.dumps(v), flush=True)
    (ROOT / "history" / "round32_results.json").write_text(json.dumps({"A": a, "B": b}, indent=1, default=float))


if __name__ == "__main__":
    main()
