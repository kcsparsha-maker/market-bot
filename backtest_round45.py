"""Round 45: tested share edges traded with 3x ETFs (E1-E4) and the pre-Fed 0DTE call (F).
See history/preregistered_round45.md."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

from fetch_overnight import nights, rsi2
from backtest_round44a import Quotes, FEE

ROOT = Path(__file__).resolve().parent
LONG = ROOT / "history" / "long"
SLIP = 0.0005
LEV = {"SPY": "UPRO", "QQQ": "TQQQ", "IWM": "TNA", "DIA": "UDOW"}
W0, W1 = "2013-01-01", "2026-12-10"


def px(sym, adj=False):
    for _ in range(3):
        d = yf.Ticker(sym).history(start="2011-06-01", auto_adjust=adj)
        if len(d):
            d.index = pd.to_datetime(d.index.date)
            return d
    raise RuntimeError(sym)


def pclust(r, days):
    x = pd.Series(np.asarray(r, float), index=pd.to_datetime(np.asarray(days))).groupby(level=0).mean()
    n = len(x)
    if n < 3 or x.std() == 0:
        return float("nan")
    t = x.mean() / x.std(ddof=1) * math.sqrt(n)
    return 0.5 * math.erfc(t / math.sqrt(2))


def line(lab, g, col="ret"):
    if not len(g):
        return f"{lab:36s} n0"
    r = g[col]
    h1, h2 = r[g.day < "2020-01-01"], r[g.day >= "2020-01-01"]
    return (f"{lab:36s} n{len(g):4d} win {100*(r > 0).mean():3.0f}% mean {100*r.mean():+6.2f}% worst {100*r.min():+6.1f}% "
            f"| 13-19 {100*h1.mean():+6.2f}% (n{len(h1)}) 20-26 {100*h2.mean():+6.2f}% (n{len(h2)}) | p {pclust(r, g.day):.4f}")


def main():
    P = {s: px(s) for s in list(LEV) + list(LEV.values())}
    out = {}
    # ---------------- E1 overnight
    rows = []
    for one in ("SPY", "QQQ"):
        n = nights(one, start="2011-06-01")
        lv = P[LEV[one]]
        o_next = lv.Open.shift(-1)
        r3 = (o_next * (1 - SLIP)) / (lv.Close * (1 + SLIP)) - 1
        r1 = P[one].Open.shift(-1) / P[one].Close - 1
        for d, rr in n.iterrows():
            if not (W0 <= str(d.date()) <= W1) or d not in r3.index or not np.isfinite(r3.get(d, np.nan)):
                continue
            rows.append({"fund": one, "day": d, "tier": rr.tier if isinstance(rr.tier, str) else "none", "ret": float(r3[d]), "ret1x": float(r1.get(d, np.nan))})
    e1 = pd.DataFrame(rows)
    sig = e1[e1.tier.isin(["STRONG", "GOOD"])]
    ctl = e1[e1.tier == "none"]
    print("=== E1 overnight selloff bounce, 3x ETF close -> next open ===")
    print(line("E1 STRONG+GOOD, UPRO+TQQQ (PRIMARY)", sig))
    for f in ("SPY", "QQQ"):
        print(line(f"   {LEV[f]} only", sig[sig.fund == f]))
    print(line("   STRONG only", sig[sig.tier == "STRONG"]))
    print(line("   random/other nights (control)", ctl))
    a, b = sig.groupby("day").ret.mean(), ctl.groupby("day").ret.mean()
    z = (a.mean() - b.mean()) / math.sqrt(a.var() / len(a) + b.var() / len(b))
    print(f"   signal minus control {100*(a.mean()-b.mean()):+.2f} pts, p {0.5*math.erfc(z/math.sqrt(2)):.5f}"
          f" | same nights 1x fund mean {100*sig.ret1x.mean():+.2f}% (ratio {sig.ret.mean()/sig.ret1x.mean():.2f}x)")
    out["e1"] = sig
    # ---------------- E2 dip-buy
    rows = []
    for one, three in LEV.items():
        c = P[one].Close
        s5, s200, r2 = c.rolling(5).mean(), c.rolling(200).mean(), rsi2(c)
        lc = P[three].Close
        idx = list(c.index)
        i = 0
        while i < len(idx):
            d = idx[i]
            if W0 <= str(d.date()) <= W1 and c.iloc[i] > s200.iloc[i] and r2.iloc[i] < 5 and d in lc.index:
                j = i + 1
                while j < len(idx) and not (c.iloc[j] > s5.iloc[j] or j - i >= 10):
                    j += 1
                if j >= len(idx):
                    break
                x = idx[j]
                if x in lc.index:
                    rows.append({"fund": one, "day": d, "exit": x, "strong": bool(r2.iloc[i] < 2),
                                 "ret": float(lc[x] * (1 - SLIP) / (lc[d] * (1 + SLIP)) - 1),
                                 "ret1x": float(c.iloc[j] / c.iloc[i] - 1)})
                i = j + 1
                continue
            i += 1
    e2 = pd.DataFrame(rows)
    print("\n=== E2 dip-buy (RSI2<5 above 200d) with 3x ETFs ===")
    print(line("E2 all 4 (PRIMARY)", e2))
    for f in LEV:
        print(line(f"   {LEV[f]}", e2[e2.fund == f]))
    print(line("   STRONG tier (RSI2<2)", e2[e2.strong]))
    print(f"   1x funds same trades mean {100*e2.ret1x.mean():+.2f}% (ratio {e2.ret.mean()/e2.ret1x.mean():.2f}x)")
    out["e2"] = e2
    # ---------------- E3 month-end
    spy_a, tlt_a = px("SPY", adj=True).Close, px("TLT", adj=True).Close
    up = P["UPRO"].Close
    rows = []
    s = spy_a[(spy_a.index >= "2012-12-01")]
    for (y, m), g in s.groupby([s.index.year, s.index.month]):
        if len(g) < 6:
            continue
        prev = spy_a[spy_a.index < g.index[0]]
        if not len(prev):
            continue
        p0 = prev.index[-1]
        sd, ed = g.index[-4], g.index[-1]
        gap = (spy_a[sd] / spy_a[p0] - 1) - (tlt_a[sd] / tlt_a[p0] - 1)
        if gap <= -0.0168 and W0 <= str(sd.date()) <= W1 and sd in up.index and ed in up.index:
            rows.append({"day": sd, "exit": ed, "ret": float(up[ed] * (1 - SLIP) / (up[sd] * (1 + SLIP)) - 1),
                         "ret1x": float(P["SPY"].Close[ed] / P["SPY"].Close[sd] - 1)})
    e3 = pd.DataFrame(rows)
    print("\n=== E3 month-end (SPY lagging TLT by 1.68%+) with UPRO ===")
    print(line("E3 UPRO last 3 sessions", e3))
    out["e3"] = e3
    # ---------------- E4 $300 account: overnight + day segments, equal split among open positions
    cal = P["SPY"].index[(P["SPY"].index >= W0) & (P["SPY"].index <= W1)]
    seg = []                                   # (date, 'N'ight after close d | 'D'ay session of d, instrument, cost)
    for _, r in out["e1"].iterrows():
        seg.append((r.day, "N", LEV[r.fund], 2 * SLIP))
    for _, r in pd.concat([out["e2"].assign(inst=out["e2"].fund.map(LEV)), out["e3"].assign(inst="UPRO")]).iterrows():
        ds = cal[(cal >= r.day) & (cal <= r.exit)]
        parts = []
        for k, d in enumerate(ds):
            if d != ds[-1]:
                parts.append([d, "N", r.inst, 0.0])
            if k > 0:
                parts.append([d, "D", r.inst, 0.0])
        if parts:
            parts[0][3] += SLIP
            parts[-1][3] += SLIP
            seg += [tuple(x) for x in parts]
    seg = pd.DataFrame(seg, columns=["d", "part", "inst", "cost"])
    ret_n = {i: P[i].Open.shift(-1) / P[i].Close - 1 for i in LEV.values()}
    ret_d = {i: P[i].Close / P[i].Open - 1 for i in LEV.values()}
    by = {k: g for k, g in seg.groupby(["d", "part"])}
    eq, curve, nseg = 300.0, [], 0
    for d in cal:
        for part in ("D", "N"):
            g = by.get((d, part))
            if g is None:
                continue
            rs = [(ret_n if part == "N" else ret_d)[i].get(d, np.nan) - c for i, c in zip(g.inst, g.cost)]
            rs = [x for x in rs if np.isfinite(x)]
            if rs:
                eq *= 1 + np.mean(rs)
                nseg += 1
        curve.append((d, eq))
    cv = pd.Series(dict(curve))
    dd = (cv / cv.cummax() - 1).min()
    yearly = (cv.groupby(cv.index.year).last() / pd.concat([pd.Series({cv.index[0].year: 300.0}), cv.groupby(cv.index.year).last().shift().dropna()]) - 1)
    yrs = (cv.index[-1] - cv.index[0]).days / 365.25
    print("\n=== E4 $300 account, all signals, 2013-2026 (3x ETFs) ===")
    print(f"final ${cv.iloc[-1]:,.0f} | CAGR {100*((cv.iloc[-1]/300)**(1/yrs)-1):.1f}%/yr | worst drawdown {100*dd:.0f}% | invested {nseg} half-sessions")
    print("yearly:", " ".join(f"{y}:{100*v:+.0f}%" for y, v in yearly.items()))
    for b in ("UPRO", "SPY", "TQQQ"):
        c = P[b].Close[(P[b].index >= W0) & (P[b].index <= W1)]
        if b == "SPY":
            c = spy_a[(spy_a.index >= W0) & (spy_a.index <= W1)]
        print(f"buy & hold {b}: final ${300*c.iloc[-1]/c.iloc[0]:,.0f} | CAGR {100*((c.iloc[-1]/c.iloc[0])**(1/yrs)-1):.1f}%/yr | worst drawdown {100*(c/c.cummax()-1).min():.0f}%")
    pd.to_pickle({"curve": cv, **out}, LONG / "r45_e.pkl")
    # ---------------- F pre-Fed 0DTE call 10:00 -> 13:55
    fomc = sorted(pd.Timestamp(d) for d in json.loads((LONG / "fomc_dates.json").read_text()))
    fomc = [d for i, d in enumerate(fomc) if not (i + 1 < len(fomc) and (fomc[i + 1] - d).days <= 1)]
    fset = set(fomc)
    rows = []
    for etf in ("SPY", "QQQ"):
        for f in sorted((ROOT / "history" / "theta" / etf).glob("q_*_5m.pkl")):
            a, b = f.name.split("_")[1:3]
            if a != b:
                continue
            day = pd.Timestamp(a)
            qs = Quotes(etf, day)
            if not qs.ok:
                continue
            S = qs.spot("10:00")
            ks = qs.strikes("10:00", "CALL")
            if S is None or not ks:
                continue
            K = min(ks, key=lambda k: abs(k - S))
            ask = qs.px("10:00", K, "CALL", "ask")
            bid = qs.px("13:55", K, "CALL", "bid")
            S2 = qs.spot("13:55")
            if not ask:
                continue
            cost = ask + FEE
            rows.append({"etf": etf, "day": day, "fomc": day in fset, "ret": (max((bid or 0) - FEE, 0) - cost) / cost,
                         "cost": ask * 100, "und": (S2 / S - 1) if S2 else np.nan})
    F = pd.DataFrame(rows)
    F.to_pickle(LONG / "r45_f.pkl")
    print("\n=== F pre-Fed: buy 0DTE ATM call 10:00, sell 13:55 ===")
    fm = F[F.fomc]
    def fl(lab, g):
        r = g.ret
        h1, h2 = r[g.day < "2023-01-01"].mean(), r[g.day >= "2023-01-01"].mean()
        return (f"{lab:30s} n{len(g):4d} win {100*(r > 0).mean():3.0f}% mean {100*r.mean():+6.1f}% med {100*r.median():+6.1f}% "
                f"cost ${g.cost.mean():4.0f} | 20-22 {100*h1:+6.1f}% 23-26 {100*h2:+6.1f}% | p {pclust(r, g.day):.4f} | und up {100*(g.und > 0).mean():.0f}%")
    print(fl("F FOMC days, both funds", fm))
    for etf in ("SPY", "QQQ"):
        print(fl(f"   {etf}", fm[fm.etf == etf]))
    print(fl("   control: all other days", F[~F.fomc]))


if __name__ == "__main__":
    main()
