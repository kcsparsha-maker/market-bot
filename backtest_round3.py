"""
Round 3 (pre-registered in history/preregistered_round3.md).
  R3-A  logistic model, confident on 40% of days (threshold fixed on train), 3 targets.
  R3-B  selloff-bounce replication on QQQ, IWM, DIA (overnight).
Writes history/round3_results.json, history/round3_report.md.
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "history"
TRAIN = 0.60
COVER = 0.40
COST_BP = 1.0


def load(sym):
    d = yf.Ticker(sym).history(period="max", auto_adjust=False)
    d.index = pd.to_datetime(d.index.date)
    return d


def rsi2(c):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=0.5, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=0.5, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def p_one(k, n, p0):
    if n < 10:
        return 1.0
    z = (k - n * p0) / math.sqrt(n * p0 * (1 - p0))
    return 0.5 * math.erfc(z / math.sqrt(2))


def frame(px, vix, live=False):
    """Row t: features at close t; targets for session t+1. live=True keeps the last row (no target yet)."""
    c, o, h, l = px.Close, px.Open, px.High, px.Low
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean()
    v = vix.reindex(px.index).ffill()
    down = (c < c.shift()).astype(int)
    f = pd.DataFrame(index=px.index)
    f["r1"] = c.pct_change()
    f["r3"] = c.pct_change(3)
    f["r5"] = c.pct_change(5)
    f["rsi2"] = rsi2(c) / 100
    f["streak"] = down.groupby((down == 0).cumsum()).cumsum().clip(upper=6)
    f["vix"] = v / 100
    f["vix_chg"] = v.pct_change()
    f["d20"] = (c - c.rolling(20).mean()) / atr
    f["d200"] = c / c.rolling(200).mean() - 1
    f["range_x"] = (h - l) / atr.shift()
    # calendar flags for the NEXT session (known in advance)
    dates = px.index
    nxt = pd.Series(dates[1:].append(pd.DatetimeIndex([dates[-1] + pd.Timedelta(days=1)])), index=dates)
    ym = nxt.dt.to_period("M")
    pos = pd.Series(range(len(dates)), index=dates).shift(-1)
    first = pos.groupby(ym.values).transform("min")
    last = pos.groupby(ym.values).transform("max")
    f["tom"] = ((pos == last) | (pos - first < 3)).astype(float)
    nn = nxt.shift(-1)
    gap = np.busday_count(nxt.values.astype("datetime64[D]") + np.timedelta64(1, "D"),
                          nn.fillna(nxt + pd.Timedelta(days=1)).values.astype("datetime64[D]"))
    f["preh"] = (gap > 0).astype(float)
    for k in range(5):
        f[f"dow{k}"] = (nxt.dt.dayofweek == k).astype(float)
    f["y_on"] = o.shift(-1) / c - 1
    f["y_oc"] = c.shift(-1) / o.shift(-1) - 1
    f["y_cc"] = c.shift(-1) / c - 1
    f = f[f.index >= "1994-01-01"].replace([np.inf, -np.inf], np.nan)
    return f.dropna(subset=FEATS) if live else f.dropna()


FEATS = ["r1", "r3", "r5", "rsi2", "streak", "vix", "vix_chg", "d20", "d200", "range_x", "tom", "preh",
         "dow0", "dow1", "dow2", "dow3", "dow4"]


def fit_logit(X, y, l2=1.0, iters=50):
    """Newton-Raphson logistic regression with L2 (bias unpenalised)."""
    X = np.column_stack([np.ones(len(X)), X])
    w = np.zeros(X.shape[1])
    R = np.eye(X.shape[1]) * l2
    R[0, 0] = 0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-X @ w))
        g = X.T @ (p - y) + R @ w
        H = X.T @ (X * (p * (1 - p))[:, None]) + R
        step = np.linalg.solve(H, g)
        w -= step
        if np.abs(step).max() < 1e-8:
            break
    return w


def predict(w, X):
    X = np.column_stack([np.ones(len(X)), X])
    return 1 / (1 + np.exp(-X @ w))


def r3a(f):
    cut = int(len(f) * TRAIN)
    tr, te = f.iloc[:cut], f.iloc[cut:]
    mu, sd = tr[FEATS].mean(), tr[FEATS].std().replace(0, 1)
    Xtr, Xte = ((tr[FEATS] - mu) / sd).values, ((te[FEATS] - mu) / sd).values
    out = {"split": str(te.index[0].date())}
    for tgt in ("y_on", "y_oc", "y_cc"):
        ytr = (tr[tgt] > 0).astype(float).values
        w = fit_logit(Xtr, ytr)
        base_tr = ytr.mean()
        ptr, pte = predict(w, Xtr), predict(w, Xte)
        thr = np.quantile(np.abs(ptr - base_tr), 1 - COVER)
        res = {}
        for nm, part, p in (("train", tr, ptr), ("test", te, pte)):
            conf = np.abs(p - base_tr) >= thr
            d = np.where(p > base_tr, 1, -1)[conf]
            y = part[tgt].values[conf]
            hit = (np.sign(y) == d)
            up_all = float((part[tgt] > 0).mean())
            naive = max(up_all, 1 - up_all)
            gain = y * d
            k, n = int(hit.sum()), int(conf.sum())
            res[nm] = {"days_per_week": round(n / len(part) * 5, 2), "n": n, "hit": round(k / n * 100, 1),
                       "naive_best": round(naive * 100, 1), "p": round(p_one(k, n, naive), 4),
                       "avg_bp": round(float(gain.mean()) * 1e4, 2),
                       "avg_bp_after_cost": round(float(gain.mean()) * 1e4 - COST_BP, 2),
                       "always_long_same_days_bp": round(float(y.mean()) * 1e4, 2),
                       "share_up_calls": round(float((d > 0).mean()) * 100, 1),
                       "up_calls_hit": round(float(hit[d > 0].mean()) * 100, 1) if (d > 0).any() else None,
                       "up_calls_n": int((d > 0).sum()),
                       "up_calls_per_week": round(float((d > 0).sum()) / len(part) * 5, 2),
                       "up_calls_avg_bp": round(float(y[d > 0].mean()) * 1e4, 2) if (d > 0).any() else None,
                       "up_calls_p": round(p_one(int(hit[d > 0].sum()), int((d > 0).sum()), float((part[tgt] > 0).mean())), 4)
                       if (d > 0).any() else None,
                       "down_calls_hit": round(float(hit[d < 0].mean()) * 100, 1) if (d < 0).any() else None}
        t = res["test"]
        res["pass"] = bool(t["hit"] > t["naive_best"] and t["p"] < 0.05 and t["avg_bp_after_cost"] > 0)
        res["weights"] = {k: round(float(x), 3) for k, x in zip(["bias"] + FEATS, w)}
        res["threshold"] = float(thr)
        res["base_train"] = float(base_tr)
        res["mu"] = {k: float(x) for k, x in mu.items()}
        res["sd"] = {k: float(x) for k, x in sd.items()}
        out[tgt] = res
    return out, (mu, sd)


def r3b(vix):
    out = {}
    for sym in ("SPY", "QQQ", "IWM", "DIA"):
        px = load(sym)
        c = px.Close
        v = vix.reindex(px.index).ffill()
        down = (c < c.shift()).astype(int)
        streak = down.groupby((down == 0).cumsum()).cumsum()
        on = (streak >= 3) | (rsi2(c) < 10) | (c.pct_change() <= -0.02) | (v.pct_change() >= 0.20)
        y = px.Open.shift(-1) / c - 1
        df = pd.DataFrame({"on": on, "y": y}).dropna()
        df = df[df.index >= "1994-01-01"]
        cut = int(len(df) * TRAIN)
        r = {"start": str(df.index[0].date())}
        for nm, part in (("train", df.iloc[:cut]), ("test", df.iloc[cut:])):
            base = float((part.y > 0).mean())
            s = part[part.on.astype(bool)]
            k, n = int((s.y > 0).sum()), len(s)
            r[nm] = {"n": n, "up": round(k / n * 100, 1), "base": round(base * 100, 1), "p": round(p_one(k, n, base), 4),
                     "avg_bp": round(float(s.y.mean()) * 1e4, 1), "base_bp": round(float(part.y.mean()) * 1e4, 1)}
        r["pass"] = bool(r["test"]["up"] > r["test"]["base"] and r["test"]["p"] < 0.05)
        out[sym] = r
    return out


def main():
    spy, vix = load("SPY"), load("^VIX")["Close"]
    f = frame(spy, vix)
    A, _ = r3a(f)
    B = r3b(vix)
    res = {"A": A, "B": B}
    (OUT / "round3_results.json").write_text(json.dumps(res, indent=1, default=str))
    L = [f"# Round 3 results (test from {A['split']})", "", "## R3-A combined model, confident on ~40% of days", "",
         "| target | split | days/wk | right % | best naive % | p | avg bp/day | after cost | always-long same days | pass |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    names = {"y_on": "overnight 4:00->9:30", "y_oc": "9:30->4:00", "y_cc": "close->close"}
    for t in ("y_on", "y_oc", "y_cc"):
        for sp in ("train", "test"):
            x = A[t][sp]
            L.append(f"| {names[t]} | {sp} | {x['days_per_week']} | {x['hit']} (up calls {x['up_calls_hit']}%, down {x['down_calls_hit']}%, "
                     f"{x['share_up_calls']}% up) | {x['naive_best']} | {x['p']} | {x['avg_bp']} | {x['avg_bp_after_cost']} | "
                     f"{x['always_long_same_days_bp']} | {'YES' if A[t]['pass'] and sp == 'test' else ''} |")
    L += ["", "## R3-B selloff bounce, overnight, other markets", "",
          "| market | train up% (normal) | test up% (normal) | test p | test avg bp (normal) | pass |", "|---|---|---|---|---|---|"]
    for s, r in B.items():
        L.append(f"| {s} | {r['train']['up']} ({r['train']['base']}) n={r['train']['n']} | {r['test']['up']} ({r['test']['base']}) n={r['test']['n']} | "
                 f"{r['test']['p']} | {r['test']['avg_bp']} ({r['test']['base_bp']}) | {'YES' if r['pass'] else 'no'} |")
    (OUT / "round3_report.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
