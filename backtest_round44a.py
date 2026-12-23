"""Round 44 test A: the STRONG level-break signal traded with 0DTE options (real ThetaData bid/ask, 5-min).
See history/preregistered_round44.md. Writes history/long/r44a_trades.pkl."""
import math
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

import backtest_round22 as R22

ROOT = Path(__file__).resolve().parent
M = pickle.loads((ROOT / "history" / "breakscore_model.pkl").read_bytes())
FEE = 0.0003                      # $0.03 per contract per side, in option-price units
ETF = {"SPX": "SPY", "NDX": "QQQ", "RUT": "IWM", "DOW": "DIA"}
T = lambda s: pd.Timestamp(s).time()


def events(m, start="2022-01-01", end="2026-12-11"):
    """Round 42 break events (same rules as build_breaks.py) with bar times and exit triggers."""
    vix = yf.Ticker("^VIX").history(start="2014-06-01").Open
    vix.index = pd.to_datetime(vix.index.date)
    b = R22.load(m).tz_convert("America/New_York").tz_localize(None)
    b = b[(b.index.time >= T("09:30")) & (b.index.time < T("16:00"))]
    b["d"] = b.index.normalize()
    days = R22.days_table(m)
    dc = b.groupby("d").Close.last()
    sma20, sma200 = dc.rolling(20).mean().shift(1), dc.rolling(200).mean().shift(1)
    rows = []
    for day, g in b[(b.d >= start) & (b.d <= end)].groupby("d"):
        if day not in days.index or len(g) < 70:
            continue
        dd = days.loc[day]
        atr = float(dd.atr)
        if not np.isfinite(atr) or atr <= 0:
            continue
        o = float(g.Open.iloc[0])
        orb = g[g.index.time < T("10:00")]
        lv = {("PD", 1): float(dd.prev_high), ("PD", -1): float(dd.prev_low),
              ("OR", 1): float(orb.High.max()), ("OR", -1): float(orb.Low.min())}
        C, H, L = g.Close.values, g.High.values, g.Low.values
        tms = g.index
        buf = 0.03 * atr
        for (typ, sd), lvl in lv.items():
            if not np.isfinite(lvl):
                continue
            if sd * (o - lvl) > 0 and typ == "PD":
                continue
            beyond = sd * (C - lvl) > buf
            for i in range(1, len(C)):
                t = tms[i]
                if t.time() < T("10:00") or t.time() > T("15:00"):
                    continue
                if not (beyond[i] and beyond[i - 1] and not (i >= 2 and beyond[i - 2])):
                    continue
                tgt = lvl + sd * 0.5 * atr
                push, k_push, k_fail = False, None, None
                for k in range(i + 1, len(C)):
                    if tms[k].time() > T("15:55"):
                        break
                    if sd * ((H[k] if sd > 0 else L[k]) - tgt) >= 0:
                        push, k_push = True, k
                        break
                    if sd * (C[k] - lvl) < 0:
                        k_fail = k
                        break
                k_inv = next((k for k in range(i + 1, len(C)) if tms[k].time() <= T("15:55") and sd * (C[k] - lvl) < 0), None)
                k_ride = None
                if push:
                    k_ride = next((k for k in range(k_push + 1, len(C)) if tms[k].time() <= T("15:55") and sd * (C[k] - tgt) < 0), None)
                px = C[i]
                hi, lo = H[: i + 1].max(), L[: i + 1].min()
                other = lv[("OR" if typ == "PD" else "PD", sd)]
                tt = lambda k: None if k is None else tms[k] + pd.Timedelta(minutes=5)
                rows.append({
                    "mkt": m, "day": day, "type": typ, "side": sd, "push": push, "lvl": lvl, "atr": atr,
                    "t_entry": t + pd.Timedelta(minutes=5),
                    "t_e1": tt(k_push if push else k_fail), "t_inv": tt(k_inv), "t_ride": tt(k_ride) if push else tt(k_fail),
                    "f_hour": t.hour + t.minute / 60, "f_pd": float(typ == "PD"),
                    "f_gap": sd * float(dd.gap_atr), "f_from_open": sd * (px - o) / atr,
                    "f_z": sd * (px - float(dd.prev_close)) / atr, "f_rng": (hi - lo) / atr,
                    "f_last30": sd * (px - C[max(0, i - 6)]) / atr,
                    "f_prev_ret": sd * float(dd.prev_ret) / float(dd.atr_pct),
                    "f_prev_rng": float(dd.prev_range_atr), "f_atr_pct": float(dd.atr_pct),
                    "f_vix": float(vix.get(day, np.nan)),
                    "f_trend20": sd * (float(dc.shift(1).get(day, np.nan)) - float(sma20.get(day, np.nan))) / atr,
                    "f_above200": sd * np.sign(float(dc.shift(1).get(day, np.nan)) - float(sma200.get(day, np.nan))),
                    "f_both": float(np.isfinite(other) and sd * (px - other) > 0),
                    "f_lvl_dist": sd * (lvl - o) / atr})
                break
    d = pd.DataFrame(rows)
    d["f_side"] = d.side.astype(float)
    d["p"] = M["gbm"].predict(d[M["F"]].values.astype(float))
    d["strong"] = d.p >= M["thr"]
    return d


