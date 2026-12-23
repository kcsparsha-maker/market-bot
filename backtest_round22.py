"""Round 22 (history/preregistered_round22.md): does the morning tell the rest-of-day direction?"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from ml_walkforward import GBM

ROOT = Path(__file__).resolve().parent
H = ROOT / "history"
LONG = H / "long"
NY = ("America/New_York", "09:30", "16:00")
MARKETS = {"SPX": NY, "NDX": NY, "DOW": NY, "RUT": NY,
           "DAX": ("Europe/Berlin", "09:00", "17:30"), "CAC": ("Europe/Paris", "09:00", "17:30"),
           "FTSE": ("Europe/London", "08:00", "16:30"), "NIKKEI": ("Asia/Tokyo", "09:00", "15:00"),
           "NVDA": NY, "TSLA": NY, "AAPL": NY, "MSFT": NY}
US = ["SPX", "NDX", "DOW", "RUT"]
FOREIGN = ["DAX", "CAC", "FTSE", "NIKKEI"]
STOCKS = ["NVDA", "TSLA", "AAPL", "MSFT"]
CK = {"T30": 30, "T60": 60, "T90": 90, "T150": 150}


def mins(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def load(name):
    if name in ("SPX", "NDX"):
        d = pd.read_pickle(LONG / f"{name}_5m.pkl")
        o = pd.read_pickle(LONG / f"{name}_5m_old.pkl")
        d = pd.concat([o[o.index < d.index[0]], d])
    elif name in STOCKS:
        d = pd.read_pickle(LONG / f"{name}_5m_stock.pkl")
    else:
        d = pd.read_pickle(LONG / f"{name}_5m_all.pkl")
    return d[~d.index.duplicated()].sort_index()


def days_table(name):
    cache = LONG / f"_days_{name}.pkl"
    if cache.exists():
        return pd.read_pickle(cache)
    out = _days_table(name)
    out.to_pickle(cache)
    return out


def _days_table(name):
    tz, o, c = MARKETS[name]
    b = load(name)
    b.index = b.index.tz_convert(tz)
    b = b[b.index.dayofweek < 5]
    mm = b.index.hour * 60 + b.index.minute
    O, C = mins(o), mins(c)
    reg = b[(mm >= O) & (mm < C)].copy()
    reg["m"] = reg.index.hour * 60 + reg.index.minute - O
    reg["d"] = reg.index.date
    agg = reg.groupby("d").agg(open=("Open", "first"), high=("High", "max"), low=("Low", "min"), close=("Close", "last"),
                               nbars=("Close", "size"), first_m=("m", "min"), last_m=("m", "max"))
    full = (agg.nbars >= (C - O) // 5 - 2) & (agg.first_m == 0) & (agg.last_m == C - O - 5)
    df = agg.copy()
    df["prev_close"], df["prev_high"], df["prev_low"] = df.close.shift(), df.high.shift(), df.low.shift()
    tr = pd.concat([df.high - df.low, (df.high - df.prev_close).abs(), (df.low - df.prev_close).abs()], axis=1).max(axis=1)
    df["atr"] = tr.rolling(14).mean().shift()
    df["prev_range_atr"] = ((df.prev_high - df.prev_low) / df.atr)
    df["prev_clv"] = (df.prev_close - df.prev_low) / (df.prev_high - df.prev_low)
    df["prev_ret"] = df.prev_close / df.close.shift(2) - 1
    df["atr_pct"] = df.atr / df.prev_close
    df["gap_atr"] = (df.open - df.prev_close) / df.atr
    L = C - O - 30
    for k, t in list(CK.items()) + [("L30", L)]:
        sub = reg[reg.m < t]
        g = sub.groupby("d")
        last = g.Close.last()
        df[f"p_{k}"] = last.where(g.m.max() == t - 5)
        df[f"twap_{k}"] = g.Close.mean()
        df[f"hi_{k}"], df[f"lo_{k}"] = g.High.max(), g.Low.min()
    df = df[full]
    for k in list(CK) + ["L30"]:
        df[f"z_{k}"] = (df[f"p_{k}"] - df.prev_close) / df.atr
        df[f"y_{k}"] = df.close / df[f"p_{k}"] - 1
        df[f"tw_{k}"] = (df[f"p_{k}"] - df[f"twap_{k}"]) / df.atr
        df[f"rng_{k}"] = (df[f"hi_{k}"] - df[f"lo_{k}"]) / df.atr
        df[f"pos_{k}"] = (df[f"p_{k}"] - df[f"lo_{k}"]) / (df[f"hi_{k}"] - df[f"lo_{k}"])
    # last 30 min target
    df["y_last30"] = df.close / df.p_L30 - 1
    df.index = pd.to_datetime(df.index)
    df["dow"] = df.index.dayofweek.astype(float)
    return df.dropna(subset=["atr", "prev_close", "z_T30"])


def p_one(k, n, e):
    """k hits in n calls, e = expected hits; var from per-call expected probs approximated by e/n."""
    if n < 10:
        return 1.0
    q = e / n
    return 0.5 * math.erfc((k - e) / math.sqrt(n * q * (1 - q)) / math.sqrt(2))


def score(df, side, ycol):
    """side: Series of +1/-1/0 calls. Expected = drift-matched with that period's own up-rate."""
    d = df.dropna(subset=[ycol])
    d = d[d[ycol] != 0]
    s = side.reindex(d.index).fillna(0)
    up = float((d[ycol] > 0).mean()) if len(d) else 0.5
    m = s != 0
    y, s = d[ycol][m], s[m]
    n = int(m.sum())
    if n == 0:
        return {"n": 0, "k": 0, "e": 0.0, "bp": 0.0}
    k = int((np.sign(y) == s).sum())
    e = float(((s > 0) * up + (s < 0) * (1 - up)).sum())
    return {"n": n, "k": k, "e": e, "hit": round(k / n * 100, 1), "exp": round(e / n * 100, 1),
            "p": round(p_one(k, n, e), 4), "bp": round(float((y * s).mean()) * 1e4, 2),
            "per_wk": round(n / max(len(d), 1) * 5, 2)}


