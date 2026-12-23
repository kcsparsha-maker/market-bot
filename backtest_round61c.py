"""Round 61-B information check: 2002-2012 with simulated 3x stocks (round 46-B) and simulated 3x bonds (from TLT)."""
import pandas as pd

import backtest_round46 as R
import backtest_round46b as B
import backtest_round61 as M
import fetch_overnight as FO
import lever3x


def synth(d, drag):
    rn = (d.Open / d.Close.shift() - 1).fillna(0)
    rd = (d.Close / d.Open - 1).fillna(0)
    o, c, lvl = [], [], 100.0
    for a, b in zip(rn, rd):
        lvl *= 1 + 3 * a - drag
        o.append(lvl)
        lvl *= 1 + 3 * b
        c.append(lvl)
    return pd.DataFrame({"Open": o, "Close": c}, index=d.index)


def main():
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
        for drag_b in (0.01, 0.04):
            P = dict(P1)
            for s in one:
                P[R.LEV[s]] = synth(P1[s], B.DRAG)
            P["TMF"] = synth(P1["TLT"], drag_b / 252)
            cal = P["SPY"].index[(P["SPY"].index >= W0) & (P["SPY"].index <= W1)]
            for name, pp in (("live system (sim)", pos), ("live + TMF every month-end (sim)", pos + [("hold", a, b, "TMF") for a, b, g in w]),
                             ("live + TMF M1 months (sim)", pos + [("hold", a, b, "TMF") for a, b, g in w if g >= M.BEAT])):
                cv = R.run(pp, P, cal)
                yrs = (cv.index[-1] - cv.index[0]).days / 365.25
                c = (cv.iloc[-1] / 300) ** (1 / yrs) - 1
                dd = (cv / cv.cummax() - 1).min()
                print(f"bond drag {drag_b:.0%}/yr | {name:34s} ${cv.iloc[-1]:7,.0f} {100*c:5.1f}%/yr worst {100*dd:4.0f}%")
    finally:
        R.W0, R.W1, R.px, R.nights = saved


if __name__ == "__main__":
    main()
