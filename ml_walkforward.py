"""
Round 6 (history/preregistered_round6.md): walk-forward gradient-boosted trees, numpy only.
Every prediction for year Y comes from a model trained only on years before Y.
Writes history/ml_predictions.csv, history/ml_results.json, history/ml_report.md.
Run with --live to fit on all data and save the model for the bot (history/ml_model.npz).
"""
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_round3 as R

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "history"
TICKERS = ["SPY", "QQQ", "IWM", "DIA"]
XA = {"TLT": "tlt1", "HYG": "hyg1", "GLD": "gld1", "UUP": "uup1"}
CUTS = [0.58, 0.60, 0.62, 0.64, 0.66, 0.68, 0.70]
PARAMS = dict(n_trees=200, lr=0.05, depth=3, min_leaf=300, l2=10.0, bins=32)


# ---------------------------------------------------------------- model
class GBM:
    def __init__(self, n_trees, lr, depth, min_leaf, l2, bins):
        self.n_trees, self.lr, self.depth, self.min_leaf, self.l2, self.bins = n_trees, lr, depth, min_leaf, l2, bins

    def _bin(self, X):
        B = np.empty(X.shape, dtype=np.int16)
        for j, e in enumerate(self.edges):
            col = X[:, j]
            b = np.searchsorted(e, col, side="right")
            b[np.isnan(col)] = self.nb - 1          # NaN gets its own last bin
            B[:, j] = b
        return B

    def fit(self, X, y):
        self.edges = []
        for j in range(X.shape[1]):
            col = X[:, j][~np.isnan(X[:, j])]
            e = np.unique(np.quantile(col, np.linspace(0, 1, self.bins + 1)[1:-1])) if len(col) else np.array([])
            self.edges.append(e)
        self.nb = self.bins + 1                        # bins 0..bins-1 values, bin "bins" = NaN
        B = self._bin(X)
        n, F = B.shape
        self.off = (np.arange(F) * self.nb).astype(np.int64)
        Boff = B.astype(np.int64) + self.off
        p0 = float(np.clip(y.mean(), 1e-4, 1 - 1e-4))
        self.f0 = np.log(p0 / (1 - p0))
        Fx = np.full(n, self.f0)
        self.trees = []
        for _ in range(self.n_trees):
            p = 1 / (1 + np.exp(-Fx))
            g, h = p - y, p * (1 - p)
            tree = self._build(Boff, B, np.arange(n), g, h, self.depth, F)
            Fx += self.lr * self._apply(tree, B)
            self.trees.append(tree)
        return self

    def _build(self, Boff, B, idx, g, h, d, F):
        G, H = g[idx].sum(), h[idx].sum()
        leaf = {"v": -G / (H + self.l2)}
        if d == 0 or len(idx) < 2 * self.min_leaf:
            return leaf
        flat = Boff[idx].ravel()
        size = F * self.nb
        gs = np.bincount(flat, np.repeat(g[idx], F), size).reshape(F, self.nb)
        hs = np.bincount(flat, np.repeat(h[idx], F), size).reshape(F, self.nb)
        cs = np.bincount(flat, None, size).reshape(F, self.nb)
        GL, HL, CL = gs.cumsum(1)[:, :-1], hs.cumsum(1)[:, :-1], cs.cumsum(1)[:, :-1]   # left = bin <= k
        GR, HR, CR = G - GL, H - HL, len(idx) - CL
        gain = GL ** 2 / (HL + self.l2) + GR ** 2 / (HR + self.l2) - G ** 2 / (H + self.l2)
        gain[(CL < self.min_leaf) | (CR < self.min_leaf)] = -np.inf
        j, k = np.unravel_index(np.argmax(gain), gain.shape)
        if not np.isfinite(gain[j, k]) or gain[j, k] <= 0:
            return leaf
        go_left = B[idx, j] <= k
        return {"j": int(j), "k": int(k),
                "l": self._build(Boff, B, idx[go_left], g, h, d - 1, F),
                "r": self._build(Boff, B, idx[~go_left], g, h, d - 1, F)}

    def _apply(self, t, B):
        if "v" in t:
            return np.full(len(B), t["v"])
        out = np.empty(len(B))
        m = B[:, t["j"]] <= t["k"]
        out[m] = self._apply(t["l"], B[m])
        out[~m] = self._apply(t["r"], B[~m])
        return out

    def predict(self, X):
        B = self._bin(X)
        Fx = np.full(len(B), self.f0)
        for t in self.trees:
            Fx += self.lr * self._apply(t, B)
        return 1 / (1 + np.exp(-Fx))