def pool(parts):
    k = sum(p["k"] for p in parts)
    n = sum(p["n"] for p in parts)
    e = sum(p["e"] for p in parts)
    if n == 0:
        return {"n": 0}
    bp = sum(p["bp"] * p["n"] for p in parts) / n
    return {"n": n, "hit": round(k / n * 100, 1), "exp": round(e / n * 100, 1), "p": p_one(k, n, e), "bp": round(bp, 2)}


def halves(df):
    return {"2015_2020": df[df.index < "2021-01-01"], "2021_2026": df[df.index >= "2021-01-01"]}


def zrule(df, k, thr):
    z = df[f"z_{k}"]
    return pd.Series(np.where(z >= thr, 1, np.where(z <= -thr, -1, 0)), index=df.index)


def twrule(df, k, thr=0.15):
    t = df[f"tw_{k}"]
    return pd.Series(np.where(t >= thr, 1, np.where(t <= -thr, -1, 0)), index=df.index)


MODEL_FEATS = {
    "T60": ["z_T30", "z_T60", "rng_T60", "pos_T60", "tw_T60", "rng_T30", "gap_atr", "prev_ret", "prev_range_atr",
            "prev_clv", "atr_pct", "dow"],
    "T150": ["z_T30", "z_T60", "z_T90", "z_T150", "rng_T150", "pos_T150", "tw_T150", "rng_T30", "gap_atr", "prev_ret",
             "prev_range_atr", "prev_clv", "atr_pct", "dow"]}


