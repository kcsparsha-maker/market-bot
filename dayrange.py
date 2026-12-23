"""Day-range predictor: where today's HIGH and LOW will likely land. No direction call.

Tested (history/preregistered_range.md), 2020-2026 out of sample on SPY, QQQ, NVDA, TSLA, AAPL, MU:
- ER = average of the last 10 daily ranges ((High-Low)/prior close).
- From the 9:30 open, the high stayed under open + K_UP*ER and the low above open - K_DN*ER.
  80% band: each side held 78-83% of days, both together 59-62%.
  50% band: each side held about half the days ("typical" high / low).
Before the open the anchor is the latest pre-market price (rougher: the open can still gap).
"""
from __future__ import annotations

import pandas as pd

K = {50: (0.40, 0.40), 80: (0.77, 0.84)}    # fit on 2010-2019, averaged over the six tickers


def predict(daily: pd.DataFrame, today_rth: pd.DataFrame, ref: float, session) -> dict | None:
    d = daily[daily.index.date < session]
    if len(d) < 12:
        return None
    rng = ((d["High"] - d["Low"]) / d["Close"].shift(1)).dropna()
    er = float(rng.iloc[-10:].mean())
    opened = today_rth is not None and not today_rth.empty
    anchor = float(today_rth["Open"].iloc[0]) if opened else float(ref)
    out = {"anchor": round(anchor, 2), "anchor_is_open": bool(opened), "er_pct": round(er * 100, 2),
           "er_dollars": round(er * anchor, 2)}
    for p, (ku, kd) in K.items():
        out[f"high_{p}"] = round(anchor * (1 + ku * er), 2)
        out[f"low_{p}"] = round(anchor * (1 - kd * er), 2)
    if opened:
        hi, lo = float(today_rth["High"].max()), float(today_rth["Low"].min())
        out.update(so_far_high=round(hi, 2), so_far_low=round(lo, 2),
                   used_pct=round(100 * (hi - lo) / (er * anchor), 0) if er > 0 else None)
    return out


def text(r: dict) -> str:
    a = "today's open" if r["anchor_is_open"] else "the pre-market price (the open can still gap)"
    s = (f"Likely range: high under ${r['high_80']:.2f} and low above ${r['low_80']:.2f} "
         f"(each holds about 8 in 10 days; both together about 6 in 10). Typical: ${r['low_50']:.2f} to "
         f"${r['high_50']:.2f}. Normal day = about ${r['er_dollars']:.2f} high to low, from {a}.")
    if r.get("used_pct") is not None:
        s += f" So far ${r['so_far_low']:.2f} to ${r['so_far_high']:.2f}: {r['used_pct']:.0f}% of a normal day's range used."
    return s
