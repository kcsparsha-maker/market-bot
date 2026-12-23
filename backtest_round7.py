"""Round 7 (history/preregistered_round7.md): published effects on new data.
Writes history/round7_results.json and history/round7_report.md."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

import backtest_round3 as R

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "history"
LONG = OUT / "long"


def p_one(k, n, p0):
    if n < 10:
        return 1.0
    z = (k - n * p0) / math.sqrt(n * p0 * (1 - p0))
    return 0.5 * math.erfc(z / math.sqrt(2))


def p_mean_diff(a, b):
    """one-sided p that mean(a) > mean(b) (Welch z)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 5 or len(b) < 5:
        return 1.0
    z = (a.mean() - b.mean()) / math.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    return 0.5 * math.erfc(z / math.sqrt(2))


def bar_close(df, day, hhmm):
    t = pd.Timestamp(f"{day} {hhmm}", tz=df.index.tz)
    return float(df.at[t, "Close"]) if t in df.index else np.nan


def daily_from_5m(sym):
    d = pd.read_pickle(LONG / f"{sym}_5m.pkl")
    d = d[d.index.dayofweek < 5]
    days = sorted({ts.date() for ts in d.index if ts.hour == 9 and ts.minute == 30})
    idx = d.index
    rows = []
    by_day = {k: g for k, g in d.groupby(idx.date)}
    prev_close = None
    for day in days:
        g = by_day.get(day)
        if g is None:
            continue
        def at(hhmm, col="Close"):
            t = pd.Timestamp(f"{day} {hhmm}", tz=idx.tz)
            return float(g.at[t, col]) if t in g.index else np.nan
        o930 = at("09:30", "Open")
        c1000, c1025 = at("09:55"), at("10:25")
        c1355, c1530, c1600 = at("13:55"), at("15:25"), at("15:55")
        # overnight session: 18:00 previous calendar day .. 09:25 today
        start = pd.Timestamp(f"{day} 00:00", tz=idx.tz) - pd.Timedelta(hours=6)
        ov = d[(d.index >= start) & (d.index < pd.Timestamp(f"{day} 09:30", tz=idx.tz))]
        rows.append({"date": pd.Timestamp(day), "prev_close": prev_close, "o930": o930, "c1000": c1000, "c1025": c1025,
                     "c1355": c1355, "c1530": c1530, "c1600": c1600,
                     "on_hi": float(ov.High.max()) if len(ov) else np.nan, "on_lo": float(ov.Low.min()) if len(ov) else np.nan})
        if not np.isnan(c1600):
            prev_close = c1600
    return pd.DataFrame(rows).set_index("date")


def r7_1(D, label):
    x = D.dropna(subset=["prev_close", "c1000", "c1530", "c1600"]).copy()
    x["sig"] = x.c1000 / x.prev_close - 1
    x["out"] = x.c1600 / x.c1530 - 1
    x = x[(x.sig != 0) & (x.out != 0)]
    cut = int(len(x) * 0.6)
    thr = float(x.sig.iloc[:cut].abs().quantile(0.7))
    res = {"days": len(x), "split": str(x.index[cut].date()), "big_threshold_pct": round(thr * 100, 3)}
    for nm, part in (("train", x.iloc[:cut]), ("test", x.iloc[cut:])):
        for var, sub in (("all", part), ("big", part[part.sig.abs() >= thr])):
            pa, pb = (part.sig > 0).mean(), (part.out > 0).mean()
            base = pa * pb + (1 - pa) * (1 - pb)
            same = (np.sign(sub.sig) == np.sign(sub.out))
            k, n = int(same.sum()), len(sub)
            trade = np.sign(sub.sig) * sub.out
            res[f"{nm}_{var}"] = {"n": n, "same_sign": round(k / n * 100, 1), "base": round(base * 100, 1),
                                  "p": round(p_one(k, n, base), 4), "avg_trade_pct": round(float(trade.mean()) * 100, 4)}
    res["pass_all"] = res["train_all"]["p"] < 0.05 and res["test_all"]["p"] < 0.05
    res["pass_big"] = res["train_big"]["p"] < 0.05 and res["test_big"]["p"] < 0.05
    return res


