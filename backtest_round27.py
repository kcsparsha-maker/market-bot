"""Round 27 (history/preregistered_round27.md): dip-buy variants, search 2009-17, confirm 2018-26 + 20 new tickers."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

from signals import _rsi2
import backtest_round26 as R26

ROOT = Path(__file__).resolve().parent
COST = 0.0002
OLD = ["SPY", "QQQ", "IWM", "DIA"] + R26.GROUPS["funds"] + R26.GROUPS["stocks"]
NEW = ["V", "MA", "UNH", "HD", "CVX", "ORCL", "CRM", "ADBE", "QCOM", "AVGO", "COST", "KO", "PFE", "CSCO", "PEP", "MRK",
       "SMH", "IBB", "EEM", "EFA"]
VARIANTS = ["V0", "V1", "V2", "V3", "V4", "V5", "V6", "V7", "V8"]


def get(tk):
    df = yf.Ticker(tk).history(start="2007-01-01", auto_adjust=True)
    df = df[df.index < "2026-12-12"]
    df.index = pd.to_datetime(df.index.date)
    return df


def sim(df, spy_ok, vix, v):
    c, h, l = df.Close, df.High, df.Low
    sma200, sma5, r2 = c.rolling(200).mean(), c.rolling(5).mean(), _rsi2(c)
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean()
    so = spy_ok.reindex(c.index).fillna(False).values
    vx = vix.reindex(c.index).ffill().values
    C, S200, S5, R2, A = c.values, sma200.values, sma5.values, r2.values, atr.values
    thr = 2 if v == "V3" else 5
    cap = 5 if v == "V7" else 10
    out, i, n = [], 0, len(c)
    while i < n - 1:
        ok = C[i] > S200[i] and R2[i] < thr
        if v in ("V4", "V8"):
            ok = ok and so[i]
        if v in ("V5", "V8"):
            ok = ok and not (vx[i] > 30)
        if not ok:
            i += 1
            continue
        j = i + 1
        while j < n - 1 and j - i < cap:
            if v == "V1":
                done = C[j] > C[j - 1]
            elif v == "V2":
                done = R2[j] > 70
            else:
                done = C[j] > S5[j]
            if v == "V6" and C[j] <= C[i] - 2.5 * A[i]:
                done = True
            if done:
                break
            j += 1
        out.append((c.index[i], float(C[j] / C[i] - 1 - COST), j - i))
        i = j + 1
    return out


def stats(rows, years):
    r = np.array([x[1] for x in rows])
    if not len(r):
        return {"n": 0}
    g, ls = r[r > 0].sum(), -r[r <= 0].sum()
    return {"n": len(r), "pf": round(float(g / ls), 3) if ls else 99, "avg": round(float(r.mean()) * 100, 3),
            "win": round(float((r > 0).mean()) * 100, 1), "worst": round(float(r.min()) * 100, 1),
            "per_wk": round(len(r) / (years * 52), 2), "days": round(float(np.mean([x[2] for x in rows])), 1)}


def main():
    spy = get("SPY")
    spy_ok = spy.Close > spy.Close.rolling(200).mean()
    vix = get("^VIX").Close
    data = {tk: get(tk) for tk in OLD + NEW}
    sets = {"search_old_2009_2017": (OLD, "2009-01-01", "2018-01-01", 9),
            "confirm_old_2018_2026": (OLD, "2018-01-01", "2026-12-12", 9),
            "confirm_new_2009_2026": (NEW, "2009-01-01", "2026-12-12", 18)}
    res = {}
    for v in VARIANTS:
        trades = {tk: sim(data[tk], spy_ok, vix, v) for tk in OLD + NEW}
        res[v] = {}
        for s, (tks, lo, hi, yrs) in sets.items():
            rows = [x for tk in tks for x in trades[tk] if pd.Timestamp(lo) <= x[0] < pd.Timestamp(hi)]
            res[v][s] = stats(rows, yrs)
        print(v, json.dumps(res[v]), flush=True)
    b = res["V0"]
    verdict = {}
    for v in VARIANTS[1:]:
        s = res[v]["search_old_2009_2017"]
        moves = s["pf"] > b["search_old_2009_2017"]["pf"] and s["avg"] > b["search_old_2009_2017"]["avg"]
        conf = all(res[v][k]["pf"] > b[k]["pf"] and res[v][k]["avg"] > b[k]["avg"] and res[v][k]["win"] >= b[k]["win"] - 3
                   for k in ("confirm_old_2018_2026", "confirm_new_2009_2026"))
        verdict[v] = {"moves_on": bool(moves), "pass": bool(moves and conf), "confirm_would_pass": bool(conf)}
    res["verdict"] = verdict
    print(json.dumps(verdict, indent=1))
    (ROOT / "history" / "round27_results.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