class Quotes:
    def __init__(self, etf, day):
        f = ROOT / "history" / "theta" / etf / f"q_{day:%Y-%m-%d}_{day:%Y-%m-%d}_5m.pkl"
        self.ok = f.exists()
        if not self.ok:
            return
        q = pd.read_pickle(f)
        if not len(q) or "bid" not in q.columns:
            self.ok = False
            return
        q = q[(q.bid > 0) | (q.ask > 0)].copy()
        q["hm"] = q.timestamp.str.slice(11, 16)
        q["right"] = q.right.str.upper()
        self.q = q.set_index(["hm", "strike", "right"])[["bid", "ask"]].sort_index()
        self.ok = len(q) > 0

    def spot(self, hm):
        try:
            s = self.q.loc[hm]
        except KeyError:
            return None
        s = s[(s.bid > 0) & (s.ask > 0)]
        try:
            c = s.xs("CALL", level="right")
            p = s.xs("PUT", level="right")
        except KeyError:
            return None
        k = c.index.intersection(p.index)
        if len(k) < 3:
            return None
        mid = (c.loc[k].bid + c.loc[k].ask) / 2 - (p.loc[k].bid + p.loc[k].ask) / 2
        return float(np.median(np.asarray(k) + mid.values))

    def strikes(self, hm, right):
        try:
            s = self.q.loc[hm].xs(right, level="right")
        except KeyError:
            return []
        return sorted(s[(s.bid > 0) & (s.ask > 0)].index)

    def px(self, hm, k, right, side):
        """bid or ask at hm; if missing, last quote within 10 minutes before."""
        for back in (0, 5, 10):
            h = (pd.Timestamp("2000-01-01 " + hm) - pd.Timedelta(minutes=back)).strftime("%H:%M")
            try:
                v = self.q.loc[(h, k, right)]
                return float(v[side])
            except KeyError:
                continue
        return None


def hm(ts):
    return min(ts.strftime("%H:%M"), "15:55") if ts is not None and not pd.isna(ts) else "15:55"


def trade(qs, r, entry_hm, exit_hm, otm=0):
    right = "CALL" if r.side > 0 else "PUT"
    S = qs.spot(entry_hm)
    ks = qs.strikes(entry_hm, right)
    if S is None or len(ks) < 3:
        return None
    i = int(np.argmin([abs(k - S) for k in ks]))
    i = min(max(i + (otm if r.side > 0 else -otm), 0), len(ks) - 1)
    K = ks[i]
    a = qs.px(entry_hm, K, right, "ask")
    if not a or a <= 0:
        return None
    if exit_hm <= entry_hm:
        exit_hm = entry_hm
    bid = qs.px(exit_hm, K, right, "bid")
    bid = 0.0 if bid is None else bid
    cost = a + FEE
    return {"ret": (max(bid - FEE, 0) - cost) / cost, "cost": a * 100, "K": K, "S": S}


def pstat(g, col="ret"):
    x = g.groupby("day")[col].mean()
    n = len(x)
    if n < 3 or x.std() == 0:
        return n, float("nan"), float("nan")
    t = x.mean() / x.std(ddof=1) * math.sqrt(n)
    return n, x.mean(), 0.5 * math.erfc(t / math.sqrt(2))


