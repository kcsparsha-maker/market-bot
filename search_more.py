"""
More signals: the selloff tiers (rules found on 1994-2013 SPY) run unchanged on many ETFs, scored on each
ticker's last 40% of days (2013+ roughly). Also: how long to hold after a signal.
Writes history/more_results.json.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_round3 as R

OUT = Path(__file__).resolve().parent / "history"
TICKERS = ["SPY", "QQQ", "DIA", "IWM", "XLK", "XLF", "XLE", "XLV", "XLY", "XLP", "XLI", "XLU", "XLB",
           "SMH", "XBI", "GLD", "TLT", "EEM", "EFA", "HYG"]
START = "2013-10-01"     # same sealed window as SPY


def tiers(d):
    s = (d.streak >= 3) | (d.rsi2 < 0.10) | (d.r1 <= -0.02) | (d.vix_chg >= 0.20)
    good = s & (d.d200 > 0)
    strong = good & ((d.range_x <= 1.1) | (d.vix > 0.19))
    return {"BASIC": s, "GOOD": good, "STRONG": strong}


def main():
    vix = R.load("^VIX")["Close"]
    per, sigs, ys = {}, {}, {}
    for t in TICKERS:
        px = R.load(t)
        f = R.frame(px, vix)
        f = f[f.index >= START]
        c = px.Close.reindex(f.index)
        hold = {"open": f.y_on,
                "close": f.y_cc,
                "2 days": px.Close.shift(-2).reindex(f.index) / c - 1,
                "5 days": px.Close.shift(-5).reindex(f.index) / c - 1}
        per[t] = {}
        for tn, m in tiers(f).items():
            row = {"n": int(m.sum()), "per_week": round(m.sum() / len(f) * 5, 2)}
            for hn, y in hold.items():
                yy = y[m].dropna()
                row[hn] = {"up": round(float((yy > 0).mean()) * 100, 1), "normal": round(float((y.dropna() > 0).mean()) * 100, 1),
                           "avg_pct": round(float(yy.mean()) * 100, 3)}
            per[t][tn] = row
            sigs.setdefault(tn, {})[t] = m
        ys[t] = f.y_on
    # coverage: days with at least one ticker in tier; success = share of signals right
    cover = {}
    for tn, d in sigs.items():
        M = pd.DataFrame(d).fillna(False).astype(bool)
        Y = pd.DataFrame(ys).reindex(M.index)
        days = M.any(axis=1)
        right = ((Y > 0) & M).sum().sum() / M.sum().sum()
        # one pick per day: the ticker with the best historical tier rate that fired
        rank = sorted(TICKERS, key=lambda t: -per[t][tn]["open"]["up"])
        pick = []
        for dt in M.index[days]:
            for t in rank:
                if M.at[dt, t] and pd.notna(Y.at[dt, t]):
                    pick.append(Y.at[dt, t] > 0)
                    break
        cover[tn] = {"days_per_week": round(days.mean() * 5, 2), "all_signals_right": round(float(right) * 100, 1),
                     "best_one_per_day_right": round(float(np.mean(pick)) * 100, 1)}
    res = {"per_ticker": per, "coverage": cover}
    (OUT / "more_results.json").write_text(json.dumps(res, indent=1))
    print("ticker  tier    /wk  open%(norm)  close%  2d%  5d%   avg open")
    for t in TICKERS:
        for tn in ("BASIC", "GOOD", "STRONG"):
            r = per[t][tn]
            print(f"{t:5} {tn:7} {r['per_week']:4} {r['open']['up']:5}({r['open']['normal']})  {r['close']['up']:5} "
                  f"{r['2 days']['up']:5} {r['5 days']['up']:5}  {r['open']['avg_pct']:+.3f}%")
    print(json.dumps(cover, indent=1))


if __name__ == "__main__":
    main()
