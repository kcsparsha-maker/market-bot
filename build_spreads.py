"""Round 41: 0DTE credit spread grid outcomes on real quotes. -> history/long/spreads_{SYM}.pkl"""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parent
SYM = sys.argv[1]
QDIR = ROOT / "history" / "theta" / SYM
TIMES, DISTS, WIDTHS = ("10:00", "12:00", "14:00"), (0.5, 1.0, 1.5), (2.0, 5.0)


def main():
    px = yf.Ticker(SYM).history(start="2019-12-01", auto_adjust=False).Close
    px.index = pd.to_datetime(px.index.date)
    rows = []
    for n, f in enumerate(sorted(QDIR.glob("q_*_5m.pkl"))):
        day = pd.Timestamp(f.name.split("_")[1])
        if day not in px.index:
            continue
        close = float(px.loc[day])
        q = pd.read_pickle(f)
        if not len(q):
            continue
        q["right"] = q["right"].str.upper().str[0]
        q["hm"] = q.timestamp.str.slice(11, 16)
        q = q[(q.hm <= "15:55")]
        bid = q.pivot_table(index="hm", columns=["right", "strike"], values="bid", aggfunc="last")
        ask = q.pivot_table(index="hm", columns=["right", "strike"], values="ask", aggfunc="last")
        for t in TIMES:
            if t not in bid.index:
                continue
            b0, a0 = bid.loc[t], ask.loc[t]
            try:
                cs = sorted(set(b0["C"].dropna().index) & set(b0["P"].dropna().index))
            except KeyError:
                continue
            cs = [k for k in cs if b0["C"][k] > 0 and b0["P"][k] > 0 and a0["C"][k] > 0 and a0["P"][k] > 0]
            if len(cs) < 7:
                continue
            S = float(np.median([k + (b0["C"][k] + a0["C"][k]) / 2 - (b0["P"][k] + a0["P"][k]) / 2 for k in cs]))
            K = min(cs, key=lambda k: abs(k - S))
            w = float((b0["C"][K] + a0["C"][K] + b0["P"][K] + a0["P"][K]) / 2)
            later = bid.index[bid.index > t]
            for dist in DISTS:
                kc = min(cs, key=lambda k: abs(k - (K + dist * w)))
                kp = min(cs, key=lambda k: abs(k - (K - dist * w)))
                for wd in WIDTHS:
                    legs = {"P": (kp, kp - wd), "C": (kc, kc + wd)}
                    spreads = {}
                    for r, (ks, kl) in legs.items():
                        try:
                            cr = float(b0[r][ks] - a0[r][kl])
                        except KeyError:
                            continue
                        if not np.isfinite(cr):
                            continue
                        # cost to close along the day: short ask - long bid
                        try:
                            path = (ask.loc[later, (r, ks)] - bid.loc[later, (r, kl)]).values.astype(float)
                        except KeyError:
                            path = np.array([])
                        pay = max(0.0, min((close - ks) if r == "C" else (ks - close), wd))
                        spreads[r] = (cr, path, pay)
                    shapes = {"put": ["P"], "call": ["C"], "condor": ["P", "C"]}
                    for shape, need in shapes.items():
                        if not all(x in spreads for x in need):
                            continue
                        cr = sum(spreads[x][0] for x in need)
                        if cr <= 0.02 or cr >= wd:
                            continue
                        risk = wd - cr
                        hold = cr - sum(spreads[x][2] for x in need)
                        L = min(len(spreads[x][1]) for x in need)
                        path = sum(spreads[x][1][:L] for x in need) if L else np.array([])
                        tp, st = hold, hold
                        for v in path:
                            if np.isfinite(v) and v <= 0.5 * cr:
                                tp = cr - v
                                break
                        for v in path:
                            if np.isfinite(v) and v >= 2 * cr:
                                st = cr - v
                                break
                        for mg, pnl in (("hold", hold), ("tp50", tp), ("stop2x", st)):
                            rows.append({"day": day, "t": t, "dist": dist, "width": wd, "shape": shape, "mgmt": mg,
                                         "credit": cr, "risk": risk, "r": max(pnl, -risk) / risk})
        if n % 200 == 0:
            print(SYM, n, day.date(), len(rows), flush=True)
    d = pd.DataFrame(rows)
    d.to_pickle(ROOT / "history" / "long" / f"spreads_{SYM}.pkl")
    print(SYM, "rows", len(d), flush=True)


if __name__ == "__main__":
    main()
