"""Round 35-1..4 (history/preregistered_round35.md): SPY 0DTE plans on REAL ThetaData quotes."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

import backtest_round22 as R22
import backtest_round28 as R28
from openplan import is_fomc

ROOT = Path(__file__).resolve().parent
import os
QDIR = ROOT / "history" / "theta" / os.environ.get("ODTE_SYM", "SPY")
H1_END = pd.Timestamp("2023-07-01")


def stats(x):
    x = np.asarray([v for v in x if v is not None and np.isfinite(v)], float)
    if len(x) < 5:
        return {"n": int(len(x))}
    t = x.mean() / (x.std(ddof=1) / math.sqrt(len(x)))
    g, l = x[x > 0].sum(), -x[x <= 0].sum()
    return {"n": int(len(x)), "avg_pct": round(float(x.mean()) * 100, 2), "win": round(float((x > 0).mean()) * 100, 1),
            "pf": round(float(g / l), 2) if l > 0 else 99.0, "worst_pct": round(float(x.min()) * 100, 1),
            "p_gt0": 0.5 * math.erfc(t / math.sqrt(2))}


def groups_by_date():
    d = R28.frame()
    d = d[d.sym == "SPX"]
    r = json.loads((ROOT / "history" / "round28_results.json").read_text())["1000"]
    F = R28.FEATS["1000"]
    mu, sd, c = pd.Series(r["mu"]), pd.Series(r["sd"]), r["coef"]
    pred = c["bias"] + sum(c[k] * (d[k] - mu[k]) / sd[k] for k in F)
    return pd.Series(np.searchsorted(r["cuts"], pred.values) + 1, index=d.index)


def snap(q, hhmm):
    s = q[q.timestamp.str.slice(11, 16) == hhmm]
    s = s[(s.bid > 0) & (s.ask > 0)]
    return s


def main():
    spy = yf.Ticker("SPY").history(start="2019-12-01", auto_adjust=False).Close
    spy.index = pd.to_datetime(spy.index.date)
    grp = groups_by_date()
    z = R22.days_table("SPX").z_T30
    rows = []
    for f in sorted(QDIR.glob("q_*_5m.pkl")):
        exp = f.name.split("_")[1]
        day = pd.Timestamp(exp)
        if day not in spy.index:
            continue
        q = pd.read_pickle(f)
        if not len(q):
            continue
        q["right"] = q["right"].str.upper()
        a10, a11 = snap(q, "10:00"), snap(q, "11:00")
        c10, p10 = a10[a10.right == "CALL"].set_index("strike"), a10[a10.right == "PUT"].set_index("strike")
        both = c10.index.intersection(p10.index)
        if len(both) < 5:
            continue
        mids = (c10.loc[both, "bid"] + c10.loc[both, "ask"]) / 2 - (p10.loc[both, "bid"] + p10.loc[both, "ask"]) / 2
        S = float(np.median((pd.Series(both, index=both) + mids).values))      # put-call parity spot
        K = float(min(both, key=lambda k: abs(k - S)))
        close = float(spy.loc[day])
        cb, ca, pb, pa = (float(c10.loc[K, "bid"]), float(c10.loc[K, "ask"]), float(p10.loc[K, "bid"]), float(p10.loc[K, "ask"]))
        credit = cb + pb
        pay = abs(close - K)
        row = {"day": day, "S10": S, "K": K, "close": close, "straddle_mid": (cb + ca + pb + pa) / 2,
               "sell_straddle": (credit - pay) / credit if credit > 0 else None,
               "buy_straddle": pay / (ca + pa) - 1 if ca + pa > 0 else None,
               "group": int(grp.get(day, 0)), "fed": bool(is_fomc(day.date())), "z": float(z.get(day, np.nan))}
        # iron condor
        w = row["straddle_mid"]
        ks = sorted(both)
        kc = min(ks, key=lambda k: abs(k - (K + w)))
        kp = min(ks, key=lambda k: abs(k - (K - w)))
        lc, lp = kc + 5, kp - 5
        if lc in c10.index and lp in p10.index and kc in c10.index and kp in p10.index:
            cr = float(c10.loc[kc, "bid"] + p10.loc[kp, "bid"] - c10.loc[lc, "ask"] - p10.loc[lp, "ask"])
            if 0 < cr < 5:
                payc = max(0.0, min(close - kc, 5.0)) + max(0.0, min(kp - close, 5.0))
                row["condor_on_risk"] = (cr - payc) / (5 - cr)
        # strong-morning directional 10:00 -> 11:00
        if np.isfinite(row["z"]) and abs(row["z"]) >= 0.6 and len(a11):
            side = a10[a10.right == ("CALL" if row["z"] > 0 else "PUT")].set_index("strike")
            s11 = a11[a11.right == ("CALL" if row["z"] > 0 else "PUT")].set_index("strike")
            if K in side.index and K in s11.index and float(side.loc[K, "ask"]) > 0:
                row["morning_dir"] = float(s11.loc[K, "bid"]) / float(side.loc[K, "ask"]) - 1
        rows.append(row)
    d = pd.DataFrame(rows).set_index("day")
    print("days", len(d), d.index.min().date(), d.index.max().date(), flush=True)
    res = {}
    halves = {"H1": d[d.index < H1_END], "H2": d[d.index >= H1_END]}
    for col in ("sell_straddle", "condor_on_risk"):
        res[col] = {h: stats(x[col]) for h, x in halves.items()}
        res[col]["all"] = stats(d[col])
        q, l = d[d.group.isin([1, 2])][col].dropna(), d[d.group.isin([4, 5])][col].dropna()
        t = (q.mean() - l.mean()) / math.sqrt(q.var(ddof=1) / len(q) + l.var(ddof=1) / len(l))
        res[col]["quiet"], res[col]["loud"] = stats(q), stats(l)
        res[col]["quiet_minus_loud_p"] = 0.5 * math.erfc(t / math.sqrt(2))
        res[col]["by_group"] = {g: stats(d[d.group == g][col]) for g in range(1, 6)}
        res[col]["by_year"] = {int(y): stats(d[d.index.year == y][col]) for y in sorted(set(d.index.year))}
        res[col]["pass_a"] = all(res[col][h].get("avg_pct", -1) > 0 and res[col][h].get("p_gt0", 1) < 0.05 for h in halves)
        res[col]["pass_b"] = bool(q.mean() > l.mean() and res[col]["quiet_minus_loud_p"] < 0.05)
    res["fed_buy_straddle"] = stats(d[d.fed].buy_straddle)
    res["nonfed_buy_straddle"] = stats(d[~d.fed].buy_straddle)
    res["morning_dir"] = {h: stats(x["morning_dir"]) if "morning_dir" in x else {"n": 0} for h, x in halves.items()}
    res["morning_dir"]["pass"] = all(res["morning_dir"][h].get("avg_pct", -1) > 0 and res["morning_dir"][h].get("p_gt0", 1) < 0.05 for h in halves)
    d.to_pickle(ROOT / "history" / "round35_0dte_days.pkl")
    (ROOT / "history" / "round35_0dte_results.json").write_text(json.dumps(res, indent=1, default=float))
    for k, v in res.items():
        print(k, json.dumps(v, default=float)[:900], flush=True)


if __name__ == "__main__":
    main()
