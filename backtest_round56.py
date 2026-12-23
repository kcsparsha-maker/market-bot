"""Round 56: SVXY (short VIX futures ETF) timed by VIX term structure / variance premium. history/preregistered_round56.md"""
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

import backtest_round46 as R
import lever3x

ROOT = Path(__file__).resolve().parent
COST = 0.001
ERA = "2018-02-28"


def hist(sym, adj=True, start="2005-01-01"):
    for _ in range(3):
        d = yf.Ticker(sym).history(start=start, auto_adjust=adj)
        if len(d):
            d.index = pd.to_datetime(d.index.date)
            return d
    raise RuntimeError(sym)


def signals():
    vix, v3, spx = hist("^VIX").Close, hist("^VIX3M").Close, hist("^GSPC").Close
    rv = np.log(spx).diff().rolling(10).std() * math.sqrt(252) * 100
    df = pd.DataFrame({"vix": vix, "v3": v3, "rv": rv}).dropna()
    s = pd.DataFrame(index=df.index)
    s["S1"] = df.vix < df.v3
    s["S2"] = df.vix > df.rv
    s["S3"] = s.S1 & s.S2
    s["S0"] = True
    return s


def standalone(sv, sig):
    o = sv.Open
    r_oo = (o.shift(-1) / o - 1)                      # open(t) -> open(t+1)
    out = {}
    for k in ("S1", "S2", "S3", "S0"):
        on = sig[k].reindex(sv.index).shift(1).fillna(False).astype(bool)    # decided at close t-1, held from open t
        turn = on.astype(int).diff().abs().fillna(on.astype(int))
        r = (r_oo.where(on, 0.0) - COST * turn).dropna()
        out[k] = (r, on)
    return out


def cagr_dd(r, a=None, b=None):
    x = r[(r.index >= (a or "1900")) & (r.index <= (b or "2100"))]
    cv = 300 * (1 + x).cumprod()
    yrs = max((x.index[-1] - x.index[0]).days / 365.25, 1e-9)
    return (cv.iloc[-1] / 300) ** (1 / yrs) - 1, (cv / cv.cummax() - 1).min(), cv.iloc[-1]


def main():
    sv = hist("SVXY", start="2011-10-01")
    sig = signals()
    res = standalone(sv, sig)
    print("=== SVXY standalone, real prices, next-open execution, 0.10%/side ===")
    passed = False
    for k, lab in (("S1", "VIX < VIX3M (PRIMARY)"), ("S2", "VIX > 10d realized"), ("S3", "both"), ("S0", "always hold")):
        r, on = res[k]
        held = r[on.reindex(r.index).fillna(False)]
        z = held.mean() / held.std(ddof=1) * math.sqrt(len(held))
        p = 0.5 * math.erfc(z / math.sqrt(2))
        c1, d1, _ = cagr_dd(r, None, "2018-02-27")
        c2, d2, _ = cagr_dd(r, ERA, None)
        c, d, f = cagr_dd(r)
        print(f"{k} {lab:24s} in market {100*on.mean():3.0f}% | held-day mean {100*held.mean():+.3f}% p {p:.4f} | "
              f"-1x era {100*c1:+.1f}%/yr worst {100*d1:.0f}% | -0.5x era {100*c2:+.1f}%/yr worst {100*d2:.0f}% | "
              f"all: $300 -> ${f:,.0f} {100*c:+.1f}%/yr worst {100*d:.0f}%")
        if k == "S1":
            passed = held.mean() > 0 and p < 0.05 and c1 > 0 and c2 > 0 and d > -0.60
            yr = (1 + r).groupby(r.index.year).prod() - 1
            print("   S1 by year:", " ".join(f"{y % 100:02d}:{100*v:+.0f}%" for y, v in yr.items()))
            wd = r.nsmallest(5)
            print("   S1 worst days:", ", ".join(f"{d_.date()} {100*v:+.0f}%" for d_, v in wd.items()))
    print("S1 verdict:", "PASS" if passed else "FAILED")
    if not passed:
        return
    # combination with the live 3x system (E4 + pre-holiday)
    Praw = {s: R.px(s, False) for s in R.LEV}
    P = {s: R.px(s, True) for s in list(R.LEV) + list(R.LEV.values())}
    P["SVXY"] = sv
    cal = P["SPY"].index[(P["SPY"].index >= R.W0) & (P["SPY"].index <= R.W1)]
    pos = R.signals(Praw) + lever3x.holiday_positions(R.W0, R.W1)
    s1 = sig.S1.reindex(cal).shift(1).fillna(False)
    runs = {"E4 + pre-holiday (live system)": R.run(pos, P, cal),
            "  + SVXY when idle and S1 on": R.run(pos, P, cal, base="SVXY", base_cond=lambda d: bool(s1.get(d, False)))}
    out = {}
    for name, cv in runs.items():
        yrs = (cv.index[-1] - cv.index[0]).days / 365.25
        c = (cv.iloc[-1] / 300) ** (1 / yrs) - 1
        dd = (cv / cv.cummax() - 1).min()
        out[name] = (c, dd)
        y = cv.groupby(cv.index.year).last().pct_change()
        y.iloc[0] = cv.groupby(cv.index.year).last().iloc[0] / 300 - 1
        print(f"{name:34s} ${cv.iloc[-1]:9,.0f} {100*c:5.1f}%/yr worst {100*dd:4.0f}% ratio {c/abs(dd):.2f} | "
              + " ".join(f"{yy % 100:02d}:{100*v:+.0f}" for yy, v in y.items()))
    (c0, d0), (c1_, d1_) = out.values()
    print("combination verdict:", "KEEP (candidate)" if (c1_ > c0 and c1_ / abs(d1_) > c0 / abs(d0)) else "do not add")


if __name__ == "__main__":
    main()
