"""
Adds 10:00-decision features (what the first 30 minutes did) and later targets to open_days_full.pkl.
Writes history/long/open_days10.pkl.
"""
from pathlib import Path

import numpy as np
import pandas as pd

LONG = Path(__file__).resolve().parent / "history" / "long"


def bars(sym):
    new = pd.read_pickle(LONG / f"{sym}_5m.pkl")
    old = pd.read_pickle(LONG / f"{sym}_5m_old.pkl")
    b = pd.concat([old[old.index < new.index[0]], new])
    t = b.index.hour * 100 + b.index.minute
    return b[(t >= 930) & (t <= 1555) & (b.index.dayofweek < 5)]


def main():
    D = pd.read_pickle(LONG / "open_days_full.pkl")
    out = []
    for sym in ("SPX", "NDX"):
        b = bars(sym)
        t = b.index.hour * 100 + b.index.minute
        day = pd.Index(b.index.date)
        first = b[t <= 955]
        f30 = first.groupby(pd.Index(first.index.date)).agg(h30=("High", "max"), l30=("Low", "min"))
        def at(hhmm):
            s = b[t == hhmm]["Close"]
            s.index = pd.Index(s.index.date)
            return s
        px = pd.DataFrame({"p1000": at(955), "p1030": at(1025), "p1100": at(1055), "p1200": at(1155),
                           "p1400": at(1355), "p1600": at(1555)})
        x = D[D.sym == sym].copy()
        k = pd.Index(x.index.date)
        x = x.join(f30.reindex(k).set_index(x.index)).join(px.reindex(k).set_index(x.index))
        atr = x.atr
        p_high = x.o930 - x.open_vs_prev_high_atr * atr
        p_low = x.o930 - x.open_vs_prev_low_atr * atr
        on_lo = x.o930 - x.on_pos * x.on_range_atr * atr
        on_hi = on_lo + x.on_range_atr * atr
        # features known at 10:00
        x["r30_atr"] = (x.p1000 - x.o930) / atr
        x["pos30"] = (x.p1000 - x.l30) / (x.h30 - x.l30).replace(0, np.nan)
        x["broke_onh"] = (x.h30 > on_hi).astype(float)
        x["broke_onl"] = (x.l30 < on_lo).astype(float)
        x["broke_pdh"] = (x.h30 > p_high).astype(float)
        x["broke_pdl"] = (x.l30 < p_low).astype(float)
        x["filled30"] = x.fill_30.astype(float)
        x["p1000_vs_pdc_atr"] = (x.p1000 - x.c_prev) / atr
        # targets after 10:00
        x["t_1000_1030"] = x.p1030 / x.p1000 - 1
        x["t_1000_1100"] = x.p1100 / x.p1000 - 1
        x["t_1000_1200"] = x.p1200 / x.p1000 - 1
        x["t_1000_close"] = x.p1600 / x.p1000 - 1
        x["t_1400_close"] = x.p1600 / x.p1400 - 1
        out.append(x)
    X = pd.concat(out).sort_index()
    X.to_pickle(LONG / "open_days10.pkl")
    print(X.groupby("sym").size())
    print(X[["r30_atr", "pos30", "broke_onh", "broke_pdh", "t_1000_1030", "t_1000_close"]].describe().round(4))


if __name__ == "__main__":
    main()
