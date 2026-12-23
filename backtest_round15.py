"""Round 15 (history/preregistered_round15.md): overnight selloff tiers on single stocks."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

from signals import _rsi2

ROOT = Path(__file__).resolve().parent
STOCKS = ["NVDA", "AAPL", "MSFT", "AMZN", "META", "GOOGL", "TSLA", "AVGO"]
LO, HI = "2013-01-01", "2026-12-12"


def daily(sym):
    df = yf.Ticker(sym).history(start="2011-01-01", end=HI, auto_adjust=True)
    df.index = pd.to_datetime(df.index.date)
    return df[["Open", "High", "Low", "Close"]]


def tiers(df, vix, spy_sd=None):
    c, h, l = df.Close, df.High, df.Low
    down = (c < c.shift()).astype(int)
    streak = down.groupby((down == 0).cumsum()).cumsum()
    r2 = _rsi2(c)
    chg = c.pct_change()
    sd = chg.rolling(20).std()
    thr = -0.02 if spy_sd is None else -0.02 / spy_sd.reindex(c.index).ffill() * sd
    v = vix.reindex(c.index).ffill()
    vchg = v.pct_change()
    on = (streak >= 3) | (r2 < 10) | (chg <= thr) | (vchg >= 0.20)
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr_prev = tr.rolling(14).mean().shift()
    above = c > c.rolling(200).mean()
    calm = (h - l) / atr_prev <= 1.1
    strong = on & above & (calm | (v > 19))
    return pd.DataFrame({"BASIC": on, "GOOD": on & above, "STRONG": strong})


def pval(k, n, p0):
    if n == 0:
        return 1.0
    z = (k - n * p0) / math.sqrt(n * p0 * (1 - p0))
    return 0.5 * math.erfc(z / math.sqrt(2))


def score(df, sig):
    nxt_open = df.Open.shift(-1)
    up = (nxt_open > df.Close).astype(float)
    ret = (nxt_open / df.Close - 1)
    m = (df.index >= LO) & nxt_open.notna()
    base = float(up[m].mean())
    out = {"base": round(base * 100, 1)}
    for t in ("BASIC", "GOOD", "STRONG"):
        s = m & sig[t].reindex(df.index).fillna(False).values
        k, n = float(up[s].sum()), int(s.sum())
        out[t] = {"n": n, "up": round(k / n * 100, 1) if n else None, "p": round(pval(k, n, base), 4),
                  "avg_pct": round(float(ret[s].mean()) * 100, 3) if n else None,
                  "all_days_avg_pct": round(float(ret[m].mean()) * 100, 3)}
    return out


def main():
    spy = daily("SPY")
    vix = yf.Ticker("^VIX").history(start="2011-01-01", end=HI).Close
    vix.index = pd.to_datetime(vix.index.date)
    spy_sig = tiers(spy, vix)
    spy_sd = spy.Close.pct_change().rolling(20).std()
    res = {"A_market_signal": {}, "B_own_selloff": {}}
    for s in STOCKS:
        df = daily(s)
        res["A_market_signal"][s] = score(df, spy_sig.reindex(df.index).fillna(False))
        res["B_own_selloff"][s] = score(df, tiers(df, vix, spy_sd))
    verdict = {}
    for t in ("BASIC", "GOOD", "STRONG"):
        rows = [res["B_own_selloff"][s] for s in STOCKS]
        above = sum(r[t]["up"] is not None and r[t]["up"] > r["base"] for r in rows)
        sig = sum(r[t]["p"] < 0.05 and r[t]["up"] > r["base"] for r in rows)
        verdict[t] = {"above_base": f"{above} of 8", "individually_p<0.05": f"{sig} of 8", "pass": bool(above >= 6 and sig >= 3)}
    res["verdict_B"] = verdict
    (ROOT / "history" / "round15_results.json").write_text(json.dumps(res, indent=1))
    # compact print
    for part in ("A_market_signal", "B_own_selloff"):
        print(part)
        for s in STOCKS:
            r = res[part][s]
            print(f"  {s:5} base {r['base']:5}  " + "  ".join(
                f"{t}: {r[t]['up']}% n={r[t]['n']} p={r[t]['p']} avg={r[t]['avg_pct']}%" for t in ("BASIC", "GOOD", "STRONG")))
    print(json.dumps(verdict, indent=1))


if __name__ == "__main__":
    main()
