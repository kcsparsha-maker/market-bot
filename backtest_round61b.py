"""Round 61-B: TMF on all month-end windows vs only when stocks beat bonds (M1). preregistered_round61.md addendum."""
import pandas as pd

import backtest_round46 as R
import backtest_round61 as M
import lever3x


def show(name, cv):
    yrs = (cv.index[-1] - cv.index[0]).days / 365.25
    c = (cv.iloc[-1] / 300) ** (1 / yrs) - 1
    dd = (cv / cv.cummax() - 1).min()
    y = cv.groupby(cv.index.year).last().pct_change()
    y.iloc[0] = cv.groupby(cv.index.year).last().iloc[0] / 300 - 1
    print(f"{name:34s} ${cv.iloc[-1]:9,.0f} {100*c:5.1f}%/yr worst {100*dd:4.0f}% | " + " ".join(f"{yy % 100:02d}:{100*v:+.0f}" for yy, v in y.items()))
    return c, dd


def main():
    Praw = {s: R.px(s, False) for s in R.LEV}
    P = {s: R.px(s, True) for s in list(R.LEV) + list(R.LEV.values()) + ["TMF", "TLT"]}
    cal = P["SPY"].index[(P["SPY"].index >= R.W0) & (P["SPY"].index <= R.W1)]
    pos = R.signals(Praw) + lever3x.holiday_positions(R.W0, R.W1)
    w = [x for x in M.windows(P["SPY"].Close, P["TLT"].Close) if R.W0 <= str(x[0].date()) <= R.W1]
    m1 = [("hold", a, b, "TMF") for a, b, g in w if g >= M.BEAT]
    al = [("hold", a, b, "TMF") for a, b, g in w]
    print("=== 2013-2026 real prices ===")
    show("live system", R.run(pos, P, cal))
    c1, d1 = show("live + TMF (M1: stocks beat bonds)", R.run(pos + m1, P, cal))
    cb, db = show("live + TMF every month-end (B)", R.run(pos + al, P, cal))
    show("TMF month-ends alone (B windows)", R.run(al, P, cal))
    print("R61-B rule:", "use B (all month-ends)" if (cb > c1 and db >= d1 - 0.03) else "keep M1 only")


if __name__ == "__main__":
    main()
