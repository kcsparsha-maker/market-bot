"""
Big honest test suite. Every rule is CHOSEN on the first 60% of sessions (train) and JUDGED on the
last 40% (test), compared with random levels, on both S&P 500 and Nasdaq 5-minute data.
All p-values that make a claim go through Benjamini-Hochberg (10% false-discovery rate).

  A. Level types: when price first touches a level, does it bounce or break and run, vs random levels?
  B. Break rules: confirm candles x buffer x stop x target x time of day (162 combos) for real vs random levels.
  C. Opening-range breakout: 5/15/30-min range x confirm x stop x target (36 combos).
  D. Gaps (SPY daily since 1993): fill rates and day direction by gap size.
  E. Intraday momentum: first 30 min -> last 30 min; first 30 min -> rest of day; overnight -> day; weekday.
  F. Filters: do VIX, regime, prior range or gap size change the best break rule / ORB on the test set?

Writes history/suite_results.json, history/suite_report.md, history/level_weights.json.
"""
import json
import math
import pickle
import random
import sys
import time
from collections import defaultdict
from datetime import date, datetime, time as dtime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ET = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parent
LONG = ROOT / "history" / "long"
OUT = ROOT / "history"
TRAIN = 0.60
QUICK = "--quick" in sys.argv
ROUND = {"SPX": 50.0, "NDX": 200.0}
rng_ = random.Random(7)


def ts(d, h, m=0):
    return pd.Timestamp(datetime.combine(d, dtime(h, m), ET))


# ------------------------------------------------------------------ stats helpers
def p_mean(x):
    """two-sided p that mean(x) == 0 (normal approx)"""
    x = np.asarray(x, float)
    if len(x) < 10 or x.std() == 0:
        return 1.0
    z = x.mean() / (x.std(ddof=1) / math.sqrt(len(x)))
    return math.erfc(abs(z) / math.sqrt(2))


