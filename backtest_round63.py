"""Round 63: price-action confluence scan (SPY/QQQ/NVDA). Rules: history/preregistered_round63.md"""
import math
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

import backtest_round22 as R22

NY = "America/New_York"
COST = {"SPX": 0.0002, "NDX": 0.0002}
SETUPS = ["S1 PDH/PDL sweep-reclaim", "S2 failed OR break", "S3 OR breakout", "S4 VWAP reclaim",
          "S5 trend pullback to VWAP", "S6 fair value gap", "S7 PDH/PDL break-and-hold"]
CONF = ["C1 daily trend", "C2 gap same way", "C3 high rel. volume", "C4 before 11:30", "C5 S&P agrees (NVDA)"]
_D = {}


def days(m):
    if m in _D:
        return _D[m]
    b = R22.load(m)
    b.index = b.index.tz_convert(NY)
    t = b.index.strftime("%H:%M")
    b = b[(t >= "09:30") & (t <= "15:55") & (b.index.dayofweek < 5)]
    out = {}
    for d, g in b.groupby(b.index.date):
        if len(g) == 78 and g.index[0].strftime("%H:%M") == "09:30" and g.index[-1].strftime("%H:%M") == "15:55":
            out[pd.Timestamp(d)] = g[["Open", "High", "Low", "Close", "Volume"]].to_numpy(float)
    _D[m] = out
    return out


def vwap(a):
    tp = (a[:, 1] + a[:, 2] + a[:, 3]) / 3
    v = a[:, 4] if a[:, 4].sum() > 0 else np.ones(len(a))
    v = np.where(v > 0, v, 1e-9)
    return np.cumsum(tp * v) / np.cumsum(v)


def signals(a, pdh, pdl):
    """Return {(setup, dir): bar index of the signal} (first signal only, decided at bar close, window 09:45-14:30)."""
    o, h, l, c = a[:, 0], a[:, 1], a[:, 2], a[:, 3]
    vw = vwap(a)
    lo_win, hi_win = 3, 60
    sig = {}

    def put(k, i):
        if k not in sig and lo_win <= i <= hi_win:
            sig[k] = i
    # S1
    for d, lev in ((1, pdl), (-1, pdh)):
        swept = False
        for i in range(78):
            if (d == 1 and l[i] < lev) or (d == -1 and h[i] > lev):
                swept = True
            if swept and ((d == 1 and c[i] > lev) or (d == -1 and c[i] < lev)):
                if lo_win <= i <= hi_win:
                    put((0, d), i)
                    break
                if i > hi_win:
                    break
    orh, orl = h[:6].max(), l[:6].min()
    # S2
    for d in (1, -1):
        broke = False
        for i in range(6, hi_win + 1):
            if (d == 1 and l[i] < orl) or (d == -1 and h[i] > orh):
                broke = True
            if broke and ((d == 1 and c[i] > orl) or (d == -1 and c[i] < orh)):
                put((1, d), i)
                break
    # S3
    for d in (1, -1):
        for i in range(6, hi_win + 1):
            if (d == 1 and c[i] > orh) or (d == -1 and c[i] < orl):
                put((2, d), i)
                break
    # S4
    for d in (1, -1):
        if d * (c[11] - vw[11]) < 0:
            for i in range(12, hi_win + 1):
                if d * (c[i] - vw[i]) > 0:
                    put((3, d), i)
                    break
    # S5
    for d in (1, -1):
        if d * (c[11] - vw[11]) > 0 and d * (c[11] - o[0]) > 0:
            for i in range(12, hi_win + 1):
                touch = l[i] <= vw[i] if d == 1 else h[i] >= vw[i]
                if touch and d * (c[i] - vw[i]) > 0:
                    put((4, d), i)
                    break
    # S6 fair value gap
    for d in (1, -1):
        gaps = []
        done = False
        for k in range(2, hi_win + 1):
            for g in list(gaps):
                top, bot, entered = g
                if d == 1:
                    if c[k] < bot:
                        gaps.remove(g); continue
                    if l[k] <= top:
                        g[2] = True
                    if g[2] and c[k] > top and k >= lo_win:
                        put((5, d), k); done = True; break
                else:
                    if c[k] > bot:
                        gaps.remove(g); continue
                    if h[k] >= top:
                        g[2] = True
                    if g[2] and c[k] < top and k >= lo_win:
                        put((5, d), k); done = True; break
            if done:
                break
            if d == 1 and l[k] > h[k - 2]:
                gaps.append([l[k], h[k - 2], False])
            if d == -1 and h[k] < l[k - 2]:
                gaps.append([h[k], l[k - 2], False])
    # S7
    for d, lev in ((1, pdh), (-1, pdl)):
        for i in range(1, hi_win + 1):
            if d * (c[i] - lev) > 0 and d * (c[i - 1] - lev) > 0:
                put((6, d), i)
                break
    return sig, vw


