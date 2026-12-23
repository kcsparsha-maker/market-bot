"""Round 49: STRONG level breaks traded with 3x ETFs (index path, 5-min bars). See history/preregistered_round49.md."""
import math
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_round22 as R22
import backtest_round44a as A

ROOT = Path(__file__).resolve().parent
SLIP = 0.0005
FUND = {("SPX", 1): "UPRO", ("SPX", -1): "SPXU", ("NDX", 1): "TQQQ", ("NDX", -1): "SQQQ",
        ("DOW", 1): "UDOW", ("DOW", -1): "SDOW", ("RUT", 1): "TNA", ("RUT", -1): "TZA"}


def pclust(g, col):
    x = g.groupby("day")[col].mean()
    n = len(x)
    if n < 3 or x.std() == 0:
        return float("nan")
    t = x.mean() / x.std(ddof=1) * math.sqrt(n)
    return 0.5 * math.erfc(t / math.sqrt(2))


def line(lab, g, col="r3"):
    if not len(g):
        return f"{lab:36s} n0"
    r = g[col]
    h1, h2 = r[g.day < "2024-01-01"].mean(), r[g.day >= "2024-01-01"].mean()
    pf = r[r > 0].sum() / max(-r[r < 0].sum(), 1e-9)
    return (f"{lab:36s} n{len(g):4d} win {100*(r > 0).mean():3.0f}% mean {100*r.mean():+6.2f}% med {100*r.median():+6.2f}% "
            f"pf {pf:4.2f} worst {100*r.min():+6.1f}% | 22-23 {100*h1:+6.2f}% 24-26 {100*h2:+6.2f}% | p {pclust(g, col):.4f}")


def main():
    rows = []
    for m in ("SPX", "NDX", "DOW", "RUT"):
        d = A.events(m)
        b = R22.load(m).tz_convert("America/New_York").tz_localize(None)
        C = b.Close
        for _, r in d.iterrows():
            five = pd.Timedelta(minutes=5)
            stop_bar = r.day + pd.Timedelta(hours=15, minutes=50)

            def at(ts):
                if ts is None or pd.isna(ts) or ts - five > stop_bar:
                    return float(C.get(stop_bar, np.nan))
                return float(C.get(ts - five, np.nan))
            pe = float(C.get(r.t_entry - five, np.nan))
            x1, xi = at(r.t_e1), at(r.t_inv)
            tgt = r.lvl + r.side * 0.5 * r.atr
            xl = tgt if (r.push and r.t_e1 is not None and not pd.isna(r.t_e1) and r.t_e1 - five <= stop_bar) else x1
            mv = lambda x: r.side * (x / pe - 1)
            rows.append({"mkt": m, "day": r.day, "side": r.side, "type": r.type, "strong": r.strong, "push": r.push,
                         "fund": FUND[(m, r.side)], "hour": r.t_entry.hour,
                         "r3": 3 * mv(x1) - 2 * SLIP, "r3_limit": 3 * mv(xl) - 2 * SLIP, "r3_inv": 3 * mv(xi) - 2 * SLIP,
                         "r1": mv(x1) - 2 * SLIP})
    t = pd.DataFrame(rows).dropna(subset=["r3"])
    t.to_pickle(R22.LONG / "r49_trades.pkl")
    s = t[t.strong]
    main_ = s[s.mkt.isin(["SPX", "NDX"])]
    print("=== R49 STRONG breaks with 3x ETFs, sealed 2022-26 ===")
    print(line("SPX+NDX STRONG, model exit (PRIMARY)", main_))
    for m in ("SPX", "NDX", "DOW", "RUT"):
        print(line(f"   {m}", s[s.mkt == m]))
    print(line("   all 4 indices STRONG", s))
    print(line("   exact target fill (limit order)", main_, "r3_limit"))
    print(line("   invalidation-only exit", main_, "r3_inv"))
    print(line("   1x shares instead of 3x", main_, "r1"))
    o = t[~t.strong & t.mkt.isin(["SPX", "NDX"])]
    print(line("   other (not STRONG) breaks", o))
    a, bb = main_.groupby("day").r3.mean(), o.groupby("day").r3.mean()
    z = (a.mean() - bb.mean()) / math.sqrt(a.var() / len(a) + bb.var() / len(bb))
    print(f"   STRONG minus other: {100*(a.mean()-bb.mean()):+.2f} pts p {0.5*math.erfc(z/math.sqrt(2)):.4f}")
    for sd, lab in ((1, "up breaks (UPRO/TQQQ)"), (-1, "down breaks (SPXU/SQQQ)")):
        print(line(f"   {lab}", main_[main_.side == sd]))
    for h, g in main_.groupby("hour"):
        print(line(f"   entry hour {h}", g))
    for y, g in main_.groupby(main_.day.dt.year):
        print(line(f"   {y}", g))


if __name__ == "__main__":
    main()
