"""Round 18 (history/preregistered_round18.md): Connors RSI(2) dip rule, post-publication test."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

from signals import _rsi2

ROOT = Path(__file__).resolve().parent
FUNDS = ["SPY", "QQQ", "IWM", "DIA"]
HALVES = (("2009_2017", "2009-01-01", "2018-01-01"), ("2018_2026", "2018-01-01", "2026-12-12"))
rng = np.random.default_rng(7)


def trades(c: pd.Series):
    sma200, sma5, r2 = c.rolling(200).mean(), c.rolling(5).mean(), _rsi2(c)
    out, i, n = [], 0, len(c)
    while i < n - 1:
        if c.iloc[i] > sma200.iloc[i] and r2.iloc[i] < 5:
            j = i + 1
            while j < n - 1 and j - i < 10 and not c.iloc[j] > sma5.iloc[j]:
                j += 1
            out.append((c.index[i], j - i, float(c.iloc[j] / c.iloc[i] - 1)))
            i = j + 1
        else:
            i += 1
    return out, (c > sma200)


def pval(k, n, p0):
    z = (k - n * p0) / math.sqrt(n * p0 * (1 - p0))
    return 0.5 * math.erfc(z / math.sqrt(2))


def main():
    res = {}
    for f in FUNDS:
        df = yf.Ticker(f).history(start="2007-01-01", end="2026-12-12", auto_adjust=True)
        c = df.Close
        c.index = pd.to_datetime(c.index.date)
        tr, above = trades(c)
        pos = {d: k for k, d in enumerate(c.index)}
        res[f] = {}
        for name, lo, hi in HALVES:
            t = [x for x in tr if lo <= str(x[0].date()) < hi]
            elig = [pos[d] for d in c.index[(c.index >= lo) & (c.index < hi) & above.values]]
            wins = sum(r > 0 for _, _, r in t)
            b_win, b_ret = [], []
            for _, h, _ in t:
                starts = rng.choice(elig, 200)
                starts = starts[starts + h < len(c)]
                rr = c.values[starts + h] / c.values[starts] - 1
                b_win.append(float((rr > 0).mean()))
                b_ret.append(float(rr.mean()))
            n = len(t)
            bw = float(np.mean(b_win))
            weeks = (pd.Timestamp(hi) - pd.Timestamp(lo)).days / 7
            res[f][name] = {"trades": n, "per_week": round(n / weeks, 2), "win": round(wins / n * 100, 1),
                            "base_win": round(bw * 100, 1), "p": round(pval(wins, n, bw), 4),
                            "avg_pct": round(float(np.mean([r for _, _, r in t])) * 100, 3),
                            "base_avg_pct": round(float(np.mean(b_ret)) * 100, 3),
                            "avg_days": round(float(np.mean([h for _, h, _ in t])), 1),
                            "worst_pct": round(min(r for _, _, r in t) * 100, 2)}
        print(f, json.dumps(res[f]), flush=True)
    spy_ok = all(res["SPY"][h]["win"] > res["SPY"][h]["base_win"] and res["SPY"][h]["avg_pct"] > res["SPY"][h]["base_avg_pct"]
                 and res["SPY"][h]["p"] < 0.05 for h, _, _ in HALVES)
    funds = sum(res[f]["2018_2026"]["win"] > res[f]["2018_2026"]["base_win"] for f in FUNDS)
    res["verdict"] = {"spy_both_halves": spy_ok, "funds_right_2018_2026": f"{funds} of 4", "pass": bool(spy_ok and funds >= 3)}
    (ROOT / "history" / "round18_results.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res["verdict"], indent=1))


if __name__ == "__main__":
    main()