def r7_1_spy_hourly():
    h = yf.Ticker("SPY").history(period="730d", interval="1h")
    h.index = h.index.tz_convert("America/New_York")
    rows = []
    for day, g in h.groupby(h.index.date):
        first = g[(g.index.hour == 9) & (g.index.minute == 30)]
        last = g[(g.index.hour == 15) & (g.index.minute == 30)]
        if len(first) and len(last):
            rows.append({"date": pd.Timestamp(day), "c1030": float(first.Close.iloc[0]),
                         "o1530": float(last.Open.iloc[0]), "c1600": float(last.Close.iloc[0])})
    x = pd.DataFrame(rows).set_index("date")
    x["sig"] = x.c1030 / x.c1600.shift() - 1
    x["out"] = x.c1600 / x.o1530 - 1
    x = x.dropna()
    x = x[(x.sig != 0) & (x.out != 0)]
    pa, pb = (x.sig > 0).mean(), (x.out > 0).mean()
    base = pa * pb + (1 - pa) * (1 - pb)
    k, n = int((np.sign(x.sig) == np.sign(x.out)).sum()), len(x)
    return {"n": n, "from": str(x.index[0].date()), "same_sign": round(k / n * 100, 1), "base": round(base * 100, 1),
            "p": round(p_one(k, n, base), 4), "avg_trade_pct": round(float((np.sign(x.sig) * x.out).mean()) * 100, 4),
            "note": "signal = close to 10:30 (first hourly bar), outcome = 3:30-4:00"}


def r7_2(spx5):
    fomc = sorted(pd.Timestamp(d) for d in json.loads((LONG / "fomc_dates.json").read_text()))
    fomc = [d for i, d in enumerate(fomc) if not (i + 1 < len(fomc) and (fomc[i + 1] - d).days <= 1)]  # drop stray duplicates
    spy = R.load("SPY")
    spy = spy[spy.index >= "1994-01-01"]
    cc = spy.Close.pct_change()
    on = spy.Open / spy.Close.shift() - 1
    is_f = spy.index.isin(fomc)
    res = {"meetings_in_data": int(is_f.sum())}
    for nm, start in (("1994-2026", "1994-01-01"), ("2015-2026 (after publication)", "2015-01-01")):
        m = spy.index >= start
        f_cc, o_cc = cc[m & is_f].dropna(), cc[m & ~is_f].dropna()
        f_on, o_on = on[m & is_f].dropna(), on[m & ~is_f].dropna()
        res[nm] = {"close_to_close": {"n": len(f_cc), "up": round((f_cc > 0).mean() * 100, 1), "normal_up": round((o_cc > 0).mean() * 100, 1),
                                      "avg_pct": round(f_cc.mean() * 100, 3), "normal_avg_pct": round(o_cc.mean() * 100, 3),
                                      "p_mean": round(p_mean_diff(f_cc, o_cc), 4),
                                      "p_up": round(p_one(int((f_cc > 0).sum()), len(f_cc), (o_cc > 0).mean()), 4)},
                   "overnight_before": {"n": len(f_on), "up": round((f_on > 0).mean() * 100, 1), "normal_up": round((o_on > 0).mean() * 100, 1),
                                        "avg_pct": round(f_on.mean() * 100, 3), "normal_avg_pct": round(o_on.mean() * 100, 3),
                                        "p_mean": round(p_mean_diff(f_on, o_on), 4)}}
    a = res["1994-2026"]["close_to_close"]
    b = res["2015-2026 (after publication)"]["close_to_close"]
    res["pass"] = bool(a["p_mean"] < 0.05 and a["avg_pct"] > a["normal_avg_pct"] and b["avg_pct"] > b["normal_avg_pct"])
    # 5-minute: close before -> 1:55 pm on the day, 2022-2026
    x = spx5.dropna(subset=["prev_close", "c1355"])
    r = x.c1355 / x.prev_close - 1
    fi = x.index.isin(fomc)
    res["spx_5m_to_1355"] = {"n": int(fi.sum()), "up": round((r[fi] > 0).mean() * 100, 1), "normal_up": round((r[~fi] > 0).mean() * 100, 1),
                             "avg_pct": round(r[fi].mean() * 100, 3), "normal_avg_pct": round(r[~fi].mean() * 100, 3),
                             "p_mean": round(p_mean_diff(r[fi], r[~fi]), 4)}
    return res


