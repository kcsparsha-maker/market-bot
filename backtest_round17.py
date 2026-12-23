"""Round 17 (history/preregistered_round17.md): double signal; intraday laggard bounce."""
import json
import math
from pathlib import Path

import pandas as pd
import yfinance as yf

from backtest_round15 import daily, tiers, pval, LO, HI

ROOT = Path(__file__).resolve().parent
SYMS = list(json.loads((ROOT / "history" / "stock_rates.json").read_text()))


def main():
    spy = daily("SPY")
    vix = yf.Ticker("^VIX").history(start="2011-01-01", end=HI).Close
    vix.index = pd.to_datetime(vix.index.date)
    spy_t = tiers(spy, vix)
    spy_on = (spy_t.GOOD | spy_t.STRONG)
    spy_sd = spy.Close.pct_change().rolling(20).std()
    spy_oc = spy.Close / spy.Open - 1
    r1, r2 = {}, {}
    K = {"dbl": 0, "dbl_n": 0, "solo": 0, "solo_n": 0}
    for s in SYMS:
        df = daily(s)
        nxt = df.Open.shift(-1)
        up = (nxt > df.Close)
        ret = nxt / df.Close - 1
        m = (df.index >= LO) & nxt.notna()
        base = float(up[m].mean())
        own = tiers(df, vix, spy_sd)
        own_on = (own.GOOD | own.STRONG)
        so = spy_on.reindex(df.index).fillna(False)
        dbl, solo = m & so & own_on, m & so & ~own_on
        r1[s] = {"double": round(float(up[dbl].mean()) * 100, 1), "n_double": int(dbl.sum()),
                 "spy_only": round(float(up[solo].mean()) * 100, 1), "n_spy_only": int(solo.sum())}
        K["dbl"] += int(up[dbl].sum()); K["dbl_n"] += int(dbl.sum())
        K["solo"] += int(up[solo].sum()); K["solo_n"] += int(solo.sum())
        rel = (df.Close / df.Open - 1) - spy_oc.reindex(df.index)
        thr = rel.rolling(250).quantile(0.10).shift()
        lag = m & (rel <= thr)
        k, n = int(up[lag].sum()), int(lag.sum())
        r2[s] = {"n": n, "up": round(k / n * 100, 1), "base": round(base * 100, 1), "p": round(pval(k, n, base), 4),
                 "avg_pct": round(float(ret[lag].mean()) * 100, 3), "per_week": round(n / ((pd.Timestamp(HI) - pd.Timestamp(LO)).days / 7), 2)}
        print(f"{s:5} double {r1[s]['double']}% (n={r1[s]['n_double']}) vs SPY-only {r1[s]['spy_only']}% (n={r1[s]['n_spy_only']}) | "
              f"lagged mkt: {r2[s]['up']}% vs {r2[s]['base']}% p={r2[s]['p']} avg={r2[s]['avg_pct']}%", flush=True)
    p1, p2 = K["dbl"] / K["dbl_n"], K["solo"] / K["solo_n"]
    pp = (K["dbl"] + K["solo"]) / (K["dbl_n"] + K["solo_n"])
    z = (p1 - p2) / math.sqrt(pp * (1 - pp) * (1 / K["dbl_n"] + 1 / K["solo_n"]))
    better = sum(r1[s]["double"] > r1[s]["spy_only"] for s in SYMS)
    v1 = {"double_pooled": round(p1 * 100, 1), "spy_only_pooled": round(p2 * 100, 1), "p": round(0.5 * math.erfc(z / math.sqrt(2)), 4),
          "better_on": f"{better} of 20", "pass": bool(better >= 14 and 0.5 * math.erfc(z / math.sqrt(2)) < 0.05)}
    above = sum(r2[s]["up"] > r2[s]["base"] for s in SYMS)
    sig = sum(r2[s]["up"] > r2[s]["base"] and r2[s]["p"] < 0.05 for s in SYMS)
    v2 = {"above_base": f"{above} of 20", "individually_p<0.05": f"{sig} of 20", "pass": bool(above >= 14 and sig >= 5)}
    res = {"R17-1": {"stocks": r1, "verdict": v1}, "R17-2": {"stocks": r2, "verdict": v2}}
    (ROOT / "history" / "round17_results.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({"R17-1": v1, "R17-2": v2}, indent=1))


if __name__ == "__main__":
    main()
