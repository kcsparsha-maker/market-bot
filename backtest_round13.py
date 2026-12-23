"""Round 13 (history/preregistered_round13.md): turn-of-month and pre-holiday tailwinds, out of sample 2000-2026."""
import json
import math
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

import monthend

ROOT = Path(__file__).resolve().parent
FUNDS = ["SPY", "QQQ", "IWM", "DIA"]
WINS = (("2000_2012", "2000-01-01", "2013-01-01"), ("2013_2026", "2013-01-01", "2026-12-12"))


def closes(sym):
    df = yf.Ticker(sym).history(start="1999-06-01", end="2026-12-12", auto_adjust=True)
    s = df.Close
    s.index = pd.to_datetime(s.index.date)
    return s


def flags(idx: pd.DatetimeIndex, spy=None, tlt=None) -> pd.DataFrame:
    f = pd.DataFrame(index=idx)
    ym = idx.to_period("M")
    pos = pd.Series(range(len(idx)), index=idx).groupby(ym).cumcount()
    rev = pd.Series(range(len(idx)), index=idx)[::-1].groupby(ym[::-1]).cumcount()[::-1]
    f["tom"] = (rev.values == 0) | (pos.values <= 2)
    hol = set()
    for y in range(idx[0].year, idx[-1].year + 2):
        hol |= monthend.nyse_holidays(y)
    pre = []
    for i, d in enumerate(idx):
        nxt = d + timedelta(days=1)
        while nxt.weekday() >= 5:
            nxt += timedelta(days=1)
        pre.append(nxt.date() in hol)
    f["pre_hol"] = pre
    f["me_buy"] = False
    if spy is not None and tlt is not None:
        s, t = spy.reindex(idx).ffill(), tlt.reindex(idx).ffill()
        for per, grp in pd.Series(idx, index=idx).groupby(ym):
            days = list(grp.index)
            if len(days) < 8:
                continue
            prev = s[s.index < days[0]]
            prevt = t[t.index < days[0]]
            if prev.empty or prevt.empty or np.isnan(t[days[-4]]) or np.isnan(prevt.iloc[-1]):
                continue
            gap = (s[days[-4]] / prev.iloc[-1] - 1) - (t[days[-4]] / prevt.iloc[-1] - 1)
            if gap <= monthend.LAG:
                f.loc[days[-3:], "me_buy"] = True
    return f


def binom(k, n, p0):
    if n == 0:
        return 1.0
    z = (k - n * p0) / math.sqrt(n * p0 * (1 - p0))
    return 0.5 * math.erfc(z / math.sqrt(2))


def main():
    data = {s: closes(s) for s in FUNDS + ["TLT"]}
    out = {}
    for sym in FUNDS:
        c = data[sym]
        up = (c > c.shift()).astype(float)[1:]
        f = flags(up.index, data["SPY"], data["TLT"])
        f["any"] = f.tom | f.pre_hol | f.me_buy
        res = {}
        for wname, lo, hi in WINS:
            m = (up.index >= lo) & (up.index < hi)
            u, ff = up[m], f[m]
            base = u.mean()
            weeks = len(u) / 5
            row = {"base": round(base * 100, 1)}
            for col in ("tom", "pre_hol", "any"):
                sel = u[ff[col].values]
                k, n = sel.sum(), len(sel)
                ret = c.pct_change().reindex(sel.index)
                row[col] = {"n": int(n), "up": round(k / n * 100, 1) if n else None, "p": round(binom(k, n, base), 4),
                            "per_week": round(n / weeks, 2), "avg_pct": round(float(ret.mean()) * 100, 3),
                            "other_days_avg_pct": round(float(c.pct_change().reindex(u.index[~ff[col].values]).mean()) * 100, 3)}
            res[wname] = row
        out[sym] = res
    verdict = {}
    for col in ("tom", "pre_hol"):
        spy_ok = all(out["SPY"][w][col]["up"] > out["SPY"][w]["base"] and out["SPY"][w][col]["p"] < 0.05 for w, _, _ in WINS)
        funds_right = sum(out[s]["2013_2026"][col]["up"] > out[s]["2013_2026"]["base"] for s in FUNDS)
        verdict[{"tom": "R13-1 turn of month", "pre_hol": "R13-2 pre-holiday"}[col]] = {
            "spy_both_windows": spy_ok, "funds_right_2013_2026": f"{funds_right} of 4", "pass": bool(spy_ok and funds_right >= 3)}
    out["verdict"] = verdict
    (ROOT / "history" / "round13_results.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
