"""Round 64: volatility-scaled sizing for the live 3x system. history/preregistered_round64.md"""
import numpy as np
import pandas as pd

import backtest_round46 as R
import backtest_round46b as B
import backtest_round61 as M
import backtest_round61c as C
import fetch_overnight as FO
import lever3x


def scaler(spy_close, target):
    sig = spy_close.pct_change().rolling(20).std() * np.sqrt(252)
    m = (target / sig).clip(upper=1.0).fillna(1.0)
    return lambda d: float(m.get(d, 1.0))


def st(cv):
    yrs = (cv.index[-1] - cv.index[0]).days / 365.25
    c = (cv.iloc[-1] / 300) ** (1 / yrs) - 1
    dd = (cv / cv.cummax() - 1).min()
    return c, dd, c / abs(dd)


def show(label, P, pos, cal):
    out = {}
    for name, al in (("live (no scaling)", 1.0), ("target 15% PRIMARY", 0.15), ("target 20%", 0.20), ("target 10%", 0.10)):
        a = al if isinstance(al, float) and name.startswith("live") else scaler(P["SPY"].Close, al)
        cv = R.run(pos, P, cal, alloc=a)
        c, dd, mar = st(cv)
        out[name] = (c, dd, mar)
        print(f"{label} {name:20s} ${cv.iloc[-1]:9,.0f} {100*c:5.1f}%/yr worst {100*dd:4.0f}% MAR {mar:.2f}")
    return out


def main():
    Praw = {s: R.px(s, False) for s in R.LEV}
    P = {s: R.px(s, True) for s in list(R.LEV) + list(R.LEV.values()) + ["TMF"]}
    cal = P["SPY"].index[(P["SPY"].index >= R.W0) & (P["SPY"].index <= R.W1)]
    pos = R.signals(Praw) + lever3x.holiday_positions(R.W0, R.W1) + lever3x.bond_positions(R.W0, R.W1)
    a = show("2013-26", P, pos, cal)
    one = ["SPY", "QQQ", "IWM", "DIA"]
    Praw = {s: B.px(s, False) for s in one}
    P1 = {s: B.px(s, True) for s in one + ["TLT"]}
    W0, W1 = "2002-08-01", "2012-12-31"
    saved = (R.W0, R.W1, R.px, R.nights)
    R.W0, R.W1, R.px = W0, W1, B.px
    orig = FO.nights
    R.nights = lambda sym, start=None: orig(sym, start="1997-01-01")
    try:
        pos = R.signals(Praw) + lever3x.holiday_positions(W0, W1)
        w = [x for x in M.windows(P1["SPY"].Close, P1["TLT"].Close) if W0 <= str(x[0].date()) <= W1]
        pos += [("hold", x[0], x[1], "TMF") for x in w]
        P = dict(P1)
        for s in one:
            P[R.LEV[s]] = C.synth(P1[s], B.DRAG)
        P["TMF"] = C.synth(P1["TLT"], 0.01 / 252)
        cal = P["SPY"].index[(P["SPY"].index >= W0) & (P["SPY"].index <= W1)]
        b = show("2002-12 sim", P, pos, cal)
    finally:
        R.W0, R.W1, R.px, R.nights = saved
    L, T = "live (no scaling)", "target 15% PRIMARY"
    ok = all(x[T][2] > x[L][2] and x[T][0] >= x[L][0] - 0.03 for x in (a, b))
    print("R64 verdict:", "PASS (candidate)" if ok else "FAILED")


if __name__ == "__main__":
    main()
