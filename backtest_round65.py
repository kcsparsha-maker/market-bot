"""Round 65: $300 dip-buy call spreads on 34 tickers, real EOD quotes. history/preregistered_round65.md"""
import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

import thetadata as T
from backtest_round35_swing import strikes, eod, pick_exp
from signals import _rsi2

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "history" / "long" / "r65_trades.pkl"
TICK = list(json.loads((ROOT / "history" / "dipbuy_rates.json").read_text()))
FEE = 0.06 / 100   # per spread per side, in $ per share
rng = np.random.default_rng(65)


def prices(sym):
    a = yf.Ticker(sym).history(start="2019-01-01", end="2026-12-12", auto_adjust=True)
    r = yf.Ticker(sym).history(start="2019-01-01", end="2026-12-12", auto_adjust=False).Close
    a.index = pd.to_datetime(a.index.date); r.index = pd.to_datetime(r.index.date)
    return a.Close, r


def one(sym, exps, adj, raw, i, j_exit):
    day = adj.index[i]
    exp = pick_exp(exps, day)
    if exp is None:
        return None
    ks = strikes(sym, exp)
    if not ks:
        return None
    S = float(raw.iloc[i])
    k1 = min(ks, key=lambda k: abs(k - S))
    above = [k for k in ks if k > k1]
    if not above:
        return None
    tgt = min(above, key=lambda k: abs(k - (k1 + 0.015 * S)))
    cands = [k for k in above if k <= tgt][::-1]
    s0, s1 = day.strftime("%Y%m%d"), min(pd.Timestamp(exp), pd.Timestamp("2026-12-11")).strftime("%Y%m%d")
    a = eod(sym, exp, k1, s0, s1)
    if not len(a) or day not in a.index or a.loc[day, "ask"] <= 0:
        return None
    for k2 in cands[:6]:
        b = eod(sym, exp, k2, s0, s1)
        if not len(b) or day not in b.index:
            continue
        debit = float(a.loc[day, "ask"] - b.loc[day, "bid"]) + FEE
        if 0 < debit <= 3.00:
            break
    else:
        return None
    w = k2 - k1
    dates = [d for d in adj.index[i + 1:] if d in a.index and d in b.index and d <= pd.Timestamp(exp)]
    if not dates:
        return None
    nat = {d: float(a.loc[d, "bid"] - b.loc[d, "ask"]) - FEE for d in dates}
    mid = {d: float((a.loc[d, "bid"] + a.loc[d, "ask"]) / 2 - (b.loc[d, "bid"] + b.loc[d, "ask"]) / 2) - FEE for d in dates}
    dx = adj.index[min(j_exit, len(adj) - 1)]
    d1 = next((d for d in dates if d >= dx), dates[-1])
    stop = dates[-3] if len(dates) >= 3 else dates[-1]
    d3 = next((d for d in dates if d <= stop and nat[d] >= 0.8 * w), stop)
    return {"sym": sym, "day": day, "exp": exp, "k1": k1, "w": w, "debit": debit,
            "x1": nat[d1] / debit - 1, "x2": mid[d1] / debit - 1, "x3": nat[d3] / debit - 1,
            "days1": (d1 - day).days, "days3": (d3 - day).days, "d1": d1, "d3": d3}


def safe(*a):
    try:
        return one(*a)
    except Exception as e:
        print("  error", a[0], e, flush=True)
        return None


