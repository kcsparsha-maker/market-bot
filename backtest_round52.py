"""Round 52: Kalshi S&P 500 range contracts vs SPY-0DTE-implied fair probability. See history/preregistered_round52.md."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_round22 as R22
import backtest_round51 as K51
from backtest_round44a import Quotes

ROOT = Path(__file__).resolve().parent


def digital(qs, hm):
    """Return (xs, P(close > x)) from adjacent-strike call and put mids at hm."""
    out = []
    try:
        s = qs.q.loc[hm]
    except KeyError:
        return None
    s = s[(s.bid > 0) & (s.ask > 0)]
    try:
        c = s.xs("CALL", level="right")
        p = s.xs("PUT", level="right")
    except KeyError:
        return None
    cm, pm = (c.bid + c.ask) / 2, (p.bid + p.ask) / 2
    ks = sorted(set(cm.index) & set(pm.index))
    for a, b in zip(ks[:-1], ks[1:]):
        w = b - a
        if w <= 0 or w > 2.5:
            continue
        dc = (cm[a] - cm[b]) / w
        dp = 1 - (pm[b] - pm[a]) / w
        out.append(((a + b) / 2, (dc + dp) / 2))
    if len(out) < 5:
        return None
    xs = np.array([x for x, _ in out])
    ys = np.clip(np.minimum.accumulate(np.array([y for _, y in out])), 0, 1)
    return xs, ys


def p_above(dg, x):
    xs, ys = dg
    if x <= xs[0]:
        return float(ys[0]) if x > xs[0] - 5 else 1.0
    if x >= xs[-1]:
        return float(ys[-1]) if x < xs[-1] + 5 else 0.0
    return float(np.interp(x, xs, ys))


def main():
    snaps = pd.read_pickle(ROOT / "history" / "long" / "r51_kalshi.pkl") if (ROOT / "history" / "long" / "r51_kalshi.pkl").exists() else K51.build()
    ms = {m["ticker"]: m for m in json.loads((K51.K / "all_markets_KXINX.json").read_text(encoding="utf-8"))}
    spx = R22.load("SPX").tz_convert("America/New_York").tz_localize(None).Close
    rows = []
    for day, g in snaps.groupby("day"):
        qs = Quotes("SPY", day)
        if not qs.ok:
            continue
        for hh, gg in g.groupby("snap"):
            hm = f"{hh:02d}:00"
            S = qs.spot(hm)
            dg = digital(qs, hm)
            bar = day + pd.Timedelta(hours=hh) - pd.Timedelta(minutes=5)
            if S is None or dg is None or bar not in spx.index:
                continue
            r = float(spx[bar]) / S
            for _, x in gg.iterrows():
                m = ms.get(x.ticker, {})
                st, lo, hi = m.get("strike_type"), m.get("floor_strike"), m.get("cap_strike")
                if st == "between" and lo is not None and hi is not None:
                    fair = p_above(dg, float(lo) / r) - p_above(dg, float(hi) / r)
                elif st == "greater" and lo is not None:
                    fair = p_above(dg, float(lo) / r)
                elif st == "less" and hi is not None:
                    fair = 1 - p_above(dg, float(hi) / r)
                else:
                    continue
                rows.append({**x.to_dict(), "fair": max(0.0, min(1.0, fair)), "spx": float(spx[bar])})
    d = pd.DataFrame(rows)
    d.to_pickle(ROOT / "history" / "long" / "r52_kalshi_fair.pkl")
    print("matched snapshots", len(d), "days", d.day.nunique())
    g = d[d.snap == 12].copy()
    g["fb"] = pd.cut(g.fair, [-.01, .05, .10, .20, .40, .60, .80, .90, .95, 1.01])
    print("\nAt 12:00: options-fair bucket vs Kalshi mid vs how often Yes won")
    print(g.groupby("fb", observed=True).agg(n=("yes", "size"), fair=("fair", "mean"), kalshi=("mid", "mean"), won=("yes", "mean")).round(3).to_string())
    for hh in (12, 15):
        for margin in (0.05, 0.03, 0.10):
            x = d[d.snap == hh]
            by = x[x.fair - x.ya >= margin].copy()
            by["ret"] = (by.yes.astype(float) - (by.ya + K51.fee(by.ya))) / (by.ya + K51.fee(by.ya))
            bn = x[x.yb - x.fair >= margin].copy()
            cn = (1 - bn.yb) + K51.fee(1 - bn.yb)
            bn["ret"] = ((~bn.yes).astype(float) - cn) / cn
            both = pd.concat([by.assign(side="yes"), bn.assign(side="no")])
            tag = " (PRIMARY)" if (hh == 12 and margin == 0.05) else ""
            print()
            print(K51.line(f"M {hh}:00 margin {margin:.2f}{tag}", both))
            print(K51.line("   buy Yes side", by))
            print(K51.line("   buy No side", bn))


if __name__ == "__main__":
    main()
