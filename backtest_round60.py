"""Round 60: fade big opening gaps with 3x ETFs (open -> close). history/preregistered_round60.md"""
import math

import numpy as np
import pandas as pd

import backtest_round53 as T

COST = 0.0005


def trades(sym, thr, side):
    d = T.hist(sym, "1999-01-01")
    pc = d.Close.shift(1)
    gap = d.Open / pc - 1
    s = 1 if side == "down" else -1                      # bull fund after gap downs, bear fund after gap ups
    pick = gap <= -thr if side == "down" else gap >= thr
    v_o = 1 + s * 3 * (d.Open / pc - 1)
    v_c = 1 + s * 3 * (d.Close / pc - 1)
    r = (1 - COST) ** 2 * v_c / v_o - 1
    return pd.DataFrame({"sym": sym, "gap": gap, "ret": r, "idx": s * (d.Close / d.Open - 1)})[pick & pc.notna()]


def line(lab, t):
    x = t.groupby(level=0).ret.mean()
    x = x[x.index >= "2000-01-01"]
    if len(x) < 5:
        return f"{lab:34s} n{len(x)}", float("nan"), x
    p = 0.5 * math.erfc(x.mean() / (x.std(ddof=1) / math.sqrt(len(x))) / math.sqrt(2))
    h1, h2 = x[x.index < "2013-01-01"].mean(), x[x.index >= "2013-01-01"].mean()
    return (f"{lab:34s} days {len(x):4d} win {100*(x > 0).mean():3.0f}% mean {100*x.mean():+.3f}% (index {100*t.idx.mean():+.3f}%) "
            f"| 2000-12 {100*h1:+.3f}% 2013-26 {100*h2:+.3f}% | p {p:.4f}"), p, x


def main():
    verdict = None
    for side, lab in (("down", "G1 gap DOWN -> 3x bull"), ("up", "G2 gap UP -> 3x bear")):
        for thr in (0.01, 0.005, 0.02):
            t = pd.concat([trades("SPY", thr, side), trades("QQQ", thr, side)])
            s, p, x = line(f"{lab} {thr:.1%}{' (PRIMARY)' if side == 'down' and thr == 0.01 else ''}", t)
            print(s)
            if side == "down" and thr == 0.01:
                verdict = x.mean() > 0 and p < 0.05 and x[x.index < "2013"].mean() > 0 and x[x.index >= "2013"].mean() > 0
                for sym in ("SPY", "QQQ"):
                    print(line(f"   {sym}", t[t.sym == sym])[0])
    print("G1 verdict:", "PASS (candidate)" if verdict else "FAILED")


if __name__ == "__main__":
    main()