# ---------------------------------------------------------------- features
def rsi(c, n):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def build(px_by, vix, vix3m, xa, live=False):
    spy = px_by["SPY"]
    spy_r1 = spy.Close.pct_change()
    spy_d200 = spy.Close / spy.Close.rolling(200).mean() - 1
    frames = []
    for i, t in enumerate(TICKERS):
        px = px_by[t]
        f = R.frame(px, vix, live=live)
        idx = f.index
        c, o, h, l, v = (px[k] for k in ("Close", "Open", "High", "Low", "Volume"))
        tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        atr = tr.rolling(14).mean()
        up = (c > c.shift()).astype(int)
        ex = pd.DataFrame({
            "r10": c.pct_change(10), "rsi14": rsi(c, 14) / 100,
            "upstreak": up.groupby((up == 0).cumsum()).cumsum().clip(upper=6),
            "d50": c / c.rolling(50).mean() - 1, "clv": (c - l) / (h - l).replace(0, np.nan),
            "gap": o / c.shift() - 1, "intra": c / o - 1,
            "volr": v / v.rolling(20).mean(), "atrp": atr / c,
            "vix_ts": vix / vix3m, "vix5": vix.pct_change(5),
            "spy1": spy_r1, "spyd200": spy_d200,
            **{name: xa[s].pct_change() for s, name in XA.items()},
        }).reindex(idx)
        ex["vix_ts"] = (vix / vix3m).reindex(idx)
        ex["vix5"] = vix.pct_change(5).reindex(idx)
        ex["spy1"], ex["spyd200"] = spy_r1.reindex(idx), spy_d200.reindex(idx)
        for s, name in XA.items():
            ex[name] = xa[s].pct_change().reindex(idx)
        ex["month"] = idx.month
        for j, u in enumerate(TICKERS):
            ex[f"is_{u}"] = float(i == j)
        g = pd.concat([f, ex], axis=1)
        g["ticker"] = t
        frames.append(g)
    return pd.concat(frames).replace([np.inf, -np.inf], np.nan)


FEATS = (R.FEATS + ["r10", "rsi14", "upstreak", "d50", "clv", "gap", "intra", "volr", "atrp", "vix_ts", "vix5",
                    "spy1", "spyd200"] + list(XA.values()) + ["month"] + [f"is_{u}" for u in TICKERS])


def load_all():
    px_by = {t: R.load(t) for t in TICKERS}
    vix = R.load("^VIX")["Close"]
    vix3m = R.load("^VIX3M")["Close"]
    xa = {s: R.load(s)["Close"] for s in XA}
    return px_by, vix, vix3m, xa


# ---------------------------------------------------------------- evaluation
def curve(P, tgt, start, by_ticker="SPY"):
    rows = []
    d = P[P.index >= start]
    for side in ("up", "down"):
        for cut in CUTS:
            if by_ticker == "best":
                pv = d.pivot_table(index=d.index, columns="ticker", values=f"p_{tgt}")
                yv = d.pivot_table(index=d.index, columns="ticker", values=f"y_{tgt}")
                score = pv if side == "up" else 1 - pv
                best = score.idxmax(axis=1)
                sc = score.max(axis=1)
                take = sc >= cut
                y = pd.Series([yv.at[i, best[i]] for i in sc.index[take]], dtype=float)
                n_days = len(pv)
            else:
                s = d[d.ticker == by_ticker]
                score = s[f"p_{tgt}"] if side == "up" else 1 - s[f"p_{tgt}"]
                y = s[f"y_{tgt}"][score >= cut]
                n_days = len(s)
            sign = 1 if side == "up" else -1
            n = len(y)
            rows.append({"side": side, "cut": cut, "n": n, "per_week": round(n / n_days * 5, 2),
                         "right": round(float((np.sign(y) == sign).mean()) * 100, 1) if n else None,
                         "avg_pct": round(float((y * sign).mean()) * 100, 3) if n else None})
    return rows