def trades(m, ref=None):
    D = days(m)
    ks = sorted(D)
    cost = COST.get(m, 0.0004)
    closes = pd.Series([D[k][-1, 3] for k in ks], index=ks)
    sma20 = closes.rolling(20).mean()
    V = np.array([D[k][:, 4] for k in ks])
    relv = pd.DataFrame(V).rolling(20).mean().shift(1).to_numpy()
    R = days(ref) if ref else None
    rows = []
    for j in range(21, len(ks)):
        d, p = ks[j], ks[j - 1]
        if (d - p).days > 5:
            continue
        a, pa = D[d], D[p]
        pc = pa[-1, 3]
        if abs(a[0, 0] / pc - 1) > 0.25:
            continue
        sig, vw = signals(a, pa[:, 1].max(), pa[:, 2].min())
        rv = None
        if R is not None and d in R:
            rv = R[d][:, 3] - vwap(R[d])
        for (s, dr), i in sig.items():
            r = dr * (a[-1, 3] / a[i + 1, 0] - 1) - 2 * cost
            rows.append({"m": m, "day": d, "s": s, "dir": dr, "ret": r,
                         "c1": dr * (pc - sma20.iloc[j - 1]) > 0, "c2": dr * (a[0, 0] - pc) > 0,
                         "c3": bool(np.isfinite(relv[j, i]) and a[i, 4] > relv[j, i]), "c4": i <= 23,
                         "c5": (dr * rv[i] > 0) if rv is not None else np.nan})
    return pd.DataFrame(rows)


def cl(df):
    """Mean and one-sided p (mean>0), clustered by day."""
    n = len(df)
    if n < 10:
        return n, np.nan, np.nan
    m = df.ret.mean()
    s = (df.ret - m).groupby(df.day).sum()
    G = len(s)
    se = math.sqrt((s ** 2).sum() * G / max(G - 1, 1)) / n
    return n, m, 0.5 * math.erfc((m / se) / math.sqrt(2)) if se > 0 else np.nan


def diff(df, f):
    a, b = df[df[f] == True], df[df[f] == False]
    if len(a) < 10 or len(b) < 10:
        return np.nan, np.nan
    m1, m0 = a.ret.mean(), b.ret.mean()
    e = np.where(df[f] == True, (df.ret - m1) / len(a), -(df.ret - m0) / len(b))
    s = pd.Series(e, index=df.index).groupby(df.day).sum()
    se = math.sqrt((s ** 2).sum())
    return m1 - m0, 0.5 * math.erfc(((m1 - m0) / se) / math.sqrt(2))


def bh(ps):
    ps = np.asarray(ps, float)
    ok = np.isfinite(ps)
    out = np.full(len(ps), np.nan)
    idx = np.where(ok)[0]
    order = idx[np.argsort(ps[idx])]
    m = len(idx)
    adj = np.empty(m)
    prev = 1.0
    for r in range(m - 1, -1, -1):
        prev = min(prev, ps[order[r]] * m / (r + 1))
        adj[r] = prev
    out[order] = adj
    return out


def build():
    T = pd.concat([trades("SPX"), trades("NDX"), trades("NVDA", ref="SPX")], ignore_index=True)
    T.to_pickle(R22.LONG / "r63_trades.pkl")
    return T


def report(T):
    T["era"] = np.where(T.day < "2022-01-01", "LEARN", "SEALED")
    name = {"SPX": "SPY", "NDX": "QQQ", "NVDA": "NVDA"}
    print("Setup results, mean return per trade after costs (entry next bar open -> 15:55 close)")
    res = []
    for s in range(7):
        x = T[T.s == s]
        L, S = x[x.era == "LEARN"], x[x.era == "SEALED"]
        nl, ml, pl = cl(L)
        ns, ms, ps = cl(S)
        per = {name[m]: S[S.m == m].ret.mean() for m in ("SPX", "NDX", "NVDA")}
        res.append((s, ml, ms, ps, per, (S.ret > 0).mean(), S[S.ret > 0].ret.mean(), S[S.ret <= 0].ret.mean(), ns))
    adj = bh([r[3] for r in res])
    for (s, ml, ms, ps, per, w, aw, al, ns), a in zip(res, adj):
        ok = ms > 0 and a < 0.05 and ml > 0 and sum(v > 0 for v in per.values()) >= 2
        tick = " ".join(f"{k} {100*v:+.3f}" for k, v in per.items())
        print(f"{SETUPS[s]:28s} LEARN {100*ml:+.3f}% | SEALED n{ns:5d} {100*ms:+.3f}% p {ps:.3f} BH {a:.3f} win {100*w:.0f}% "
              f"(+{100*aw:.2f}/{100*al:.2f}) | {tick} -> {'PASS' if ok else 'fail'}")
    print("\nConfluences (SEALED with-minus-without, LEARN in brackets); BH over the grid")
    grid = []
    for s in range(7):
        for k, f in enumerate(["c1", "c2", "c3", "c4", "c5"]):
            x = T[T.s == s]
            if f == "c5":
                x = x[x.m == "NVDA"]
            dl, pl = diff(x[x.era == "LEARN"], f)
            ds, ps = diff(x[x.era == "SEALED"], f)
            grid.append((s, k, dl, ds, ps))
    adj = bh([g[4] for g in grid])
    for (s, k, dl, ds, ps), a in zip(grid, adj):
        flag = "CONFLUENCE" if (ds > 0 and dl > 0 and a < 0.05) else ""
        print(f"{SETUPS[s]:28s} {CONF[k]:22s} sealed {100*ds:+.3f} p {ps:.3f} BH {a:.3f} [learn {100*dl:+.3f}] {flag}")


if __name__ == "__main__":
    T = pd.read_pickle(R22.LONG / "r63_trades.pkl") if "cached" in sys.argv else build()
    report(T)
