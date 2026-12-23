"""Round 26 (history/preregistered_round26.md): dip-buy rule on unseen funds and stocks."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

from backtest_round18 import trades, pval

ROOT = Path(__file__).resolve().parent
GROUPS = {"funds": ["XLK", "XLF", "XLE", "XLV", "XLY", "XLP", "XLI", "XLU", "XLB", "EWJ", "EWG", "EWU", "EWC", "EWA"],
          "stocks": ["NVDA", "TSLA", "AAPL", "MSFT", "AMZN", "META", "GOOGL", "AMD", "NFLX", "JPM", "BA", "XOM", "INTC",
                     "DIS", "BAC", "WMT"]}
HALVES = (("2009_2017", "2009-01-01", "2018-01-01"), ("2018_2026", "2018-01-01", "2026-12-12"))
rng = np.random.default_rng(26)


def one(tk):
    df = yf.Ticker(tk).history(start="2007-01-01", auto_adjust=True)
    df = df[df.index < "2026-12-12"]
    c = df.Close.dropna()
    c.index = pd.to_datetime(c.index.date)
    tr, above = trades(c)
    out = {}
    for name, lo, hi in HALVES:
        t = [x for x in tr if lo <= str(x[0].date()) < hi]
        elig = np.array([k for k, d in enumerate(c.index) if lo <= str(d.date()) < hi and above.iloc[k]])
        rows = []
        for _, h, r in t:
            st = rng.choice(elig, 200)
            st = st[st + h < len(c)]
            rr = c.values[st + h] / c.values[st] - 1
            rows.append((r, float((rr > 0).mean()), float(rr.mean()), h))
        out[name] = rows
    return out


def main():
    res = {}
    for g, tks in GROUPS.items():
        per, pooled = {}, {h: [] for h, _, _ in HALVES}
        for tk in tks:
            o = one(tk)
            allrows = o["2009_2017"] + o["2018_2026"]
            if not allrows:
                continue
            w = np.mean([r > 0 for r, *_ in allrows])
            b = np.mean([bw for _, bw, _, _ in allrows])
            per[tk] = {"trades": len(allrows), "win": round(w * 100, 1), "base_win": round(b * 100, 1),
                       "avg_pct": round(np.mean([r for r, *_ in allrows]) * 100, 2),
                       "base_avg_pct": round(np.mean([x for _, _, x, _ in allrows]) * 100, 2)}
            for h in pooled:
                pooled[h] += o[h]
            print(g, tk, per[tk], flush=True)
        halves = {}
        for h, rows in pooled.items():
            n = len(rows)
            k = sum(r > 0 for r, *_ in rows)
            bw = float(np.mean([x for _, x, _, _ in rows]))
            halves[h] = {"trades": n, "win": round(k / n * 100, 1), "base_win": round(bw * 100, 1), "p": pval(k, n, bw),
                         "avg_pct": round(float(np.mean([r for r, *_ in rows])) * 100, 3),
                         "base_avg_pct": round(float(np.mean([x for _, _, x, _ in rows])) * 100, 3),
                         "avg_days": round(float(np.mean([d for *_, d in rows])), 1),
                         "per_week_all_tickers": round(n / ((pd.Timestamp(HALVES[0 if h == '2009_2017' else 1][2]) -
                                                             pd.Timestamp(HALVES[0 if h == '2009_2017' else 1][1])).days / 7), 2)}
        right = sum(v["win"] > v["base_win"] for v in per.values())
        ok = all(halves[h]["p"] < 0.01 and halves[h]["avg_pct"] > halves[h]["base_avg_pct"] for h in halves) and right / len(per) >= 0.7
        allw = (sum(halves[h]["win"] * halves[h]["trades"] for h in halves) / sum(halves[h]["trades"] for h in halves))
        alla = (sum(halves[h]["avg_pct"] * halves[h]["trades"] for h in halves) / sum(halves[h]["trades"] for h in halves))
        allb = (sum(halves[h]["base_avg_pct"] * halves[h]["trades"] for h in halves) / sum(halves[h]["trades"] for h in halves))
        clear = ok and allw >= 65 and alla >= allb + 0.3
        res[g] = {"per": per, "halves": halves, "right": f"{right} of {len(per)}", "pooled_win": round(allw, 1),
                  "pooled_avg_pct": round(alla, 3), "pooled_base_avg_pct": round(allb, 3), "pass": bool(ok), "clear": bool(clear)}
        print(g, json.dumps({k: v for k, v in res[g].items() if k != "per"}, indent=1), flush=True)
    (ROOT / "history" / "round26_results.json").write_text(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