def live_odds() -> dict:
    """Model odds of a higher next open, for each ticker, at the latest close. {} if no saved model."""
    path = OUT / "ml_model.pkl"
    if not path.exists():
        return {}
    saved = pickle.loads(path.read_bytes())
    px_by, vix, vix3m, xa = load_all()
    D = build(px_by, vix, vix3m, xa, live=True)
    m = GBM.__new__(GBM)
    m.__dict__.update(saved["models"]["on"])
    out = {"fit_through": saved["fit_through"]}
    for t in TICKERS:
        row = D[D.ticker == t].sort_index().iloc[[-1]]
        out[t] = {"date": str(row.index[0].date()),
                  "p_on": float(m.predict(row[saved["feats"]].values.astype(float))[0])}
    return out


def main():
    px_by, vix, vix3m, xa = load_all()
    D = build(px_by, vix, vix3m, xa)
    D = D.sort_index()
    if "--live" in sys.argv:
        models = {}
        for tgt in ("on", "oc"):
            ok = D[f"y_{tgt}"].notna()
            models[tgt] = GBM(**PARAMS).fit(D.loc[ok, FEATS].values.astype(float), (D.loc[ok, f"y_{tgt}"] > 0).values.astype(float))
        # store plain dicts so loading doesn't depend on how this script was started
        (OUT / "ml_model.pkl").write_bytes(pickle.dumps({"models": {k: m.__dict__ for k, m in models.items()},
                                                         "feats": FEATS, "fit_through": str(D.index.max().date())}))
        print("saved live model through", D.index.max().date())
        return
    preds = []
    for year in range(2004, int(D.index.max().year) + 1):
        tr = D[D.index < f"{year}-01-01"]
        te = D[(D.index >= f"{year}-01-01") & (D.index < f"{year + 1}-01-01")]
        if te.empty:
            continue
        out = te[["ticker", "y_on", "y_oc"]].copy()
        for tgt in ("on", "oc"):
            m = GBM(**PARAMS).fit(tr[FEATS].values.astype(float), (tr[f"y_{tgt}"] > 0).values.astype(float))
            out[f"p_{tgt}"] = m.predict(te[FEATS].values.astype(float))
        preds.append(out)
        print(year, "done", flush=True)
    P = pd.concat(preds)
    P.to_csv(OUT / "ml_predictions.csv")
    res = {}
    for tgt in ("on", "oc"):
        for start in ("2006-01-01", "2013-10-01"):
            for who in ("SPY", "best"):
                res[f"{tgt}|{start}|{who}"] = curve(P, tgt, start, who)
    (OUT / "ml_results.json").write_text(json.dumps(res, indent=1))
    L = ["# Round 6: walk-forward ML (every prediction out of sample)", ""]
    nm = {"on": "overnight (close -> next open)", "oc": "day session (9:30 -> 4:00)"}
    for key, rows in res.items():
        tgt, start, who = key.split("|")
        L += [f"## {nm[tgt]}, {who if who == 'SPY' else 'best of SPY/QQQ/IWM/DIA each day'}, from {start[:7]}", "",
              "| call | model odds at least | per week | right % | avg move |", "|---|---|---|---|---|"]
        for r in rows:
            if r["n"]:
                L.append(f"| {r['side']} | {r['cut']:.2f} | {r['per_week']} | {r['right']} | {r['avg_pct']:+.3f}% |")
        L.append("")
    (OUT / "ml_report.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