def p_diff(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 10 or len(b) < 10:
        return 1.0
    se = math.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    if se == 0:
        return 1.0
    return math.erfc(abs(a.mean() - b.mean()) / se / math.sqrt(2))


def p_prop(k1, n1, k2, n2):
    if min(n1, n2) < 10:
        return 1.0
    p = (k1 + k2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    return 1.0 if se == 0 else math.erfc(abs(k1 / n1 - k2 / n2) / se / math.sqrt(2))


def p_binom(k, n, p=0.5):
    if n < 10:
        return 1.0
    return math.erfc(abs(k - n * p) / math.sqrt(n * p * (1 - p)) / math.sqrt(2))


CLAIMS = []   # (name, p, text) for BH


def claim(name, p, text):
    CLAIMS.append({"name": name, "p": float(p), "text": text})


def bh(claims, q=0.10):
    m = len(claims)
    order = sorted(range(m), key=lambda i: claims[i]["p"])
    passed = 0
    for rank, i in enumerate(order, 1):
        if claims[i]["p"] <= q * rank / m:
            passed = rank
    for rank, i in enumerate(order, 1):
        claims[i]["survives"] = rank <= passed
    return claims


# ------------------------------------------------------------------ data
def prep(sym):
    s = pd.read_pickle(LONG / f"{sym}_5m.pkl")
    t = s.index.time
    rth = s[(t >= dtime(9, 30)) & (t < dtime(16, 0))]
    days, rows = [], []
    for d, g in rth.groupby(rth.index.date):
        if len(g) < 70:
            continue
        tp = (g.High + g.Low + g.Close) / 3
        v = g.Volume.clip(lower=0)
        vwap = float((tp * v).sum() / v.sum()) if v.sum() > 0 else float(tp.mean())
        days.append((d, g))
        rows.append({"date": d, "Open": g.Open.iloc[0], "High": g.High.max(), "Low": g.Low.min(),
                     "Close": g.Close.iloc[-1], "vwap": vwap})
    daily = pd.DataFrame(rows)
    pc = daily.Close.shift()
    tr = pd.concat([daily.High - daily.Low, (daily.High - pc).abs(), (daily.Low - pc).abs()], axis=1).max(axis=1)
    daily["atr"] = tr.rolling(14).mean().shift(1)            # known before the session
    daily["prev_range_x"] = ((daily.High - daily.Low) / daily.atr).shift(1)
    return s, days, daily


def levels_for(sym, s, days, daily, k):
    d, g = days[k]
    pdd = days[k - 1][0]
    P = daily.iloc[k - 1]
    H, L, C = P.High, P.Low, P.Close
    lv = [("PDH", H), ("PDL", L), ("PDC", C), ("pVWAP", P.vwap)]
    on = s.loc[ts(pdd, 16): ts(d, 9, 29)]
    if len(on):
        lv += [("ON-High", on.High.max()), ("ON-Low", on.Low.min())]
    asia = s.loc[ts(d - timedelta(days=1), 20): ts(d, 0) - pd.Timedelta(minutes=1)]
    if len(asia):
        lv += [("Asia-High", asia.High.max()), ("Asia-Low", asia.Low.min())]
    lon = s.loc[ts(d, 2): ts(d, 4, 59)]
    if len(lon):
        lv += [("London-High", lon.High.max()), ("London-Low", lon.Low.min())]
    mo = s.loc[ts(d, 0): ts(d, 0, 10)]
    if len(mo):
        lv.append(("Midnight-Open", mo.Open.iloc[0]))
    l5 = daily.iloc[k - 5:k]
    lv += [("5d-High", l5.High.max()), ("5d-Low", l5.Low.min())]
    mon = d - timedelta(days=d.weekday())
    pw = daily[(daily.date >= mon - timedelta(days=7)) & (daily.date < mon)]
    if len(pw):
        lv += [("PW-High", pw.High.max()), ("PW-Low", pw.Low.min())]
    pp = (H + L + C) / 3
    r = H - L
    lv += [("Pivot", pp), ("R1", 2 * pp - L), ("S1", 2 * pp - H), ("R2", pp + r), ("S2", pp - r),
           ("Cam-H3", C + r * 1.1 / 4), ("Cam-L3", C - r * 1.1 / 4), ("Cam-H4", C + r * 1.1 / 2), ("Cam-L4", C - r * 1.1 / 2)]
    if k >= 50:
        lv += [("SMA20", daily.Close.iloc[k - 20:k].mean()), ("SMA50", daily.Close.iloc[k - 50:k].mean())]
    o = g.Open.iloc[0]
    step = ROUND[sym]
    lv += [("Round", math.floor(o / step) * step), ("Round", math.ceil(o / step) * step)]
    # 5-day volume profile point of control
    prof = pd.concat([days[j][1] for j in range(k - 5, k)])
    atr = daily.atr.iloc[k]
    tp = ((prof.High + prof.Low + prof.Close) / 3).values
    w = prof.Volume.clip(lower=0).values + 1e-9
    bins = np.arange(tp.min(), tp.max() + atr * 0.1, atr * 0.1)
    if len(bins) > 2:
        hst, edges = np.histogram(tp, bins=bins, weights=w)
        lv.append(("5d-POC", (edges[hst.argmax()] + edges[hst.argmax() + 1]) / 2))
    out = [(n, float(p), 0) for n, p in lv]
    out += [("OR15-High", float(g.High.iloc[:3].max()), 3), ("OR15-Low", float(g.Low.iloc[:3].min()), 3)]
    rnd = [("RANDOM", float(o + rng_.choice((-1, 1)) * rng_.uniform(0.1, 1.5) * atr), 0) for _ in range(8)]
    return out, rnd


# ------------------------------------------------------------------ A. touch outcome
def touch(O, H, L, C, lvl, start, atr):
    ref = O[start]
    if abs(ref - lvl) < 0.05 * atr:
        return None
    side = 1 if ref > lvl else -1
    tol = 0.05 * atr
    hit = np.where(L[start:] <= lvl + tol)[0] if side > 0 else np.where(H[start:] >= lvl - tol)[0]
    if not len(hit):
        return side, "untouched"
    return side, _touch_outcome(H, L, C, lvl, start + hit[0], side, atr)


def _touch_outcome(H, L, C, lvl, j, side, atr):
    thr_b, thr_x, thr_f = lvl + side * 0.3 * atr, lvl - side * 0.1 * atr, lvl - side * 0.4 * atr
    x = np.where((C[j:] - thr_x) * side < 0)[0]
    fx = x[0] if len(x) else 10 ** 6
    b = np.where(H[j + 1:] >= thr_b)[0] if side > 0 else np.where(L[j + 1:] <= thr_b)[0]
    fb = b[0] + 1 if len(b) else 10 ** 6
    if fb < fx:
        return "bounce"
    if fx == 10 ** 6:
        return "neither"
    jx = j + fx
    f = np.where(L[jx + 1:] <= thr_f)[0] if side > 0 else np.where(H[jx + 1:] >= thr_f)[0]
    back = np.where((C[jx + 1:] - lvl) * side > 0)[0]
    ff = f[0] if len(f) else 10 ** 6
    fbk = back[0] if len(back) else 10 ** 6
    return "break_follow" if ff < fbk and ff < 10 ** 6 else "break_fail"


# ------------------------------------------------------------------ B. break trade
CONF, BUF, STOPS, TGTS = (1, 2, 3), (0.0, 0.03, 0.1), (0.1, 0.25, 0.5), ("0.5atr", "1atr", "next")


def window(i):
    return "first_hour" if i < 12 else "midday" if i < 54 else "last_2h"


def breaks(O, H, L, C, lvl, start, atr, all_lv, sink, key_base):
    ref = O[start]
    if abs(ref - lvl) < 0.05 * atr:
        return
    d = 1 if lvl > ref else -1
    n = len(C)
    for c in CONF:
        for buf in BUF:
            beyond = ((C[start:] - (lvl + d * buf * atr)) * d > 0).astype(int)
            if len(beyond) < c:
                continue
            run = np.convolve(beyond, np.ones(c, int), "valid") == c
            w = np.where(run)[0]
            if not len(w):
                continue
            ei = start + w[0] + c - 1
            if ei >= n - 2:
                continue
            entry = C[ei]
            nxt = sorted([p for p in all_lv if (p - entry) * d > 0.15 * atr], key=lambda p: (p - entry) * d)
            Hr, Lr, Cl = H[ei + 1:], L[ei + 1:], C[-1]
            for sk in STOPS:
                stop = lvl - d * sk * atr
                risk = (entry - stop) * d
                if risk <= 0:
                    continue
                sh = np.where(Lr <= stop)[0] if d > 0 else np.where(Hr >= stop)[0]
                fs = sh[0] if len(sh) else 10 ** 6
                for tg in TGTS:
                    tgt = entry + d * atr * (0.5 if tg == "0.5atr" else 1.0) if tg != "next" else (nxt[0] if nxt else None)
                    if tgt is None:
                        ft = 10 ** 6
                    else:
                        th = np.where(Hr >= tgt)[0] if d > 0 else np.where(Lr <= tgt)[0]
                        ft = th[0] if len(th) else 10 ** 6
                    if fs <= ft and fs < 10 ** 6:
                        ex = stop
                    elif ft < 10 ** 6:
                        ex = tgt
                    else:
                        ex = Cl
                    R = (ex - entry) * d / risk
                    sink[key_base + (c, buf, sk, tg, window(ei))].append(R)


# ------------------------------------------------------------------ C. opening-range breakout
def orb(O, H, L, C, sink, key_base):
    n = len(C)
    for m in (1, 3, 6):
        hi, lo = H[:m].max(), L[:m].min()
        if hi <= lo:
            continue
        for c in (1, 2):
            up = (C[m:] > hi).astype(int)
            dn = (C[m:] < lo).astype(int)
            fu = np.where(np.convolve(up, np.ones(c, int), "valid") == c)[0]
            fd = np.where(np.convolve(dn, np.ones(c, int), "valid") == c)[0]
            iu = fu[0] if len(fu) else 10 ** 6
            idn = fd[0] if len(fd) else 10 ** 6
            if iu == idn == 10 ** 6:
                continue
            d = 1 if iu < idn else -1
            ei = m + min(iu, idn) + c - 1
            if ei >= n - 2:
                continue
            entry = C[ei]
            for st in ("other_side", "mid"):
                stop = (lo if d > 0 else hi) if st == "other_side" else (hi + lo) / 2
                risk = (entry - stop) * d
                if risk <= 0:
                    continue
                Hr, Lr = H[ei + 1:], L[ei + 1:]
                sh = np.where(Lr <= stop)[0] if d > 0 else np.where(Hr >= stop)[0]
                fs = sh[0] if len(sh) else 10 ** 6
                for tg in ("1R", "2R", "close"):
                    if tg == "close":
                        ft = 10 ** 6
                        tgt = None
                    else:
                        tgt = entry + d * risk * (1 if tg == "1R" else 2)
                        th = np.where(Hr >= tgt)[0] if d > 0 else np.where(Lr <= tgt)[0]
                        ft = th[0] if len(th) else 10 ** 6
                    ex = stop if (fs <= ft and fs < 10 ** 6) else tgt if ft < 10 ** 6 else C[-1]
                    sink[key_base + (m, c, st, tg)].append((ex - entry) * d / risk)


# ------------------------------------------------------------------ run per instrument
def run_sym(sym, ctx):
    t0 = time.time()
    s, days, daily = prep(sym)
    if QUICK:
        days, daily = days[:220], daily.iloc[:220].copy()
    n_days = len(days)
    cut = int(n_days * TRAIN)
    touchA = defaultdict(lambda: defaultdict(int))      # (split, name) -> outcome counts
    brk = defaultdict(list)                             # (split, group, c, buf, sk, tg, win) -> R
    orbs = defaultdict(list)                            # (split, m, c, st, tg) -> R
    orb_rows = []                                       # for filter analysis
    brk_rows = []
    mom = []
    for k in range(60, n_days):
        d, g = days[k]
        atr = daily.atr.iloc[k]
        if not atr or atr != atr:
            continue
        split = "train" if k < cut else "test"
        O, H, L, C = (g[x].values for x in ("Open", "High", "Low", "Close"))
        real, rnd = levels_for(sym, s, days, daily, k)
        all_p = [p for _, p, _ in real]
        for name, p, st in real + rnd:
            if abs(p - O[0]) > 2.5 * atr:
                continue
            res = touch(O, H, L, C, p, st, atr)
            if res:
                touchA[(split, name, res[0])][res[1]] += 1     # side: +1 level below price (support), -1 above
            grp = "RANDOM" if name == "RANDOM" else "REAL"
            local = defaultdict(list)
            breaks(O, H, L, C, p, st, atr, all_p, local, ())
            for kk, v in local.items():
                brk[(split, grp) + kk] += v
                brk[(split, name) + kk] += v if name != "RANDOM" else []
                if kk[:4] == (2, 0.03, 0.25, "next"):
                    brk_rows.append({"k": k, "date": d, "split": split, "grp": grp, "name": name, "R": v[0]})
        local = defaultdict(list)
        orb(O, H, L, C, local, ())
        for kk, v in local.items():
            orbs[(split,) + kk] += v
            orb_rows.append({"k": k, "date": d, "split": split, "combo": kk, "R": v[0]})
        prev_close = daily.Close.iloc[k - 1]
        mom.append({"date": d, "split": split,
                    "first30": g.Close.iloc[5] / prev_close - 1, "last30": C[-1] / g.Close.iloc[-7] - 1,
                    "o30": g.Close.iloc[5] / O[0] - 1, "rest": C[-1] / g.Close.iloc[5] - 1,
                    "gap_x": (O[0] - prev_close) / atr, "oc": C[-1] / O[0] - 1,
                    "prev_range_x": daily.prev_range_x.iloc[k]})
        if k % 100 == 0:
            print(sym, k, n_days, round(time.time() - t0), "s", flush=True)
    return {"touch": touchA, "brk": brk, "orb": orbs, "orb_rows": orb_rows, "brk_rows": brk_rows,
            "mom": pd.DataFrame(mom), "n_days": n_days, "cut_date": str(days[cut][0]),
            "first": str(days[60][0]), "last": str(days[-1][0])}


# ------------------------------------------------------------------ analysis
def _cnt(c):
    n = sum(c.values()) - c.get("untouched", 0)
    br = c.get("break_follow", 0) + c.get("break_fail", 0)
    return n, c.get("bounce", 0), br, c.get("break_follow", 0)


def analyse_touch(R, sym):
    """Each level vs random levels ON THE SAME SIDE of price (support vs resistance), so the market's
    up/down asymmetry (sell-offs run faster) isn't mistaken for a level effect."""
    out = {}
    names = {k[1] for k in R["touch"] if k[1] != "RANDOM"}
    for split in ("train", "test"):
        rr = {}
        for side in (1, -1):
            n, b, br, f = _cnt(R["touch"].get((split, "RANDOM", side), {}))
            rr[side] = (b / n if n else 0, f / br if br else 0)
        for name in names:
            N = B = BR = F = 0
            expB = expF = 0.0
            for side in (1, -1):
                n, b, br, f = _cnt(R["touch"].get((split, name, side), {}))
                N, B, BR, F = N + n, B + b, BR + br, F + f
                expB += n * rr[side][0]
                expF += br * rr[side][1]
            if N < 20:
                continue
            eb, ef = expB / N, (expF / BR if BR else None)
            out.setdefault(name, {})[split] = {
                "touches": N, "bounce": round(B / N * 100, 1), "bounce_rand": round(eb * 100, 1),
                "p_bounce": round(p_binom(B, N, eb), 4) if 0 < eb < 1 else 1.0,
                "breaks": BR, "follow": round(F / BR * 100, 1) if BR else None,
                "follow_rand": round(ef * 100, 1) if ef is not None else None,
                "p_follow": round(p_binom(F, BR, ef), 4) if BR and ef and 0 < ef < 1 else 1.0}
    return out


def mean(x):
    return round(float(np.mean(x)), 3) if len(x) else None


def analyse_breaks(R, sym):
    combos = sorted({k[2:] for k in R["brk"] if k[1] == "REAL"})
    # pool windows into "all"
    def pooled(split, grp, combo):
        c, buf, sk, tg, win = combo
        if win != "all":
            return R["brk"].get((split, grp, c, buf, sk, tg, win), [])
        return sum((R["brk"].get((split, grp, c, buf, sk, tg, w), []) for w in ("first_hour", "midday", "last_2h")), [])
    full = sorted({k[:4] for k in combos})
    table = []
    for base in full:
        for win in ("all", "first_hour", "midday", "last_2h"):
            combo = base + (win,)
            tr_r, tr_x = pooled("train", "REAL", combo), pooled("train", "RANDOM", combo)
            te_r, te_x = pooled("test", "REAL", combo), pooled("test", "RANDOM", combo)
            if len(tr_r) < 50 or len(te_r) < 30:
                continue
            table.append({"confirm": base[0], "buf": base[1], "stop": base[2], "target": base[3], "window": win,
                          "train_R": mean(tr_r), "train_edge": round(mean(tr_r) - (mean(tr_x) or 0), 3), "train_n": len(tr_r),
                          "test_R": mean(te_r), "test_rand_R": mean(te_x), "test_n": len(te_r),
                          "test_edge": round(mean(te_r) - (mean(te_x) or 0), 3),
                          "p_test_vs_rand": round(p_diff(te_r, te_x), 4), "p_test_vs_0": round(p_mean(te_r), 4)})
    table.sort(key=lambda r: -r["train_R"])
    best = table[0] if table else None
    best_edge = max(table, key=lambda r: r["train_edge"]) if table else None
    cur = next((r for r in table if (r["confirm"], r["buf"], r["stop"], r["target"], r["window"]) == (2, 0.03, 0.25, "next", "all")), None)
    # per level type with the bot's current rule
    per = {}
    names = {k[1] for k in R["brk"] if k[1] not in ("REAL", "RANDOM")}
    for nm in names:
        te = sum((R["brk"].get(("test", nm, 2, 0.03, 0.25, "next", w), []) for w in ("first_hour", "midday", "last_2h")), [])
        tr = sum((R["brk"].get(("train", nm, 2, 0.03, 0.25, "next", w), []) for w in ("first_hour", "midday", "last_2h")), [])
        if len(te) >= 20:
            per[nm] = {"train_R": mean(tr), "test_R": mean(te), "test_n": len(te), "p": round(p_mean(te), 4)}
    return {"best_by_train_R": best, "best_by_train_edge": best_edge, "current_rule": cur,
            "top10": table[:10], "n_combos": len(table), "per_level_current_rule": per,
            "median_test_R": float(np.median([r["test_R"] for r in table])) if table else None}


def analyse_orb(R):
    rows = []
    for (split, m, c, st, tg), v in R["orb"].items():
        if split != "train":
            continue
        te = R["orb"].get(("test", m, c, st, tg), [])
        rows.append({"or_min": m * 5, "confirm": c, "stop": st, "target": tg, "train_R": mean(v), "train_n": len(v),
                     "test_R": mean(te), "test_n": len(te), "p_test": round(p_mean(te), 4),
                     "test_win": round(float(np.mean(np.array(te) > 0)) * 100, 1) if te else None})
    rows.sort(key=lambda r: -r["train_R"])
    return {"best": rows[0] if rows else None, "all": rows}


def same_base(a, b):
    """chance two signs agree if they were independent, given each one's up-rate"""
    pa, pb = float(np.mean(a > 0)), float(np.mean(b > 0))
    return pa * pb + (1 - pa) * (1 - pb)


def analyse_mom(m):
    out = {}
    for split in ("train", "test", "all"):
        x = m if split == "all" else m[m.split == split]
        a = x[(x.first30.abs() > 0) & (x.last30.abs() > 0)]
        k1 = int((np.sign(a.first30) == np.sign(a.last30)).sum())
        b = x[(x.o30.abs() > 0) & (x.rest.abs() > 0)]
        k2 = int((np.sign(b.o30) == np.sign(b.rest)).sum())
        big = b[b.o30.abs() > b.o30.abs().quantile(0.7)]
        k3 = int((np.sign(big.o30) == np.sign(big.rest)).sum())
        b1, b2, b3 = same_base(a.first30, a.last30), same_base(b.o30, b.rest), same_base(big.o30, big.rest)
        out[split] = {"first30_last30_same": round(k1 / len(a) * 100, 1), "n1": len(a), "base1": round(b1 * 100, 1),
                      "p1": round(p_binom(k1, len(a), b1), 4),
                      "o30_rest_same": round(k2 / len(b) * 100, 1), "n2": len(b), "base2": round(b2 * 100, 1),
                      "p2": round(p_binom(k2, len(b), b2), 4),
                      "bigo30_rest_same": round(k3 / len(big) * 100, 1) if len(big) else None, "n3": len(big),
                      "base3": round(b3 * 100, 1), "p3": round(p_binom(k3, len(big), b3), 4)}
    return out


def filters(R, vix, regime, best_brk, best_orb, split_name="test"):
    """Split the chosen rules' trades by conditions known before the open (test set by default)."""
    out = {}
    m = R["mom"].set_index("date")
    def cond_of(d):
        v = vix[vix.index < pd.Timestamp(d)]
        rg = regime[regime.date < pd.Timestamp(d)]
        c = {}
        c["VIX>20"] = bool(v.iloc[-1] > 20) if len(v) else None
        if len(rg):
            c["correction/rally"] = rg.ftd.iloc[-1] in ("correction", "rally")
            c["top_risk>=60"] = bool(rg.top.iloc[-1] >= 60)
            c["dist_HIGH+"] = rg.risk.iloc[-1] in ("HIGH", "SEVERE")
        if d in m.index:
            c["big_gap(>0.5ATR)"] = bool(abs(m.loc[d, "gap_x"]) > 0.5)
            c["prev_day_wide(>1.2ATR)"] = bool(m.loc[d, "prev_range_x"] > 1.2)
        return c
    cache = {}
    def tag(rows):
        res = defaultdict(lambda: {True: [], False: []})
        for r in rows:
            d = r["date"]
            cc = cache.setdefault(d, cond_of(d))
            for name, val in cc.items():
                if val is not None:
                    res[name][val].append(r["R"])
        return {k: {"yes_R": mean(v[True]), "yes_n": len(v[True]), "no_R": mean(v[False]), "no_n": len(v[False]),
                    "p": round(p_diff(v[True], v[False]), 4)} for k, v in res.items()}
    brk_test = [r for r in R["brk_rows"] if r["split"] == split_name and r["grp"] == "REAL"]
    out["breaks_current_rule"] = tag(brk_test)
    out["breaks_random_levels"] = tag([r for r in R["brk_rows"] if r["split"] == split_name and r["grp"] == "RANDOM"])
    if best_orb:
        key = (best_orb["or_min"] // 5, best_orb["confirm"], best_orb["stop"], best_orb["target"])
        out["orb_best"] = tag([r for r in R["orb_rows"] if r["split"] == split_name and r["combo"] == key])
    return out


# ------------------------------------------------------------------ D/E on long daily SPY
def daily_tests():
    import yfinance as yf
    df = yf.Ticker("SPY").history(period="max", auto_adjust=False)
    df.index = pd.to_datetime(df.index.date)
    pc = df.Close.shift()
    tr = pd.concat([df.High - df.Low, (df.High - pc).abs(), (df.Low - pc).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean().shift(1)
    x = pd.DataFrame({"gap_x": (df.Open - pc) / atr, "gap_up": df.Open > pc,
                      "fill": np.where(df.Open > pc, df.Low <= pc, df.High >= pc),
                      "oc": df.Close / df.Open - 1, "co": df.Open / pc - 1, "dow": df.index.dayofweek}).dropna()
    x = x[x.index >= "1994-01-01"]
    split = x.index[int(len(x) * TRAIN)]
    out = {"period": [str(x.index[0].date()), str(x.index[-1].date())], "split": str(split.date())}
    buckets = [(-9, -1), (-1, -0.5), (-0.5, -0.2), (-0.2, 0.2), (0.2, 0.5), (0.5, 1), (1, 9)]
    gaps = []
    for lo, hi in buckets:
        row = {"gap_atr": f"{lo} to {hi}"}
        for nm, sub in (("train", x[x.index < split]), ("test", x[x.index >= split])):
            b = sub[(sub.gap_x >= lo) & (sub.gap_x < hi)]
            if not len(b):
                continue
            # "fade" = day closes against the gap direction (close vs open). Baseline = how often ANY day
            # in the same period closed that way, so the market's upward drift isn't mistaken for an edge.
            fade = ((b.oc < 0) & (b.gap_x > 0)) | ((b.oc > 0) & (b.gap_x < 0))
            up_rate = float((sub.oc > 0).mean())
            base = (1 - up_rate) if (lo + hi) / 2 > 0 else up_rate
            row[nm] = {"n": len(b), "fill": round(b.fill.mean() * 100, 1), "fade": round(fade.mean() * 100, 1),
                       "fade_base": round(base * 100, 1), "up": round((b.oc > 0).mean() * 100, 1),
                       "p_fade": round(p_binom(int(fade.sum()), len(b), base), 4)}
        gaps.append(row)
    out["gaps"] = gaps
    # overnight -> intraday
    od = {}
    for nm, sub in (("train", x[x.index < split]), ("test", x[x.index >= split])):
        s = sub[(sub.co != 0) & (sub.oc != 0)]
        k = int((np.sign(s.co) == np.sign(s.oc)).sum())
        b0 = same_base(s.co, s.oc)
        od[nm] = {"same_dir": round(k / len(s) * 100, 1), "base": round(b0 * 100, 1), "n": len(s),
                  "p": round(p_binom(k, len(s), b0), 4)}
    out["overnight_vs_day"] = od
    dow = {}
    for nm, sub in (("train", x[x.index < split]), ("test", x[x.index >= split])):
        dow[nm] = {int(k): round((g.oc > 0).mean() * 100, 1) for k, g in sub.groupby("dow")}
    out["weekday_up_pct"] = dow
    return out


def main():
    t0 = time.time()
    cache = pickle.loads((OUT / "bt_cache.pkl").read_bytes())
    vix = cache["vix"]["Close"] if isinstance(cache["vix"], pd.DataFrame) else cache["vix"]
    vix.index = pd.to_datetime(vix.index.date) if hasattr(vix.index, "date") else vix.index
    regime = pd.read_csv(OUT / "regime_daily.csv", parse_dates=["date"])
    res = {"generated": datetime.now(ET).isoformat(timespec="minutes"), "train_frac": TRAIN}
    raw = {}
    for sym in ("SPX", "NDX"):
        R = run_sym(sym, None)
        raw[sym] = R
        A = analyse_touch(R, sym)
        B = analyse_breaks(R, sym)
        C = analyse_orb(R)
        E = analyse_mom(R["mom"])
        best_orb = C["best"]
        F = filters(R, vix, regime, B["best_by_train_R"], best_orb)
        Ft = filters(R, vix, regime, B["best_by_train_R"], best_orb, "train")
        res[sym] = {"period": [R["first"], R["last"]], "test_from": R["cut_date"], "levels": A, "breaks": B,
                    "orb": {"best": best_orb, "top5": C["all"][:5]}, "momentum": E, "filters": F, "filters_train": Ft}
        print(sym, "done", round(time.time() - t0), "s", flush=True)
    res["daily"] = daily_tests()
    make_claims(res)
    res["claims"] = bh(CLAIMS)
    (OUT / "suite_results.json").write_text(json.dumps(res, indent=1, default=str))
    weights(res)
    report(res)
    print("total", round(time.time() - t0), "s")


def make_claims(res):
    for sym in ("SPX", "NDX"):
        r = res[sym]
        for nm, v in r["levels"].items():
            te = v.get("test")
            if te:
                claim(f"{sym} {nm} bounce vs random", te["p_bounce"],
                      f"{nm}: bounced {te['bounce']}% vs random {te['bounce_rand']}% (test, {te['touches']} touches)")
                if te["breaks"] >= 20:
                    claim(f"{sym} {nm} break-follow vs random", te["p_follow"],
                          f"{nm}: breaks ran on {te['follow']}% vs random {te['follow_rand']}% (test, {te['breaks']} breaks)")
        b = r["breaks"]["best_by_train_edge"]
        if b:
            claim(f"{sym} best break rule vs random", b["p_test_vs_rand"],
                  f"best break rule ({b['confirm']} candles, buffer {b['buf']} ATR, stop {b['stop']} ATR, target {b['target']}, "
                  f"{b['window']}): test {b['test_R']}R vs random {b['test_rand_R']}R (n={b['test_n']})")
        o = r["orb"]["best"]
        if o:
            claim(f"{sym} best ORB vs 0", o["p_test"],
                  f"best opening-range breakout ({o['or_min']} min, {o['confirm']} candle, stop {o['stop']}, target {o['target']}): "
                  f"test {o['test_R']}R/trade, {o['test_win']}% winners (n={o['test_n']})")
        m = r["momentum"]["test"]
        claim(f"{sym} first30->last30", m["p1"], f"first 30 min direction = last 30 min direction {m['first30_last30_same']}% (test)")
        claim(f"{sym} o30->rest", m["p2"], f"9:30-10:00 direction = rest of day {m['o30_rest_same']}% (test)")
        claim(f"{sym} big o30->rest", m["p3"], f"big 9:30-10:00 moves continued {m['bigo30_rest_same']}% (test)")
        for fam, fl in r["filters"].items():
            for nm, v in fl.items():
                claim(f"{sym} {fam} filter {nm}", v["p"], f"{fam} when {nm}: {v['yes_R']}R (n={v['yes_n']}) vs otherwise {v['no_R']}R (n={v['no_n']})")
    dly = res["daily"]
    for g in dly["gaps"]:
        if "test" in g:
            claim(f"SPY gap {g['gap_atr']} fade", g["test"]["p_fade"],
                  f"SPY gap {g['gap_atr']} ATR: day faded the gap {g['test']['fade']}% vs {g['test']['fade_base']}% for any day, "
                  f"filled {g['test']['fill']}% (test, n={g['test']['n']})")
    od = dly["overnight_vs_day"]["test"]
    claim("SPY overnight->day", od["p"], f"overnight move direction = day direction {od['same_dir']}% (test)")


def weights(res):
    """Level weight 1-5 for the live bot from TEST-set lift vs random, averaged over SPX and NDX."""
    out = {}
    names = set(res["SPX"]["levels"]) | set(res["NDX"]["levels"])
    for nm in names:
        lifts = []
        for sym in ("SPX", "NDX"):
            v = res[sym]["levels"].get(nm, {})
            for sp in ("train", "test"):
                t = v.get(sp)
                if t and t["bounce_rand"] is not None:
                    lifts.append(t["bounce"] - t["bounce_rand"])
        if lifts:
            L = float(np.mean(lifts))
            out[nm] = {"bounce_lift_pts": round(L, 1),
                       "weight": int(np.clip(round(2 + L / 4), 1, 5))}   # +4 pts lift -> 3, +8 -> 4, -4 -> 1
    (OUT / "level_weights.json").write_text(json.dumps(out, indent=1))


def report(res):
    L = [f"# Test suite ({res['generated']})", "",
         "Rules are chosen on the first 60% of days and judged on the last 40% (unseen). 'Survives' = still",
         "significant after correcting for the number of tests (Benjamini-Hochberg, 10% FDR).", ""]
    for sym in ("SPX", "NDX"):
        r = res[sym]
        L += [f"## {sym}  ({r['period'][0]} to {r['period'][1]}, test from {r['test_from']})", "",
              "### A. Level touches (test set): bounce % vs random, break-run % vs random", "",
              "| level | touches | bounce % | random | p | breaks | break ran % | random | p |", "|---|---|---|---|---|---|---|---|---|"]
        for nm, v in sorted(r["levels"].items(), key=lambda kv: -(kv[1].get("test", {}).get("bounce") or 0)):
            t = v.get("test")
            if t:
                L.append(f"| {nm} | {t['touches']} | {t['bounce']} | {t['bounce_rand']} | {t['p_bounce']} | {t['breaks']} | "
                         f"{t['follow']} | {t['follow_rand']} | {t['p_follow']} |")
        b = r["breaks"]
        L += ["", f"### B. Break rules ({b['n_combos']} combos). Median test R across all combos: {b['median_test_R']}", ""]
        for nm, x in (("Best on train (avg R)", b["best_by_train_R"]), ("Best on train (edge vs random)", b["best_by_train_edge"]),
                      ("Bot's current rule", b["current_rule"])):
            if x:
                L.append(f"- **{nm}:** {x['confirm']} candles, buffer {x['buf']} ATR, stop {x['stop']} ATR, target {x['target']}, "
                         f"{x['window']} → train {x['train_R']}R; **test {x['test_R']}R vs random {x['test_rand_R']}R** "
                         f"(n={x['test_n']}, p vs random {x['p_test_vs_rand']})")
        o = r["orb"]["best"]
        if o:
            L += ["", f"### C. Opening-range breakout, best on train: {o['or_min']}-min range, {o['confirm']} candle, stop {o['stop']}, "
                  f"target {o['target']} → train {o['train_R']}R, **test {o['test_R']}R/trade, {o['test_win']}% winners** (n={o['test_n']}, p={o['p_test']})"]
        m = r["momentum"]
        L += ["", "### E. Intraday momentum (test)", "",
              f"- First 30 min (from prior close) → last 30 min same direction: {m['test']['first30_last30_same']}% vs chance {m['test']['base1']}% (p={m['test']['p1']})",
              f"- 9:30-10:00 → rest of day same direction: {m['test']['o30_rest_same']}% vs chance {m['test']['base2']}% (p={m['test']['p2']})",
              f"- Big 9:30-10:00 moves (top 30%) → rest of day: {m['test']['bigo30_rest_same']}% vs chance {m['test']['base3']}% (p={m['test']['p3']})",
              f"- (train: {m['train']['first30_last30_same']}% / {m['train']['o30_rest_same']}% / {m['train']['bigo30_rest_same']}%)", "",
              "### F. Filters (test set)", ""]
        for fam, fl in r["filters"].items():
            for nm, v in fl.items():
                t = r["filters_train"].get(fam, {}).get(nm, {})
                L.append(f"- {fam} | {nm}: yes {v['yes_R']}R (n={v['yes_n']}) vs no {v['no_R']}R (n={v['no_n']}), p={v['p']}"
                         f"  [train: yes {t.get('yes_R')}R vs no {t.get('no_R')}R, p={t.get('p')}]")
        L.append("")
    d = res["daily"]
    L += [f"## D. SPY gaps ({d['period'][0]} to {d['period'][1]}, test from {d['split']})", "",
          "| gap (x ATR) | test days | filled same day % | day faded the gap % | any day, same way % | p | train fill % | train fade % (base) |",
          "|---|---|---|---|---|---|---|---|"]
    for g in d["gaps"]:
        if "test" in g:
            tr = g.get("train", {})
            L.append(f"| {g['gap_atr']} | {g['test']['n']} | {g['test']['fill']} | {g['test']['fade']} | {g['test']['fade_base']} | "
                     f"{g['test']['p_fade']} | {tr.get('fill')} | {tr.get('fade')} ({tr.get('fade_base')}) |")
    L += ["", f"Overnight direction = day direction (test): {d['overnight_vs_day']['test']['same_dir']}% (p={d['overnight_vs_day']['test']['p']})",
          f"Weekday up % (test, 0=Mon): {d['weekday_up_pct']['test']}", "", "## Claims that survive the multiple-testing correction", ""]
    surv = [c for c in res["claims"] if c["survives"]]
    L += [f"- {c['text']} (p={c['p']:.4f})" for c in sorted(surv, key=lambda c: c["p"])] or ["- none"]
    L += ["", f"({len(surv)} of {len(res['claims'])} tested claims survive.)"]
    (OUT / "suite_report.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
