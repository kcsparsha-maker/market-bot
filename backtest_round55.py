"""Round 55: midday condor re-scored with a 15:25 buy-back (Robinhood 3:30 PM closeout). history/preregistered_round55.md"""
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parent
SP = pd.Timestamp("2023-07-01")


def spot(b, a, cs):
    v = [k + (b["C"][k] + a["C"][k]) / 2 - (b["P"][k] + a["P"][k]) / 2 for k in cs
         if np.isfinite(b["C"].get(k, np.nan)) and np.isfinite(b["P"].get(k, np.nan))]
    return float(np.median(v)) if v else None


def run(sym):
    px = yf.Ticker(sym).history(start="2019-12-01", auto_adjust=False).Close
    px.index = pd.to_datetime(px.index.date)
    rows = []
    for f in sorted((ROOT / "history" / "theta" / sym).glob("q_*_5m.pkl")):
        day = pd.Timestamp(f.name.split("_")[1])
        if day not in px.index:
            continue
        close = float(px.loc[day])
        q = pd.read_pickle(f)
        if not len(q):
            continue
        q["right"] = q["right"].str.upper().str[0]
        q["hm"] = q.timestamp.str.slice(11, 16)
        bid = q.pivot_table(index="hm", columns=["right", "strike"], values="bid", aggfunc="last")
        ask = q.pivot_table(index="hm", columns=["right", "strike"], values="ask", aggfunc="last")
        if "12:00" not in bid.index or "15:25" not in bid.index:
            continue
        b0, a0 = bid.loc["12:00"], ask.loc["12:00"]
        try:
            cs = sorted(set(b0["C"].dropna().index) & set(b0["P"].dropna().index))
        except KeyError:
            continue
        cs = [k for k in cs if b0["C"][k] > 0 and b0["P"][k] > 0 and a0["C"][k] > 0 and a0["P"][k] > 0]
        if len(cs) < 7:
            continue
        S = spot(b0, a0, cs)
        K = min(cs, key=lambda k: abs(k - S))
        w = float((b0["C"][K] + a0["C"][K] + b0["P"][K] + a0["P"][K]) / 2)
        b1, a1 = bid.loc["15:25"], ask.loc["15:25"]
        try:
            s1 = spot(b1, a1, [k for k in cs if k in b1["C"].index and k in b1["P"].index])
        except KeyError:
            s1 = None
        for dist, wd in ((0.5, 5.0), (0.5, 2.0), (1.0, 5.0), (1.0, 2.0)):
            kc = min(cs, key=lambda k: abs(k - (K + dist * w)))
            kp = min(cs, key=lambda k: abs(k - (K - dist * w)))
            try:
                cr = float(b0["P"][kp] - a0["P"][kp - wd] + b0["C"][kc] - a0["C"][kc + wd])
                close_cost = float(a1["P"][kp] - b1["P"][kp - wd] + a1["C"][kc] - b1["C"][kc + wd])
            except KeyError:
                continue
            if not (np.isfinite(cr) and cr > 0.02 and cr < wd):
                continue
            risk = wd - cr
            pay = max(0.0, min(close - kc, wd)) + max(0.0, min(kp - close, wd))
            hold = cr - pay
            x2 = cr - close_cost if np.isfinite(close_cost) else np.nan
            danger = s1 is not None and (s1 >= kc - 1.0 or s1 <= kp + 1.0)
            itm = s1 is not None and (s1 >= kc or s1 <= kp)
            x1 = x2 if (danger and np.isfinite(x2)) else hold
            x1b = x2 if (itm and np.isfinite(x2)) else hold
            rows.append({"sym": sym, "day": day, "dist": dist, "width": wd, "credit": cr, "risk": risk, "danger": danger,
                         "itm": itm, "s1": s1, "kc": kc, "kp": kp, "close": close,
                         "hold": max(hold, -risk) / risk, "x1": max(x1, -risk) / risk, "x1b": max(x1b, -risk) / risk,
                         "x2": max(x2, -risk) / risk if np.isfinite(x2) else np.nan})
    return pd.DataFrame(rows)


def st(g, col):
    x = g.dropna(subset=[col]).groupby("day")[col].mean()
    if len(x) < 5:
        return f"n{len(x)}"
    p = 0.5 * math.erfc(x.mean() / (x.std(ddof=1) / math.sqrt(len(x))) / math.sqrt(2))
    return f"n{len(x):4d} mean {100*x.mean():+5.1f}% win {100*(x > 0).mean():3.0f}% p {p:.3f}"


def main():
    syms = sys.argv[1:] or ["SPY", "QQQ"]
    d = pd.concat([run(s) for s in syms])
    d.to_pickle(ROOT / "history" / "long" / "r55_condor_exit.pkl")
    for (dist, sym, wd), g in d.groupby(["dist", "sym", "width"]):
        for lab, a, b in (("2020-23/6", "2000-01-01", SP), ("2023/7-26", SP, "2100-01-01")):
            x = g[(g.day >= a) & (g.day < b)]
            print(f"{sym} {dist}x ${wd:.0f}-wide {lab}: hold {st(x, 'hold')} | X1 3:25 if near {st(x, 'x1')} | "
                  f"X2 always 3:25 {st(x, 'x2')} | near at 3:25 on {100*x.danger.mean():.0f}% of days")
            print(f"      info: X1b buy back only if a short strike is crossed at 3:25 {st(x, 'x1b')} "
                  f"(crossed on {100*x.itm.mean():.0f}% of days)")
    g = d[(d.sym == "SPY") & (d.dist == 0.5) & (d.width == 5.0) & (d.day >= SP)].groupby("day").x1.mean()
    p = 0.5 * math.erfc(g.mean() / (g.std(ddof=1) / math.sqrt(len(g))) / math.sqrt(2))
    print("\nPASS (live version: SPY 0.5x $5 X1 2023-07+ mean > 0, p < 0.05):", "YES" if g.mean() > 0 and p < 0.05 else "NO", f"p {p:.3f}")


if __name__ == "__main__":
    main()