def r7_3():
    a = yf.Ticker("SPY").history(period="max", auto_adjust=True).Close
    b = yf.Ticker("TLT").history(period="max", auto_adjust=True).Close
    a.index, b.index = pd.to_datetime(a.index.date), pd.to_datetime(b.index.date)
    px = pd.DataFrame({"spy": a, "tlt": b}).dropna()
    rows = []
    months = px.groupby(px.index.to_period("M"))
    prev_last = None
    for per, g in months:
        if prev_last is not None and len(g) >= 8:
            sig = (g.spy.iloc[-4] / prev_last.spy - 1) - (g.tlt.iloc[-4] / prev_last.tlt - 1)
            out = g.spy.iloc[-1] / g.spy.iloc[-4] - 1
            rows.append({"month": str(per), "sig": sig, "out": out})
        prev_last = g.iloc[-1]
    x = pd.DataFrame(rows)
    cut = int(len(x) * 0.6)
    lo, hi = x.sig.iloc[:cut].quantile([1 / 3, 2 / 3])
    res = {"months": len(x), "split": x.month.iloc[cut], "top_third_cut_pct": round(hi * 100, 2), "bottom_third_cut_pct": round(lo * 100, 2)}
    for nm, part in (("train", x.iloc[:cut]), ("test", x.iloc[cut:])):
        top, bot = part.out[part.sig >= hi], part.out[part.sig <= lo]
        res[nm] = {"top_n": len(top), "top_avg_pct": round(top.mean() * 100, 3), "top_up": round((top > 0).mean() * 100, 1),
                   "bottom_n": len(bot), "bottom_avg_pct": round(bot.mean() * 100, 3), "bottom_up": round((bot > 0).mean() * 100, 1),
                   "p": round(p_mean_diff(bot, top), 4)}
    res["pass"] = bool(res["train"]["p"] < 0.05 and res["test"]["p"] < 0.05)
    return res


def r7_4(D):
    x = D.dropna(subset=["o930", "c1025", "on_hi", "on_lo"]).copy()
    x["fh"] = x.c1025 / x.o930 - 1
    x = x[x.fh != 0]
    cut = int(len(x) * 0.6)
    res = {"days": len(x)}
    for nm, part in (("train", x.iloc[:cut]), ("test", x.iloc[cut:])):
        up_rate = (part.fh > 0).mean()
        above, below = part[part.o930 > part.on_hi], part[part.o930 < part.on_lo]
        k = int((above.fh > 0).sum() + (below.fh < 0).sum())
        n = len(above) + len(below)
        base = (len(above) * up_rate + len(below) * (1 - up_rate)) / n if n else 0.5
        res[nm] = {"above_n": len(above), "above_up": round((above.fh > 0).mean() * 100, 1) if len(above) else None,
                   "below_n": len(below), "below_down": round((below.fh < 0).mean() * 100, 1) if len(below) else None,
                   "inside_share": round(1 - n / len(part), 3), "hit": round(k / n * 100, 1) if n else None,
                   "base": round(base * 100, 1), "p": round(p_one(k, n, base), 4)}
    res["pass"] = bool(res["train"]["p"] < 0.05 and res["test"]["p"] < 0.05)
    return res


def main():
    spx, ndx = daily_from_5m("SPX"), daily_from_5m("NDX")
    res = {"R7-1": {"SPX": r7_1(spx, "SPX"), "NDX": r7_1(ndx, "NDX"), "SPY_hourly": r7_1_spy_hourly()},
           "R7-2": r7_2(spx), "R7-3": r7_3(), "R7-4": {"SPX": r7_4(spx), "NDX": r7_4(ndx)}}
    (OUT / "round7_results.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
