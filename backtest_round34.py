"""Round 34 (history/preregistered_round34.md): Trump posts vs SPX size/direction."""
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_round22 as R

ROOT = Path(__file__).resolve().parent
CLASSES = {"TRADE": r"tariff|china|chinese|trade deal|trade war|\bxi\b",
           "FED": r"\bfed\b|federal reserve|powell|interest rate|\brates\b",
           "MARKET": r"stock market|\bdow\b|s&p|\bstocks\b|nasdaq"}
ANY = "|".join(CLASSES.values())
ERAS = {"A_2017_2020": ("2017-01-20", "2021-01-01"), "B_2025": ("2025-01-20", "2026-12-12"), "mid_2022_2024": ("2022-01-01", "2025-01-20")}


def posts():
    p = pd.read_pickle(R.LONG / "posts.pkl")
    tw = p.src == "twitter"
    # twitter archive is fixed UTC-5 (checked on 2019-08-23 tariff tweets); truth already ET-naive
    t = p.time.copy()
    t[tw] = (p.time[tw] + pd.Timedelta(hours=5)).dt.tz_localize("UTC").dt.tz_convert("America/New_York").dt.tz_localize(None)
    p = p.assign(time=t)
    p = p[~p.text.str.startswith("RT @")]
    p["cls"] = p.text.str.contains(ANY, flags=re.I, regex=True)
    return p[p.cls].sort_values("time")


def pv_t(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    t = (a.mean() - b.mean()) / math.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    return 0.5 * math.erfc(t / math.sqrt(2))


def p_binom(k, n):
    return 0.5 * math.erfc((k - n / 2) / math.sqrt(n / 4) / math.sqrt(2))


def main():
    P = posts()
    bars = R.load("SPX").tz_convert("America/New_York").tz_localize(None)
    bars = bars[(bars.index.time >= pd.Timestamp("09:30").time()) & (bars.index.time < pd.Timestamp("16:00").time())]
    close = bars.Close
    days = R.days_table("SPX")
    atr = days.atr
    res = {}
    for era, (lo, hi) in ERAS.items():
        pe = P[(P.time >= lo) & (P.time < hi)]
        # intraday posts, thinned to one per 60 min
        intra = pe[(pe.time.dt.time >= pd.Timestamp("09:35").time()) & (pe.time.dt.time <= pd.Timestamp("15:00").time())]
        keep, last = [], None
        for t in intra.time:
            if last is None or (t - last) >= pd.Timedelta(minutes=60):
                keep.append(t)
                last = t
        ev = []
        for t in keep:
            b0 = t.floor("5min")                          # bar containing the post; price before = prior bar close
            try:
                p0 = close.loc[b0 - pd.Timedelta(minutes=5)]
                p5 = close.loc[b0 + pd.Timedelta(minutes=5) - pd.Timedelta(minutes=5)]   # close of the post's bar
                p60 = close.loc[b0 + pd.Timedelta(minutes=55)]
                a = atr.loc[pd.Timestamp(t.date())]
            except KeyError:
                continue
            ev.append({"t": t, "slot": b0.time(), "m60": abs(p60 - p0) / a, "r5": p5 - p0, "r55": p60 - p5})
        ev = pd.DataFrame(ev)
        post_days = set(pe.time.dt.date)
        # baseline: same slots on non-post days in era
        cl = close[(close.index >= lo) & (close.index < hi)]
        base = []
        if len(ev):
            for slot in set(ev.slot):
                s0 = cl[cl.index.time == (pd.Timestamp.combine(pd.Timestamp("2000-01-01"), slot) - pd.Timedelta(minutes=5)).time()]
                s60 = cl[cl.index.time == (pd.Timestamp.combine(pd.Timestamp("2000-01-01"), slot) + pd.Timedelta(minutes=55)).time()]
                s0.index, s60.index = s0.index.normalize(), s60.index.normalize()
                j = pd.concat([s0.rename("a"), s60.rename("b")], axis=1).dropna()
                j = j[[d.date() not in post_days for d in j.index]]
                j = j.join(atr.rename("atr"), how="inner")
                base += list(((j.b - j.a).abs() / j.atr).values)
        out = {"intraday_posts": len(ev)}
        if len(ev) > 20:
            ratio = ev.m60.mean() / np.mean(base)
            out["R34-1"] = {"post_move_atr": round(float(ev.m60.mean()), 3), "base_move_atr": round(float(np.mean(base)), 3),
                            "ratio": round(float(ratio), 2), "p": pv_t(ev.m60, base)}
            e = ev[(ev.r5 != 0) & (ev.r55 != 0)]
            k = int((np.sign(e.r5) == np.sign(e.r55)).sum())
            n = len(e)
            out["R34-2"] = {"n": n, "continue_pct": round(k / n * 100, 1), "p_continue": p_binom(k, n), "p_reverse": p_binom(n - k, n)}
        # R34-3 overnight
        on = pe[(pe.time.dt.time >= pd.Timestamp("16:00").time()) | (pe.time.dt.time <= pd.Timestamp("09:25").time())]
        on_day = on.time.map(lambda t: (t + pd.Timedelta(days=1)).date() if t.time() >= pd.Timestamp("16:00").time() else t.date())
        dd = days[(days.index >= lo) & (days.index < hi)]
        flag = pd.Series([d.date() in set(on_day) for d in dd.index], index=dd.index)
        g = dd.gap_atr.abs()
        if flag.sum() > 20 and (~flag).sum() > 20:
            out["R34-3"] = {"days_with": int(flag.sum()), "gap_with": round(float(g[flag].mean()), 3),
                            "gap_without": round(float(g[~flag].mean()), 3),
                            "ratio": round(float(g[flag].mean() / g[~flag].mean()), 2), "p": pv_t(g[flag], g[~flag])}
        res[era] = out
        print(era, json.dumps(out, default=float), flush=True)
    A, B = res["A_2017_2020"], res["B_2025"]
    v = {}
    v["R34-1"] = all(x.get("R34-1", {}).get("ratio", 0) >= 1.15 and x["R34-1"]["p"] < 0.01 for x in (A, B))
    v["R34-2"] = (all(x.get("R34-2", {}).get("continue_pct", 50) > 55 and x["R34-2"]["p_continue"] < 0.05 for x in (A, B)) or
                  all(x.get("R34-2", {}).get("continue_pct", 50) < 45 and x["R34-2"]["p_reverse"] < 0.05 for x in (A, B)))
    v["R34-3"] = all(x.get("R34-3", {}).get("ratio", 0) >= 1.15 and x["R34-3"]["p"] < 0.01 for x in (A, B))
    res["verdict"] = v
    print(v)
    (ROOT / "history" / "round34_results.json").write_text(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