def line(lab, g, col="ret"):
    if not len(g):
        return f"{lab:34s} n0"
    r = g[col]
    nd, mu, p = pstat(g, col)
    pf = r[r > 0].sum() / max(-r[r < 0].sum(), 1e-9)
    h1, h2 = g[g.day < "2024-01-01"][col].mean(), g[g.day >= "2024-01-01"][col].mean()
    return (f"{lab:34s} n{len(g):4d} win {100*(r > 0).mean():3.0f}% mean {100*r.mean():+6.1f}% med {100*r.median():+6.1f}% "
            f"pf {pf:4.2f} cost ${g.cost.mean():4.0f} | 22-23 {100*h1:+6.1f}% 24-26 {100*h2:+6.1f}% | p {p:.4f}")


def build(mkts=("SPX", "NDX"), start="2022-01-01", end="2026-12-11"):
    out = []
    for m in mkts:
        d = events(m, start, end)
        etf = ETF[m]
        print(m, "events", len(d), "strong", int(d.strong.sum()), flush=True)
        cache = {}
        for _, r in d.iterrows():
            if r.day not in cache:
                cache[r.day] = Quotes(etf, r.day)
            qs = cache[r.day]
            if not qs.ok:
                continue
            e_hm = hm(r.t_entry)
            e5 = (r.t_entry + pd.Timedelta(minutes=5)).strftime("%H:%M")
            base = {"mkt": m, "etf": etf, "day": r.day, "type": r.type, "side": r.side, "strong": r.strong, "p": r.p,
                    "push": r.push, "entry": e_hm}
            variants = {"A1": (e_hm, hm(r.t_e1), 0), "A2": (e_hm, hm(r.t_e1), 1), "A3": (e_hm, hm(r.t_ride), 0),
                        "A4": (e_hm, hm(r.t_inv), 0), "A5": (min(e5, "15:55"), hm(r.t_e1), 0)}
            for v, (a, b, otm) in variants.items():
                x = trade(qs, r, a, b, otm)
                if x:
                    out.append({**base, "v": v, "exit": b, **x})
    return pd.DataFrame(out)


def main():
    t = build()
    t.to_pickle(R22.LONG / "r44a_trades.pkl")
    base = pd.read_pickle(R22.LONG / "breaks.pkl")
    base = base[(base.day >= "2022-01-01") & base.mkt.isin(["SPX", "NDX"])]
    print("check: breaks.pkl 2022+ SPX/NDX events", len(base))
    print("\n=== TEST A (sealed 2022-26, real 0DTE bid/ask) ===")
    for v, lab in (("A1", "A1 ATM, model exit (PRIMARY)"), ("A2", "A2 1 strike OTM"), ("A3", "A3 let winners ride"),
                   ("A4", "A4 exit only on invalidation"), ("A5", "A5 entry 5 min late")):
        g = t[t.v == v]
        print(line(lab + " STRONG", g[g.strong]))
        if v == "A1":
            for etf in ("SPY", "QQQ"):
                print(line(f"   {etf} only", g[g.strong & (g.etf == etf)]))
            print(line("   other (not strong) breaks", g[~g.strong]))
            s, o = g[g.strong].groupby("day").ret.mean(), g[~g.strong].groupby("day").ret.mean()
            z = (s.mean() - o.mean()) / math.sqrt(s.var() / len(s) + o.var() / len(o))
            print(f"   A6 strong minus other: {100*(s.mean()-o.mean()):+.1f} pts p {0.5*math.erfc(z/math.sqrt(2)):.4f}")
            for lo, hi in ((0.40, 0.4695), (0.4695, 0.55), (0.55, 0.65), (0.65, 1.0)):
                print(line(f"   GBM p {lo:.2f}-{hi:.2f}", g[(g.p >= lo) & (g.p < hi)]))
            for typ in ("PD", "OR"):
                print(line(f"   STRONG {typ} level", g[g.strong & (g.type == typ)]))
            for sd, nm in ((1, "up/calls"), (-1, "down/puts")):
                print(line(f"   STRONG {nm}", g[g.strong & (g.side == sd)]))
            g2 = g[g.strong].copy()
            g2["hour"] = g2.entry.str.slice(0, 2)
            for hr, gg in g2.groupby("hour"):
                print(line(f"   STRONG entry hour {hr}", gg))
            print("   STRONG push rate in traded set:", f"{100*g[g.strong].push.mean():.0f}%")


if __name__ == "__main__":
    main()
