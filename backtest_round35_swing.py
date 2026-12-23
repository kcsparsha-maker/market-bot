"""Round 35-5 (history/preregistered_round35.md): dip-buy swing options on REAL end-of-day bid/ask (ThetaData)."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

import thetadata as T
from backtest_round29 import signals, summarize

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "history" / "theta" / "eod"
rng = np.random.default_rng(35)


def strikes(sym, exp):
    f = CACHE / f"{sym}_strikes_{exp}.pkl"
    if f.exists():
        return pd.read_pickle(f)
    d = T._get("option/list/strikes", symbol=sym, expiration=exp)
    s = sorted(d["strike"].astype(float)) if len(d) else []
    f.parent.mkdir(parents=True, exist_ok=True)
    pd.to_pickle(s, f)
    return s


def eod(sym, exp, k, start, end):
    f = CACHE / f"{sym}_{exp}_{k:.2f}_{start}_{end}.pkl"
    if f.exists():
        return pd.read_pickle(f)
    d = T._get("option/history/eod", symbol=sym, expiration=exp, strike=f"{k:.3f}", right="call",
               start_date=start, end_date=end)
    if len(d):
        d["date"] = pd.to_datetime(d["created"].str.slice(0, 10))
        d = d.set_index("date")[["bid", "ask", "close"]]
    f.parent.mkdir(parents=True, exist_ok=True)
    d.to_pickle(f)
    return d


def pick_exp(exps, day):
    c = [e for e in exps if 21 <= (pd.Timestamp(e) - day).days <= 45]
    mon = [e for e in c if 15 <= pd.Timestamp(e).day <= 21 and pd.Timestamp(e).dayofweek == 4]
    return (mon or c or [None])[0]


def trade(sym, exps, raw, i, j_exit, plan):
    day = raw.index[i]
    exp = pick_exp(exps, day)
    if exp is None:
        return None
    ks = strikes(sym, exp)
    if not ks:
        return None
    S = float(raw.iloc[i])
    k1 = min(ks, key=lambda k: abs(k - S))
    k2 = min(ks, key=lambda k: abs(k - S * 1.03))
    last = raw.index[min(i + 20, len(raw) - 1)]
    a = eod(sym, exp, k1, day.strftime("%Y%m%d"), last.strftime("%Y%m%d"))
    if not len(a) or day not in a.index:
        return None
    if plan == "call":
        p0 = float(a.loc[day, "ask"])
        d1 = raw.index[j_exit]
        return float(a.loc[d1, "bid"]) / p0 - 1 if d1 in a.index and p0 > 0 else None
    b = eod(sym, exp, k2, day.strftime("%Y%m%d"), last.strftime("%Y%m%d"))
    if not len(b) or day not in b.index:
        return None
    p0 = float(a.loc[day, "ask"] - b.loc[day, "bid"])
    if p0 <= 0:
        return None
    end = j_exit if plan == "spread" else min(i + 20, len(raw) - 1)
    r = None
    for k in range(i + 1, end + 1):
        d1 = raw.index[k]
        if d1 not in a.index or d1 not in b.index:
            continue
        r = float(a.loc[d1, "bid"] - b.loc[d1, "ask"]) / p0 - 1
        if plan == "spread100" and r >= 1.0:
            break
    return r


def main():
    res = {}
    for sym in ("SPY", "QQQ"):
        adj = yf.Ticker(sym).history(start="2018-06-01", auto_adjust=True).Close
        raw = yf.Ticker(sym).history(start="2018-06-01", auto_adjust=False).Close
        for s in (adj, raw):
            s.index = pd.to_datetime(s.index.date)
        adj, raw = adj[adj.index < "2026-12-12"], raw[raw.index < "2026-12-12"]
        exps = T.expirations(sym)
        tr, above = signals(adj, 5)
        tr = [(i, j) for i, j in tr if adj.index[i] >= pd.Timestamp("2020-01-02")]
        elig = [k for k in range(len(adj) - 21) if above[k] and adj.index[k] >= pd.Timestamp("2020-01-02")]
        rand = rng.choice(elig, 60, replace=False)
        hold = int(np.median([j - i for i, j in tr]))
        res[sym] = {"signals": len(tr)}
        for plan in ("call", "spread", "spread100"):
            sig = [trade(sym, exps, raw, i, j, plan) for i, j in tr]
            rnd = [trade(sym, exps, raw, k, min(k + hold, len(raw) - 1), plan) for k in rand]
            sig = [x for x in sig if x is not None]
            rnd = [x for x in rnd if x is not None]
            s = summarize(sig) if sig else {"n": 0}
            s["random"] = summarize(rnd) if rnd else {"n": 0}
            res[sym][plan] = s
            print(sym, plan, json.dumps(s), flush=True)
    (ROOT / "history" / "round35_swing_results.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