def build():
    rows = []
    for sym in TICK:
        try:
            adj, raw = prices(sym)
            exps = T.expirations(sym)
        except Exception as e:
            print(sym, "skip", e, flush=True)
            continue
        sma200, sma5, r2 = adj.rolling(200).mean(), adj.rolling(5).mean(), _rsi2(adj)
        tr, i = [], 0
        idx = adj.index
        while i < len(adj) - 1:
            if idx[i] >= pd.Timestamp("2020-01-02") and idx[i] <= pd.Timestamp("2026-11-10") and adj.iloc[i] > sma200.iloc[i] and r2.iloc[i] < 5:
                j = next((j for j in range(i + 1, len(adj)) if adj.iloc[j] > sma5.iloc[j]), len(adj) - 1)
                tr.append((i, j)); i = j + 1
            else:
                i += 1
        hold = int(np.median([j - i for i, j in tr])) if tr else 3
        elig = [k for k in range(len(adj) - 30) if pd.Timestamp("2020-01-02") <= idx[k] <= pd.Timestamp("2026-11-10") and adj.iloc[k] > sma200.iloc[k]]
        rnd = list(rng.choice(elig, min(4, len(elig)), replace=False)) if elig else []
        jobs = [(i, j, "signal") for i, j in tr] + [(k, k + hold, "random") for k in rnd]
        with ThreadPoolExecutor(3) as ex:
            res = list(ex.map(lambda t: safe(sym, exps, adj, raw, t[0], t[1]), jobs))
        for r, (_, _, kind) in zip(res, jobs):
            if r:
                r["kind"] = kind
                rows.append(r)
        print(sym, "signals", len(tr), "trades", sum(1 for r, j in zip(res, jobs) if r and j[2] == "signal"), flush=True)
        pd.DataFrame(rows).to_pickle(OUT)
    return pd.DataFrame(rows)


def cl(x, col):
    n = len(x); m = x[col].mean()
    s = (x[col] - m).groupby(x.day).sum(); G = len(s)
    se = math.sqrt((s ** 2).sum() * G / max(G - 1, 1)) / n
    return n, m, 0.5 * math.erfc((m / se) / math.sqrt(2))


def report(D):
    S, Rn = D[D.kind == "signal"], D[D.kind == "random"]
    print(f"signal trades {len(S)} on {S.sym.nunique()} tickers, avg debit ${100*S.debit.mean():.0f}, avg width ${S.w.mean():.2f}; random {len(Rn)}")
    ps = []
    for col, lab in (("x1", "X1 dip-buy exit, natural (PRIMARY)"), ("x3", "X3 hold to 80% / 2 days pre-expiry (PRIMARY)"), ("x2", "X2 dip-buy exit, mid fills (info)")):
        n, m, p = cl(S, col)
        h1 = S[S.day < "2023-01-01"][col].mean(); h2 = S[S.day >= "2023-01-01"][col].mean()
        rm = Rn[col].mean()
        print(f"{lab:46s} n{n} mean {100*m:+.1f}% med {100*S[col].median():+.1f}% win {100*(S[col] > 0).mean():.0f}% | 20-22 {100*h1:+.1f}% 23-26 {100*h2:+.1f}% | random {100*rm:+.1f}% | p {p:.4f}")
        if col != "x2":
            ps.append((col, m, p, h1, h2, rm))
    srt = sorted(ps, key=lambda x: x[2])
    for r, (col, m, p, h1, h2, rm) in enumerate(srt):
        adjp = min(1, p * 2 / (r + 1))
        ok = m > 0 and adjp < 0.05 and h1 > 0 and h2 > 0 and m > rm
        print(f"  {col}: BH p {adjp:.4f} -> {'PASS (candidate)' if ok else 'FAILED'}")
    for col in ("x1", "x3"):
        eq, busy, curve = 300.0, pd.Timestamp("1900-01-01"), []
        for _, t in S.sort_values("day").iterrows():
            if t.day <= busy:
                continue
            n = int(eq // (100 * t.debit))
            if n < 1:
                continue
            eq += n * 100 * t.debit * t[col]
            busy = t.d1 if col == "x1" else t.d3
            curve.append(eq)
        c = pd.Series(curve)
        print(f"$300 account {col}: ${eq:,.0f} after {len(c)} trades, worst drop {100*(c / c.cummax() - 1).min():.0f}%" if len(c) else "no trades")
    print("by ticker (x1 mean, n):", S.groupby("sym").x1.agg(["mean", "count"]).round(2).sort_values("mean").to_dict("index"))


if __name__ == "__main__":
    D = pd.read_pickle(OUT) if "cached" in sys.argv else build()
    report(D)
