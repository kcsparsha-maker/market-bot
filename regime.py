"""
Market regime on free daily data.

Rules adapted from tradermonty/claude-trading-skills (which need a paid FMP key):
  * ibd-distribution-day-monitor: a distribution day (DD) is a close down >= 0.2% on higher
    volume than the prior session. It stays active for 25 sessions, unless the index later
    closes 5% above the DD close. Risk levels: SEVERE d25>=6 or d15>=4 (or d25>=5 below the
    50-day); HIGH d25>=5, d15>=3 or d5>=2; CAUTION d25>=3; else NORMAL.
  * ftd-detector: after a >=3% pullback, day 1 of a rally attempt is the first up close off
    the low. A follow-through day (FTD) is day 4-10 with a gain >= 1.25% on higher volume.
    The attempt fails if price undercuts the rally low.
  * market-top-detector: weighted top-risk score. Here: distribution 35%, index technicals
    25%, defensive rotation 20%, breadth (equal-weight vs cap-weight) 20%. The leading-stock
    and sentiment parts need data we don't have for free.

All functions take daily frames (index = dates, columns Open High Low Close Volume),
oldest first, and only look at rows up to and including the last row: no peeking.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

DD_MIN_DECLINE = -0.002
DD_EXPIRY = 25
DD_INVALIDATE = 0.05
FTD_MIN_GAIN = 0.0125
CORRECTION_MIN = 0.03

DEFENSIVE = ["XLU", "XLP", "XLV"]
OFFENSIVE = ["XLK", "XLY", "XLC"]


# --------------------------------------------------------------------------- distribution days
def distribution_days(d: pd.DataFrame) -> dict:
    """Active distribution days as of the last row of d."""
    c, v = d["Close"].values, d["Volume"].values
    n = len(d)
    out = []
    for i in range(max(1, n - DD_EXPIRY - 1), n):
        if v[i] <= 0 or v[i - 1] <= 0:
            continue
        chg = c[i] / c[i - 1] - 1
        if chg <= DD_MIN_DECLINE and v[i] > v[i - 1]:
            age = n - 1 - i
            if age > DD_EXPIRY:
                continue
            later = c[i + 1:]
            if len(later) and later.max() >= c[i] * (1 + DD_INVALIDATE):
                continue
            out.append({"date": d.index[i], "age": age, "chg": chg})
    d5 = sum(1 for x in out if x["age"] <= 5)
    d15 = sum(1 for x in out if x["age"] <= 15)
    d25 = len(out)
    below50 = len(c) >= 50 and c[-1] < c[-50:].mean()
    if d25 >= 6 or d15 >= 4 or (below50 and d25 >= 5):
        risk = "SEVERE"
    elif d25 >= 5 or d15 >= 3 or d5 >= 2:
        risk = "HIGH"
    elif d25 >= 3:
        risk = "CAUTION"
    else:
        risk = "NORMAL"
    return {"d5": d5, "d15": d15, "d25": d25, "risk": risk, "days": out, "below50": bool(below50)}


# --------------------------------------------------------------------------- follow-through day
def ftd_state(d: pd.DataFrame, lookback: int = 80) -> dict:
    """Simplified IBD rally/FTD state machine run over the last `lookback` sessions."""
    d = d.iloc[-lookback - 1:]
    c, v, lo = d["Close"].values, d["Volume"].values, d["Low"].values
    state, peak, rally_low, day, ftd_date, ftd_peak = "uptrend", c[0], None, 0, None, None
    for i in range(1, len(d)):
        if state in ("uptrend", "confirmed"):
            peak = max(peak, c[i])
            if state == "confirmed":
                ftd_peak = max(ftd_peak, c[i])
                if c[i] <= ftd_peak * 0.90:
                    state, rally_low, day = "correction", None, 0
                    continue
            if c[i] <= peak * (1 - CORRECTION_MIN):
                state, rally_low, day = "correction", lo[i], 0
            continue
        if state == "correction":
            if rally_low is None or lo[i] < rally_low:
                rally_low, day = lo[i], 0
                continue
            if c[i] > c[i - 1] and day == 0:
                day = 1
                state = "rally"
            continue
        if state == "rally":
            if lo[i] < rally_low:
                state, rally_low, day = "correction", lo[i], 0
                continue
            day += 1
            gain = c[i] / c[i - 1] - 1
            if 4 <= day <= 10 and gain >= FTD_MIN_GAIN and v[i] > v[i - 1]:
                state, ftd_date, ftd_peak, peak = "confirmed", d.index[i], c[i], c[i]
            elif day > 10 and c[i] >= peak:
                state = "uptrend"          # recovered without a textbook FTD
    label = {
        "uptrend": "Uptrend (no recent pullback of 3%+)",
        "confirmed": f"Uptrend confirmed by a follow-through day on {ftd_date:%b %d}" if ftd_date is not None else "Uptrend confirmed",
        "correction": "Pullback / correction: no rally attempt yet",
        "rally": (f"Rally attempt, day {day} (a follow-through day can come on day 4-10)" if day <= 10
                  else f"Rally attempt, day {day}, no follow-through day yet"),
    }[state]
    return {"state": state, "day": day, "ftd_date": ftd_date, "label": label,
            "drawdown": float(c[-1] / max(c) - 1)}


# --------------------------------------------------------------------------- top risk
def _ret(d: pd.DataFrame, n: int) -> float:
    c = d["Close"]
    return float(c.iloc[-1] / c.iloc[-1 - n] - 1) if len(c) > n else 0.0


def top_risk(index: pd.DataFrame, sectors: dict[str, pd.DataFrame] | None = None,
             rsp: pd.DataFrame | None = None, spy: pd.DataFrame | None = None) -> dict:
    """0-100 heuristic. Higher = more signs of a market top."""
    parts, why = {}, []
    dd = distribution_days(index)
    parts["distribution"] = min(100, dd["d25"] / 6 * 100)
    if dd["d25"] >= 3:
        why.append(f"{dd['d25']} distribution days in the last 25 sessions")

    c = index["Close"]
    ema21 = c.ewm(span=21).mean().iloc[-1]
    sma50 = c.rolling(50).mean().iloc[-1]
    sma200 = c.rolling(200).mean().iloc[-1] if len(c) >= 200 else np.nan
    tech = 0
    if c.iloc[-1] < ema21:
        tech += 30
        why.append("below its 21-day average")
    if c.iloc[-1] < sma50:
        tech += 40
        why.append("below its 50-day average")
    if not np.isnan(sma200) and sma50 < sma200:
        tech += 30
    parts["technical"] = tech

    if sectors:
        rel = []
        for n in (10, 20):
            de = np.mean([_ret(sectors[s], n) for s in DEFENSIVE if s in sectors])
            of = np.mean([_ret(sectors[s], n) for s in OFFENSIVE if s in sectors])
            rel.append(de - of)
        r = float(np.mean(rel))
        parts["defensive"] = float(np.clip(50 + r * 1000, 0, 100))   # +5% -> 100, -5% -> 0
        if r > 0.02:
            why.append("money rotating into defensive sectors (utilities, staples, health care)")

    if rsp is not None and spy is not None and len(rsp) > 21 and len(spy) > 21:
        b = _ret(rsp, 20) - _ret(spy, 20)
        near_high = spy["Close"].iloc[-1] >= spy["Close"].iloc[-60:].max() * 0.98
        s = float(np.clip(50 - b * 1000, 0, 100))
        if near_high and b < -0.02:
            s = min(100, s + 20)
            why.append("index near highs but the average stock is lagging (narrow market)")
        parts["breadth"] = s

    w = {"distribution": 0.35, "technical": 0.25, "defensive": 0.20, "breadth": 0.20}
    tot = sum(w[k] for k in parts)
    score = sum(parts[k] * w[k] for k in parts) / tot if tot else 0
    zone = ("High" if score >= 60 else "Elevated" if score >= 40 else "Normal" if score >= 20 else "Low")
    return {"score": round(score), "zone": zone, "parts": {k: round(v) for k, v in parts.items()},
            "why": why}


# --------------------------------------------------------------------------- one-shot snapshot
def snapshot(fetch) -> dict:
    """fetch(symbol) -> daily DataFrame (1y+). Used by the live bot."""
    spy, qqq = fetch("SPY"), fetch("QQQ")
    sectors = {}
    for s in DEFENSIVE + OFFENSIVE:
        try:
            sectors[s] = fetch(s)
        except Exception:
            pass
    try:
        rsp = fetch("RSP")
    except Exception:
        rsp = None
    out = {}
    for name, df in (("SPY", spy), ("QQQ", qqq)):
        dd = distribution_days(df)
        dd["days"] = [{"date": f"{x['date']:%b %d}", "chg": round(x["chg"] * 100, 2)} for x in dd["days"]]
        out[name] = {"dist": dd, "ftd": ftd_state(df)}
        out[name]["ftd"].pop("ftd_date", None)
    top = top_risk(spy, sectors, rsp, spy)
    order = ["NORMAL", "CAUTION", "HIGH", "SEVERE"]
    worst = max(out["SPY"]["dist"]["risk"], out["QQQ"]["dist"]["risk"], key=order.index)
    out["top"] = top
    out["dist_risk"] = worst
    out["summary"] = plain_summary(out)
    return out


RESULTS = Path(__file__).resolve().parent / "history" / "regime_results.json"


def plain_summary(r: dict) -> str:
    """Only says what the 1999-2026 SPY test supports: swing size, not direction."""
    try:
        res = json.loads(RESULTS.read_text())
    except Exception:
        res = None
    top, ftd, d25 = r["top"], r["SPY"]["ftd"], r["SPY"]["dist"]["d25"]
    parts = [f"{ftd['label']}."]
    if res:
        base = res["all"]
        st = res["by_ftd"].get(ftd["state"])
        if st and st["range_atr"] >= base["range_atr"] * 1.1:
            parts.append(f"In past markets like this, the next day's swing averaged {st['range_atr'] / base['range_atr']:.0%} "
                         f"of a normal day's. Expect bigger moves.")
        elif st and st["range_atr"] <= base["range_atr"] * 0.95:
            parts.append("In past markets like this, days were a bit calmer than normal.")
        tz = res["by_top"].get(top["zone"])
        if tz:
            parts.append(f"Market-top risk {top['zone'].lower()} ({top['score']}/100): historically the worst dip over the next "
                         f"month averaged {tz['mdd20']}% (vs {base['mdd20']}% overall), yet {tz['fwd20_up']:.0f}% of those months "
                         f"still ended higher.")
    else:
        parts.append(f"Market-top risk {top['zone'].lower()} ({top['score']}/100).")
    parts.append(f"{d25} distribution days (big-fund selling days) in 25 sessions. Tested on 28 years of SPY: this did "
                 f"not predict direction or whether breakouts held, so it's context, not a signal.")
    return " ".join(parts)