def main():
    T = {m: days_table(m) for m in MARKETS}
    for m, d in T.items():
        print(m, len(d), d.index[0].date(), d.index[-1].date(), flush=True)
    res = {"tests": {}}

    def run(name, mkts, sidefn, ycol, need_both=("SPX", "NDX"), stock_mode=False):
        per = {}
        for m in mkts:
            d = T[m]
            per[m] = {h: score(dd, sidefn(dd, m), ycol) for h, dd in halves(d).items()}
        sealed_ok = (sum(per[m]["2021_2026"].get("hit", 0) > per[m]["2021_2026"].get("exp", 100) for m in mkts) >= 3
                     if stock_mode else all(per[m]["2021_2026"].get("hit", 0) > per[m]["2021_2026"].get("exp", 100)
                                            for m in need_both))
        allp = pool([per[m][h] for m in mkts for h in per[m]])
        early = pool([per[m]["2015_2020"] for m in mkts])
        late = pool([per[m]["2021_2026"] for m in mkts])
        res["tests"][name] = {"per": per, "pooled": allp, "pooled_2015_2020": early, "pooled_2021_2026": late,
                              "sealed_ok": bool(sealed_ok)}
        print(name, "pooled", allp, "| 2021-26", late, "| sealed_ok", sealed_ok, flush=True)

    ALLIDX = US + FOREIGN
    run("R22-1 last half hour", ALLIDX, lambda d, m: zrule(d, "L30", 0.75), "y_last30")
    run("R22-2a T60 continuation", ALLIDX, lambda d, m: zrule(d, "T60", 0.6), "y_T60")
    run("R22-2b T90 continuation", ALLIDX, lambda d, m: zrule(d, "T90", 0.6), "y_T90")
    run("R22-2c T150 continuation", ALLIDX, lambda d, m: zrule(d, "T150", 0.6), "y_T150")
    run("R22-3a T90 avg-price side", ALLIDX, lambda d, m: twrule(d, "T90"), "y_T90")
    run("R22-3b T150 avg-price side", ALLIDX, lambda d, m: twrule(d, "T150"), "y_T150")

    # R22-4 all four agree at T90
    Z = pd.concat({m: T[m]["z_T90"] for m in US}, axis=1).dropna()
    agree = pd.Series(np.where((Z >= 0.4).all(axis=1), 1, np.where((Z <= -0.4).all(axis=1), -1, 0)), index=Z.index)
    run("R22-4 all four agree T90", US, lambda d, m: agree, "y_T90")

    # R22-5 model
    mres = {}
    for ck in ("T60", "T150"):
        F = MODEL_FEATS[ck]
        ycol = f"y_{ck}"
        tr = pd.concat([T[m][T[m].index < "2021-01-01"] for m in ("SPX", "NDX")])
        tr = tr.dropna(subset=[ycol])
        tr = tr[tr[ycol] != 0]
        g = GBM(n_trees=150, lr=0.05, depth=2, min_leaf=80, l2=10.0, bins=32).fit(
            tr[F].values.astype(float), (tr[ycol] > 0).values.astype(float))

        def side(d, m, g=g, F=F):
            p = g.predict(d[F].values.astype(float))
            return pd.Series(np.where(p >= 0.56, 1, np.where(p <= 0.44, -1, 0)), index=d.index)

        per = {}
        for m in US:
            d = T[m][T[m].index >= "2021-01-01"]
            per[m] = score(d, side(d, m), ycol)
        late = pool(list(per.values()))
        ok = per["SPX"].get("hit", 0) > per["SPX"].get("exp", 100) and per["NDX"].get("hit", 0) > per["NDX"].get("exp", 100)
        mres[ck] = {"per": per, "pooled_2021_2026": late, "sealed_ok": bool(ok)}
        res["tests"][f"R22-5 model {ck}"] = {"per": {m: {"2021_2026": v} for m, v in per.items()}, "pooled": late,
                                             "pooled_2015_2020": {"n": 0, "note": "training years"},
                                             "pooled_2021_2026": late, "sealed_ok": bool(ok)}
        print("R22-5", ck, late, ok, flush=True)

    run("R22-6 stocks T90 continuation", STOCKS, lambda d, m: zrule(d, "T90", 0.6), "y_T90", stock_mode=True)

    # verdicts with BH across the 11 tests
    names = list(res["tests"])
    ps = np.array([res["tests"][n]["pooled"].get("p", 1.0) for n in names])
    order = np.argsort(ps)
    bh = np.zeros(len(ps), bool)
    for rank, i in enumerate(order, 1):
        if ps[i] <= 0.10 * rank / len(ps):
            bh[order[:rank]] = True
    for i, n in enumerate(names):
        t = res["tests"][n]
        early = t["pooled_2015_2020"]
        early_ok = (early.get("n", 0) == 0) or early.get("hit", 0) > early.get("exp", 100)
        passed = t["sealed_ok"] and t["pooled"].get("p", 1) < 0.01 and bool(bh[i]) and t["pooled"].get("bp", 0) > 2 and early_ok
        late = t["pooled_2021_2026"]
        idx_rates = [t["per"][m]["2021_2026"].get("per_wk", 0) for m in t["per"] if "per_wk" in t["per"][m]["2021_2026"]]
        clear = passed and late.get("hit", 0) >= 55 and (np.mean(idx_rates) if idx_rates else 1) >= 0.5
        t["verdict"] = {"pass": bool(passed), "clear_edge": bool(clear), "bh": bool(bh[i])}
        print(f"{n:34s} pooled {t['pooled'].get('hit')}% vs {t['pooled'].get('exp')}% p={t['pooled'].get('p', 1):.4f} "
              f"bp={t['pooled'].get('bp')} | 2021-26 {late.get('hit')}% vs {late.get('exp')}% | PASS={passed} CLEAR={clear}")

    # descriptive bins
    desc = {}
    both = pd.concat([T["SPX"], T["NDX"]])
    bins = [0, 0.3, 0.6, 1.0, 1.5, 99]
    for ck, ycol in [("T30", "y_T30"), ("T60", "y_T60"), ("T90", "y_T90"), ("T150", "y_T150"), ("L30", "y_last30")]:
        d = both.dropna(subset=[f"z_{ck}", ycol])
        d = d[d[ycol] != 0]
        cont = np.sign(d[ycol]) == np.sign(d[f"z_{ck}"])
        az = d[f"z_{ck}"].abs()
        row = {}
        for lo, hi in zip(bins[:-1], bins[1:]):
            mm = (az >= lo) & (az < hi)
            row[f"{lo}-{hi}"] = {"n": int(mm.sum()), "cont%": round(float(cont[mm].mean()) * 100, 1),
                                 "bp": round(float((d[ycol][mm] * np.sign(d[f"z_{ck}"][mm])).mean()) * 1e4, 1)}
        desc[ck] = row
    res["descriptive_continuation_SPX_NDX"] = desc
    print(json.dumps(desc, indent=0))
    (H / "round22_results.json").write_text(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
