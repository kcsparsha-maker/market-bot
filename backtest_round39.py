"""Round 39 (history/preregistered_round39.md): budget dip-buy calls (ATM call ask <= $4) on 32 tickers, real EOD quotes."""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

import thetadata as T
from backtest_round29 import signals, summarize
from backtest_round35_swing import eod, pick_exp, strikes

ROOT = Path(__file__).resolve().parent
rng = np.random.default_rng(39)
H1_END = pd.Timestamp("2023-07-01")
TICKERS = [t for t in json.loads((ROOT / "history" / "dipbuy_rates.json").read_text()) if t not in ("SPY", "QQQ")]


def raw_prices(t):
    tk = yf.Ticker(t)
    h = tk.history(start="2018-06-01", auto_adjust=False)
    h.index = pd.to_datetime(h.index.date)
    h = h[h.index < "2026-12-12"]
    adj = tk.history(start="2018-06-01", auto_adjust=True).Close
    adj.index = pd.to_datetime(adj.index.date)
    adj = adj[adj.index < "2026-12-12"]
    sp = tk.splits
    sp.index = pd.to_datetime(sp.index.date)
    fac = pd.Series(1.0, index=h.index)
    for d, r in sp.items():
        if r and r > 0:
            fac[fac.index < d] *= r            # yfinance Close is split-adjusted; undo it to get the traded price
    return adj, h.Close * fac


def one(sym, exps, raw, i, j, plan):
    day = raw.index[i]
    exp = pick_exp(exps, day)
    if exp is None:
        return None
    ks = strikes(sym, exp)
    if not ks:
        return None
    S = float(raw.iloc[i])
    k = min(ks, key=lambda x: abs(x - S))
    if abs(k - S) / S > 0.05:
        return None
    last = raw.index[min(i + 20, len(raw) - 1)]
    a = eod(sym, exp, k, day.strftime("%Y%m%d"), last.strftime("%Y%m%d"))
    if not len(a) or day not in a.index:
        return None
    p0 = float(a.loc[day, "ask"])
    if not 0.05 <= p0 <= 4.0:
        return None
    end = j if plan == "a" else min(i + 20, len(raw) - 1)
    r = None
    for kk in range(i + 1, end + 1):
        d1 = raw.index[kk]
        if d1 in a.index and a.loc[d1, "ask"] > 0:
            r = float(a.loc[d1, "bid"]) / p0 - 1
            if plan == "b" and r >= 1:
                break
    return None if r is None else {"sym": sym, "day": day, "cost": p0, "r": r}


def main():
    rows, rnd = {"a": [], "b": []}, []
    for t in TICKERS:
        try:
            adj, raw = raw_prices(t)
            exps = T.expirations(t)
        except Exception as e:
            print(t, "skip", e, flush=True)
            continue
        tr, above = signals(adj, 5)
        tr = [(i, j) for i, j in tr if adj.index[i] >= pd.Timestamp("2020-01-02")]
        if not tr:
            continue
        hold = int(np.median([j - i for i, j in tr]))
        for plan in ("a", "b"):
            for i, j in tr:
                x = one(t, exps, raw, i, j, plan)
                if x:
                    rows[plan].append(x)
        elig = [k for k in range(len(adj) - 21) if above[k] and adj.index[k] >= pd.Timestamp("2020-01-02")]
        for k in rng.choice(elig, min(40, len(elig)), replace=False):
            x = one(t, exps, raw, k, min(k + hold, len(raw) - 1), "a")
            if x:
                rnd.append(x)
        print(t, "signals", len(tr), "budget trades", sum(1 for x in rows["a"] if x["sym"] == t), flush=True)
    out = {}
    for plan in ("a", "b"):
        d = pd.DataFrame(rows[plan])
        o = {"all": summarize(d.r), "H1": summarize(d.r[d.day < H1_END]), "H2": summarize(d.r[d.day >= H1_END])}
        pdays = d.groupby("day").r.mean()
        o["p_day"] = 0.5 * math.erfc((pdays.mean() / (pdays.std(ddof=1) / math.sqrt(len(pdays)))) / math.sqrt(2))
        o["avg_cost_usd"] = round(d.cost.mean() * 100)
        o["by_sym"] = d.groupby("sym").r.agg(["count", "mean"]).round(3).to_dict("index")
        out[plan] = o
        d.to_csv(ROOT / "history" / f"round39_trades_{plan}.csv", index=False)
    rd = pd.DataFrame(rnd)
    out["random"] = summarize(rd.r)
    a = out["a"]
    out["pass"] = bool(all(a[h]["avg_pct"] > 0 and a[h]["pf"] > 1.3 for h in ("H1", "H2")) and a["p_day"] < 0.05
                       and a["all"]["avg_pct"] > out["random"]["avg_pct"])
    for k in ("a", "b"):
        print(k, json.dumps({x: out[k][x] for x in ("all", "H1", "H2", "p_day", "avg_cost_usd")}), flush=True)
    print("random", json.dumps(out["random"]), "| PASS", out["pass"], flush=True)
    (ROOT / "history" / "round39_results.json").write_text(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
