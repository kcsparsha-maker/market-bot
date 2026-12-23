"""Extra ICT-style levels for the website (display/confluence only; ICT ideas did not show an edge in rounds 63 etc.).

compute() returns a list of dicts: {code, name, price, weight, kind, note}. All inputs are bars that already happened.
  - Order blocks (1h): last opposite candle before a displacement that broke the prior swing, still unmitigated
  - Liquidity pools: equal highs / equal lows on 15m bars over 5 sessions (buy-side / sell-side liquidity)
  - OTE: 62% / 70.5% / 79% retracement of the last 10-day swing, plus equilibrium (50%)
  - NWOG / NDOG: new-week and new-day opening gaps (Friday/prior 16:00 close vs next first trade)
  - 8:30 open (ICT New York open), intraday 15m fair value gaps (unfilled, near price)
"""
from __future__ import annotations

from datetime import datetime, time as dtime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ET = ZoneInfo("America/New_York")


def _rs(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    return df.resample(rule, label="left", closed="left").agg(
        {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna(subset=["Close"])


def order_blocks(h1: pd.DataFrame, ref: float, atr: float, k: int = 3) -> list[dict]:
    out = []
    if len(h1) < 12:
        return out
    o, h, l, c = (h1[x].to_numpy() for x in ("Open", "High", "Low", "Close"))
    body = np.abs(c - o)
    avg = pd.Series(body).rolling(20, min_periods=5).mean().to_numpy()
    for i in range(5, len(h1) - 1):
        disp = body[i + 1] > 1.8 * (avg[i] if np.isfinite(avg[i]) else body[i + 1])
        if not disp:
            continue
        if c[i] < o[i] and c[i + 1] > o[i + 1] and c[i + 1] > h[max(0, i - k):i].max():          # bullish OB
            lo, hi = l[i], max(o[i], c[i])
            if not (l[i + 2:] < lo).any() and abs(ref - hi) <= 2.5 * atr:
                out.append({"code": "OB+", "name": "bullish order block (1h)", "price": float(hi), "lo": float(lo), "weight": 2,
                            "kind": "ob", "note": f"{h1.index[i]:%a %H:%M}: last down candle before a strong up move"})
        if c[i] > o[i] and c[i + 1] < o[i + 1] and c[i + 1] < l[max(0, i - k):i].min():          # bearish OB
            lo, hi = min(o[i], c[i]), h[i]
            if not (h[i + 2:] > hi).any() and abs(ref - lo) <= 2.5 * atr:
                out.append({"code": "OB-", "name": "bearish order block (1h)", "price": float(lo), "hi": float(hi), "weight": 2,
                            "kind": "ob", "note": f"{h1.index[i]:%a %H:%M}: last up candle before a strong down move"})
    return out[-4:]


def liquidity(m15: pd.DataFrame, ref: float, atr: float) -> list[dict]:
    """Equal highs/lows: two or more 15m swing points within 0.06 ATR of each other, not yet taken."""
    out = []
    if len(m15) < 20:
        return out
    h, l = m15["High"].to_numpy(), m15["Low"].to_numpy()
    sh = [i for i in range(2, len(h) - 2) if h[i] >= h[i - 2:i + 3].max()]
    sl = [i for i in range(2, len(l) - 2) if l[i] <= l[i - 2:i + 3].min()]
    tol = 0.06 * atr
    seen = set()
    for idx, arr, code, name, kind in ((sh, h, "EQH", "equal highs = buy-side liquidity", "liq"),
                                       (sl, l, "EQL", "equal lows = sell-side liquidity", "liq")):
        for a in range(len(idx)):
            for b in range(a + 1, len(idx)):
                i, j = idx[a], idx[b]
                if abs(arr[i] - arr[j]) <= tol and j - i >= 3:
                    lvl = (arr[i] + arr[j]) / 2
                    after = arr[j + 1:]
                    taken = (after > lvl + tol).any() if code == "EQH" else (after < lvl - tol).any()
                    key = (code, round(lvl / max(tol, 1e-9)))
                    if not taken and key not in seen and abs(lvl - ref) <= 2.5 * atr:
                        seen.add(key)
                        out.append({"code": code, "name": name, "price": float(lvl), "weight": 2, "kind": kind,
                                    "note": f"touched {m15.index[i]:%a %H:%M} and {m15.index[j]:%a %H:%M}"})
    out.sort(key=lambda d: abs(d["price"] - ref))
    return out[:4]


def ote(dd: pd.DataFrame, ref: float) -> list[dict]:
    x = dd.iloc[-10:]
    if len(x) < 5:
        return []
    hi, lo = float(x["High"].max()), float(x["Low"].min())
    up = x["High"].idxmax() > x["Low"].idxmin()           # swing went low -> high: retracements are below the high
    rng = hi - lo
    out = [{"code": "EQ", "name": "equilibrium (50% of the 10-day range)", "price": lo + rng / 2, "weight": 2, "kind": "pd",
            "note": f"above = premium, below = discount (range {lo:,.2f}-{hi:,.2f})"}]
    for f, w in ((0.62, 1), (0.705, 2), (0.79, 1)):
        p = hi - f * rng if up else lo + f * rng
        out.append({"code": f"OTE{int(f * 1000) / 10:g}", "name": f"OTE {f:.1%} retracement ({'long' if up else 'short'} zone)",
                    "price": p, "weight": w, "kind": "ote", "note": f"last 10-day swing {'up' if up else 'down'}"})
    return out


def gaps(intra: pd.DataFrame, session) -> list[dict]:
    out = []
    t = intra.index.time
    rth = intra[(t >= dtime(9, 30)) & (t < dtime(16, 0))]
    days = sorted(set(rth.index.date))
    if len(days) < 2:
        return out
    last_day = days[-1] if days[-1] < session else days[-2] if len(days) > 1 else None
    if last_day is None:
        return out
    close = float(rth[rth.index.date == last_day]["Close"].iloc[-1])
    nxt = intra[[d > last_day for d in intra.index.date]]                 # first trade of the NEXT day (pre-market)
    if len(nxt):
        op = float(nxt["Open"].iloc[0])
        code, name = ("NWOG", "new-week opening gap") if nxt.index[0].weekday() < last_day.weekday() else ("NDOG", "new-day opening gap")
        if abs(op - close) > 1e-6:
            out += [{"code": code, "name": f"{name} edge", "price": close, "weight": 2, "kind": "gap",
                     "note": f"{last_day:%a} close {close:,.2f} vs first trade {op:,.2f}"},
                    {"code": code, "name": f"{name} edge", "price": op, "weight": 1, "kind": "gap", "note": "first trade after the close"},
                    {"code": code + "-CE", "name": f"{name} midpoint", "price": (op + close) / 2, "weight": 2, "kind": "gap",
                     "note": "consequent encroachment (50%)"}]
    return out


def ny_open(intra: pd.DataFrame, session) -> list[dict]:
    b = intra[(intra.index >= datetime.combine(session, dtime(8, 30), ET)) & (intra.index < datetime.combine(session, dtime(8, 35), ET))]
    if len(b):
        return [{"code": "830-Open", "name": "8:30 open (ICT New York open)", "price": float(b["Open"].iloc[0]), "weight": 2,
                 "kind": "open", "note": "first 5-minute bar at 8:30 ET"}]
    return []


def fvg_intraday(m15: pd.DataFrame, ref: float, atr: float) -> list[dict]:
    out = []
    x = m15.iloc[-120:]
    h, l = x["High"].to_numpy(), x["Low"].to_numpy()
    for i in range(2, len(x)):
        for top, bot, code, name in ((l[i], h[i - 2], "iFVG+", "15m bullish fair value gap"),
                                     (l[i - 2], h[i], "iFVG-", "15m bearish fair value gap")):
            if top - bot > 0.1 * atr / 4:
                after = x.iloc[i + 1:]
                filled = (after["Low"] <= bot).any() if code == "iFVG+" else (after["High"] >= top).any()
                if not filled and min(abs(top - ref), abs(bot - ref)) <= 1.5 * atr:
                    out.append({"code": code, "name": name, "price": float((top + bot) / 2), "top": float(top), "bot": float(bot),
                                "weight": 1, "kind": "fvg", "note": f"{x.index[i]:%a %H:%M}, {bot:,.2f}-{top:,.2f}"})
    out.sort(key=lambda d: abs(d["price"] - ref))
    return out[:4]


def killzone(now: datetime) -> dict:
    t = now.astimezone(ET).time()
    zones = [("Asia", dtime(20, 0), dtime(23, 59, 59)), ("London", dtime(2, 0), dtime(5, 0)),
             ("New York AM", dtime(8, 30), dtime(11, 0)), ("New York lunch", dtime(12, 0), dtime(13, 0)),
             ("New York PM", dtime(13, 30), dtime(16, 0))]
    for name, a, b in zones:
        if a <= t < b:
            return {"now": name, "list": [(n, a.strftime("%H:%M"), b.strftime("%H:%M")) for n, a, b in zones]}
    return {"now": None, "list": [(n, a.strftime("%H:%M"), b.strftime("%H:%M")) for n, a, b in zones]}


def compute(intra: pd.DataFrame, dd: pd.DataFrame, ref: float, atr: float, session, now: datetime) -> dict:
    out: list[dict] = []
    if intra is not None and not intra.empty:
        m15, h1 = _rs(intra, "15min"), _rs(intra, "60min")
        for fn in (lambda: order_blocks(h1, ref, atr), lambda: liquidity(m15, ref, atr), lambda: gaps(intra, session),
                   lambda: ny_open(intra, session), lambda: fvg_intraday(m15, ref, atr)):
            try:
                out += fn()
            except Exception:
                pass
    try:
        out += ote(dd, ref)
    except Exception:
        pass
    for d in out:
        d["price"] = round(float(d["price"]), 2)
        d["dist_pct"] = round(100 * (d["price"] / ref - 1), 2)
    out.sort(key=lambda d: -d["price"])
    return {"levels": out, "killzone": killzone(now)}
