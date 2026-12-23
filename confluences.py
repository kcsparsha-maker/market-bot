"""
Confluence engine shared by the live bot and the backtest.

compute() only ever looks at data it is handed. The caller is responsible for
cutting every frame off at the decision time (e.g. 9:30 ET), so the same code
can't peek at the future in a backtest and runs unchanged live.

Groups:
  base  - the original bot factors (trend, momentum, futures, VIX, dollar/yields, gap)
  ict   - ICT concepts (daily bias, Judas swing, midnight open, SMT, market structure,
          fair value gaps, premium/discount)
  extra - other well-known edges (RSI(2) mean reversion)
News and options positioning are live-only (no point-in-time history) and are
added by bot.py on top of these.
"""
from __future__ import annotations

import json
import math
from datetime import date, datetime, time as dtime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ET = ZoneInfo("America/New_York")

WEIGHTS = {
    "trend": 20, "momentum": 10, "futures": 20, "vix": 10, "fx": 10, "gap": 10,
    "ict_daily_bias": 15, "ict_judas": 10, "ict_midnight": 10, "ict_smt": 10,
    "ict_structure": 15, "ict_fvg": 5, "ict_pd": 5,
    "rsi2": 10,
    "news_830": 10, "fx_overnight": 10, "fx_news": 5,
}
GROUP = {k: ("ict" if k.startswith("ict_") else "extra" if k == "rsi2" else
             "news" if k in ("news_830", "fx_overnight", "fx_news") else "base") for k in WEIGHTS}

# Fed decision days (published in advance by the Federal Reserve)
FOMC = {date.fromisoformat(d) for d in [
    "2022-01-26", "2022-03-16", "2022-05-04", "2022-06-15", "2022-07-27", "2022-09-21", "2022-11-02", "2022-12-14",
    "2023-02-01", "2023-03-22", "2023-05-03", "2023-06-14", "2023-07-26", "2023-09-20", "2023-11-01", "2023-12-13",
    "2024-01-31", "2024-03-20", "2024-05-01", "2024-06-12", "2024-07-31", "2024-09-18", "2024-11-07", "2024-12-18",
    "2025-01-29", "2025-03-19", "2025-05-07", "2025-06-18", "2025-07-30", "2025-09-17", "2025-10-29", "2025-12-10",
    "2026-01-28", "2026-03-18", "2026-04-29", "2026-06-17", "2026-07-29", "2026-09-16", "2026-10-28", "2026-12-09",
]}

# ICT liquidity pools used for the break-and-continue plan
LIQUIDITY = {"PDH", "PDL", "Asia-High", "Asia-Low", "London-High", "London-Low", "ON-High", "ON-Low",
             "Prev-Week-High", "Prev-Week-Low", "Midnight-Open", "FVG", "5d-High", "5d-Low"}
NAMES = {
    "trend": "Trend (20/50/200-day averages)", "momentum": "Momentum (RSI-14, 5-day move)",
    "futures": "Overnight futures", "vix": "Fear gauge (VIX)", "fx": "Dollar / yields / yen",
    "gap": "Gap size (fade big gaps)", "ict_daily_bias": "ICT daily bias (prior candle)",
    "ict_judas": "ICT Judas swing (London sweeps Asia)", "ict_midnight": "ICT midnight open",
    "ict_smt": "ICT SMT divergence (ES vs NQ)", "ict_structure": "ICT market structure (1h break)",
    "ict_fvg": "ICT fair value gap draw", "ict_pd": "ICT premium / discount",
    "rsi2": "RSI(2) mean reversion",
    "news_830": "8:30 news reaction (stocks)", "fx_overnight": "Forex overnight (EUR/USD, USD/JPY)",
    "fx_news": "8:30 news reaction (dollar)",
}


def clamp(x, lo=-1.0, hi=1.0):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return 0.0
    return float(max(lo, min(hi, x)))


def rsi(close: pd.Series, n: int = 14) -> float:
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = up / dn.replace(0, np.nan)
    v = 100 - 100 / (1 + rs.iloc[-1])
    return 50.0 if pd.isna(v) else float(v)


def atr14(daily: pd.DataFrame) -> float:
    tr = pd.concat([daily["High"] - daily["Low"], (daily["High"] - daily["Close"].shift()).abs(),
                    (daily["Low"] - daily["Close"].shift()).abs()], axis=1).max(axis=1)
    return float(tr.rolling(14).mean().iloc[-1])


def _win(df: pd.DataFrame, start: datetime, end: datetime) -> pd.DataFrame:
    return df[(df.index >= start) & (df.index < end)] if df is not None and len(df) else pd.DataFrame()


def fvgs(daily: pd.DataFrame, lookback: int = 40) -> list[dict]:
    """Unfilled daily fair value gaps (3-candle imbalances)."""
    d = daily.iloc[-lookback:]
    H, L = d["High"].values, d["Low"].values
    out = []
    for i in range(2, len(d)):
        if L[i] > H[i - 2]:                      # bullish gap
            lo, hi = H[i - 2], L[i]
            if i + 1 >= len(d) or L[i + 1:].min() > lo:
                out.append({"lo": float(lo), "hi": float(hi), "ce": float((lo + hi) / 2), "type": "bull"})
        elif H[i] < L[i - 2]:                    # bearish gap
            lo, hi = H[i], L[i - 2]
            if i + 1 >= len(d) or H[i + 1:].max() < hi:
                out.append({"lo": float(lo), "hi": float(hi), "ce": float((lo + hi) / 2), "type": "bear"})
    return out


def structure(bars: pd.DataFrame, k: int = 2) -> int:
    """Last break of structure on hourly bars: +1 broke a swing high, -1 broke a swing low."""
    if len(bars) < 2 * k + 3:
        return 0
    h, l, c = bars["High"].values, bars["Low"].values, bars["Close"].values
    swings = []  # (confirmed_at, kind, price)
    for i in range(k, len(bars) - k):
        if h[i] > h[i - k:i].max() and h[i] > h[i + 1:i + k + 1].max():
            swings.append((i + k, "H", h[i]))
        if l[i] < l[i - k:i].min() and l[i] < l[i + 1:i + k + 1].min():
            swings.append((i + k, "L", l[i]))
    state, sh, sl, si = 0, None, None, 0
    swings.sort()
    for j in range(len(bars)):
        while si < len(swings) and swings[si][0] < j:
            _, kind, p = swings[si]
            if kind == "H":
                sh = p
            else:
                sl = p
            si += 1
        if sh is not None and c[j] > sh:
            state, sh = 1, None
        elif sl is not None and c[j] < sl:
            state, sl = -1, None
    return state


def compute(sym: str, session: date, daily: pd.DataFrame, ref: float,
            es: pd.DataFrame, nq: pd.DataFrame, mac: dict) -> dict:
    """
    daily : SPY-style daily bars, ONLY rows before `session`
    ref   : price at decision time (the 9:30 open in backtests, live price when running)
    es/nq : hourly futures bars, ONLY bars that finished before decision time
    mac   : {"fchg","vix_chg","vix_lvl","dxy","tnx","jpy"} known at decision time
    Returns {"feats": {name: value in [-1,1]}, "why": {name: (tone, plain text)}, "levels": [...]}.
    """
    f, why, levels = {}, {}, []
    c = float(daily["Close"].iloc[-1])
    atr = atr14(daily)
    pd_date = daily.index[-1].date()

    # ---------------- base
    sma = {k: float(daily["Close"].rolling(k).mean().iloc[-1]) for k in (20, 50, 200) if len(daily) >= k}
    f["trend"] = sum((0.35 if c > sma.get(20, c) else -0.35, 0.35 if c > sma.get(50, c) else -0.35,
                      0.3 if c > sma.get(200, c) else -0.3))
    up_ = [k for k, v in sma.items() if c > v]
    dn_ = [k for k, v in sma.items() if c <= v]
    why["trend"] = (("good", "Price is above its 20, 50 and 200-day averages, so the bigger trend is up.") if not dn_ else
                    ("bad", "Price is below its 20, 50 and 200-day averages, so the bigger trend is down.") if not up_ else
                    ("meh", f"Mixed trend: above the {'/'.join(map(str, up_))}-day average, below the {'/'.join(map(str, dn_))}-day."))
    r14 = rsi(daily["Close"])
    ret5 = c / float(daily["Close"].iloc[-6]) - 1 if len(daily) > 6 else 0.0
    mom = clamp((r14 - 50) / 25) * 0.5 + clamp(ret5 / (atr / c * 2.2)) * 0.5
    mom += -0.4 if r14 > 75 else 0.4 if r14 < 25 else 0
    f["momentum"] = clamp(mom)
    why["momentum"] = ("good" if f["momentum"] > 0.1 else "bad" if f["momentum"] < -0.1 else "meh",
                       f"{'Up' if ret5 >= 0 else 'Down'} {abs(ret5) * 100:.1f}% over 5 days (RSI {r14:.0f}).")
    gap = ref / c - 1
    fchg = mac.get("fchg", 0.0) or 0.0
    lead = fchg if sym in ("SPY", "QQQ", "IWM", "DIA") else (fchg + gap) / 2
    f["futures"] = clamp(lead / 0.008)
    why["futures"] = ("good" if fchg > 0.001 else "bad" if fchg < -0.001 else "meh",
                      f"Futures are {'up' if fchg >= 0 else 'down'} {abs(fchg) * 100:.2f}% overnight.")
    vchg, vlvl = mac.get("vix_chg", 0.0) or 0.0, mac.get("vix_lvl", 18.0) or 18.0
    f["vix"] = clamp(-vchg / 0.06)
    why["vix"] = ("good" if vchg < -0.03 else "bad" if vchg > 0.03 else "meh",
                  f"The fear gauge (VIX) is {vlvl:.1f} ({vchg * 100:+.0f}%).")
    fx = (clamp(-(mac.get("dxy") or 0) / 0.004) * 0.4 + clamp(-(mac.get("tnx") or 0) / 0.02) * 0.4
          + clamp((mac.get("jpy") or 0) / 0.006) * 0.2)
    f["fx"] = clamp(fx)
    why["fx"] = ("good" if fx > 0.2 else "bad" if fx < -0.2 else "meh",
                 "The dollar and bond yields are down, usually good for stocks." if fx > 0.2 else
                 "The dollar and/or yields are rising, usually a headwind for stocks." if fx < -0.2 else
                 "The dollar and bond yields are quiet.")
    ext = gap * c / atr
    f["gap"] = clamp(-ext / 2) if abs(ext) > 0.6 else 0.0
    why["gap"] = ("meh" if f["gap"] == 0 else "good" if f["gap"] > 0 else "bad",
                  f"Gapping {'up' if gap >= 0 else 'down'} {abs(gap) * 100:.1f}%" +
                  (", big gaps often partly fill." if f["gap"] else "."))

    # ---------------- ICT
    d1, d2 = daily.iloc[-1], daily.iloc[-2]
    if d1.High > d2.High and d1.Low < d2.Low:
        v = 0.5 if d1.Close > (d1.High + d1.Low) / 2 else -0.5
        t = "Yesterday took out both the prior high and low; it closed in the " + ("upper half (mild bullish)." if v > 0 else "lower half (mild bearish).")
    elif d1.Close > d2.High:
        v, t = 1.0, "Yesterday closed above the prior day's high, so the draw is higher (bullish)."
    elif d1.Close < d2.Low:
        v, t = -1.0, "Yesterday closed below the prior day's low, so the draw is lower (bearish)."
    elif d1.High > d2.High:
        v, t = -1.0, "Yesterday grabbed the prior high then closed back below it, a stop hunt (bearish)."
    elif d1.Low < d2.Low:
        v, t = 1.0, "Yesterday swept the prior low then closed back above it, a stop hunt (bullish)."
    else:
        v, t = 0.0, "Yesterday was an inside day, so there's no ICT daily bias."
    f["ict_daily_bias"] = v
    why["ict_daily_bias"] = ("good" if v > 0 else "bad" if v < 0 else "meh", t)

    have_fut = es is not None and len(es) > 10
    es_now = float(es["Close"].iloc[-1]) if have_fut else None
    ratio = ref / es_now if es_now else None   # converts ES prices to the ticker's scale
    s0 = datetime.combine(session, dtime(0, 0), ET)

    f["ict_judas"], why["ict_judas"] = 0.0, ("meh", "No London sweep of the Asian range.")
    f["ict_midnight"], why["ict_midnight"] = 0.0, ("meh", "Midnight open not available.")
    f["ict_smt"], why["ict_smt"] = 0.0, ("meh", "No SMT divergence between S&P and Nasdaq futures.")
    f["ict_structure"], why["ict_structure"] = 0.0, ("meh", "No clear hourly structure break.")
    if have_fut:
        asia = _win(es, s0 - timedelta(hours=4), s0)
        london = _win(es, s0 + timedelta(hours=2), s0 + timedelta(hours=5))
        if len(asia) >= 2 and len(london) >= 1:
            alo, ahi = asia["Low"].min(), asia["High"].max()
            llo, lhi = london["Low"].min(), london["High"].max()
            sw_lo, sw_hi = llo < alo, lhi > ahi
            if sw_lo and not sw_hi and es_now > alo:
                f["ict_judas"] = 1.0
                why["ict_judas"] = ("good", "London swept below the Asian-session low and price recovered, a bullish Judas swing.")
            elif sw_hi and not sw_lo and es_now < ahi:
                f["ict_judas"] = -1.0
                why["ict_judas"] = ("bad", "London swept above the Asian-session high and price fell back, a bearish Judas swing.")
            levels += [(alo * ratio, "Asia-Low", 2), (ahi * ratio, "Asia-High", 2),
                       (llo * ratio, "London-Low", 2), (lhi * ratio, "London-High", 2)]
        mid = _win(es, s0, s0 + timedelta(hours=1))
        if len(mid):
            mo = float(mid["Open"].iloc[0])
            f["ict_midnight"] = clamp((es_now - mo) / (0.25 * atr / ratio))
            why["ict_midnight"] = ("good" if es_now > mo else "bad",
                                   f"Price is {'above' if es_now > mo else 'below'} the midnight open (ICT 'true day open').")
            levels.append((mo * ratio, "Midnight-Open", 2))
        pd_rth_s = datetime.combine(pd_date, dtime(9, 30), ET)
        pd_rth_e = datetime.combine(pd_date, dtime(16, 0), ET)
        on_s = datetime.combine(pd_date, dtime(18, 0), ET)
        if nq is not None and len(nq) > 10:
            ep, npr = _win(es, pd_rth_s, pd_rth_e), _win(nq, pd_rth_s, pd_rth_e)
            eo, no = _win(es, on_s, s0 + timedelta(days=1)), _win(nq, on_s, s0 + timedelta(days=1))
            if len(ep) and len(npr) and len(eo) and len(no):
                el, nl = eo["Low"].min() < ep["Low"].min(), no["Low"].min() < npr["Low"].min()
                eh, nh = eo["High"].max() > ep["High"].max(), no["High"].max() > npr["High"].max()
                if el != nl and eh == nh:
                    f["ict_smt"] = 1.0
                    why["ict_smt"] = ("good", f"{'S&P' if el else 'Nasdaq'} futures made a lower low overnight but "
                                              f"{'Nasdaq' if el else 'S&P'} didn't, a bullish SMT divergence.")
                elif eh != nh and el == nl:
                    f["ict_smt"] = -1.0
                    why["ict_smt"] = ("bad", f"{'S&P' if eh else 'Nasdaq'} futures made a higher high overnight but "
                                             f"{'Nasdaq' if eh else 'S&P'} didn't, a bearish SMT divergence.")
        st = structure(es.iloc[-72:])
        f["ict_structure"] = float(st)
        if st:
            why["ict_structure"] = ("good" if st > 0 else "bad",
                                    f"Hourly futures last broke {'above a swing high (bullish)' if st > 0 else 'below a swing low (bearish)'}.")

    gaps = fvgs(daily)
    above = [g for g in gaps if g["lo"] > ref and g["lo"] - ref < 2 * atr]
    below = [g for g in gaps if g["hi"] < ref and ref - g["hi"] < 2 * atr]
    du = min((g["lo"] - ref for g in above), default=None)
    dd = min((ref - g["hi"] for g in below), default=None)
    if du is not None and (dd is None or du < dd):
        f["ict_fvg"], why["ict_fvg"] = 0.5, ("good", "The nearest unfilled fair value gap is above price, which can pull it up.")
    elif dd is not None:
        f["ict_fvg"], why["ict_fvg"] = -0.5, ("bad", "The nearest unfilled fair value gap is below price, which can pull it down.")
    else:
        f["ict_fvg"], why["ict_fvg"] = 0.0, ("meh", "No unfilled fair value gaps nearby.")
    for g in above + below:
        levels.append((g["ce"], "FVG", 2))

    rng = daily.iloc[-20:]
    hi20, lo20 = float(rng["High"].max()), float(rng["Low"].min())
    pos = (ref - lo20) / (hi20 - lo20) if hi20 > lo20 else 0.5
    f["ict_pd"] = clamp((0.5 - pos) * 2)
    why["ict_pd"] = ("good" if pos < 0.4 else "bad" if pos > 0.6 else "meh",
                     f"Price is in the {'discount (cheap)' if pos < 0.5 else 'premium (expensive)'} half of the 20-day range "
                     f"({pos * 100:.0f}%).")
    monday = session - timedelta(days=session.weekday())
    lastwk = daily[(daily.index.date < monday) & (daily.index.date >= monday - timedelta(days=7))]
    if len(lastwk):
        levels += [(float(lastwk["High"].max()), "Prev-Week-High", 2), (float(lastwk["Low"].min()), "Prev-Week-Low", 2)]

    # ---------------- extra
    r2 = rsi(daily["Close"], 2)
    f["rsi2"] = 1.0 if r2 < 10 else 0.5 if r2 < 25 else -1.0 if r2 > 90 else -0.5 if r2 > 75 else 0.0
    why["rsi2"] = ("good" if f["rsi2"] > 0 else "bad" if f["rsi2"] < 0 else "meh",
                   f"Short-term RSI(2) is {r2:.0f}: " + ("very oversold, bounces are common." if r2 < 10 else
                                                         "oversold." if r2 < 25 else "very overbought, pullbacks are common." if r2 > 90 else
                                                         "overbought." if r2 > 75 else "neutral."))
    return {"feats": f, "why": why, "levels": levels}


def _last_before(df: pd.DataFrame, t: datetime):
    r = df[df.index < t]
    return float(r["Close"].iloc[-1]) if len(r) else None


def news_fx(session: date, idx5: pd.DataFrame, eur5: pd.DataFrame | None, jpy5: pd.DataFrame | None,
            cut: datetime) -> dict:
    """
    What the news did before the open, read from prices (all known by `cut`, e.g. 9:25):
      - 8:30 release shock: 8:30-8:45 range vs the same window over the prior 20 days
      - stock and dollar reaction from 8:25 to the cut
      - overnight EUR/USD and USD/JPY moves (risk-on/off from forex)
    idx5/eur5/jpy5: 5-minute bars that END before `cut` (with ~30 days of history).
    """
    f, why = {"news_830": 0.0, "fx_overnight": 0.0, "fx_news": 0.0}, {}
    t825, t830, t845 = (datetime.combine(session, dtime(8, m), ET) for m in (25, 30, 45))
    win = idx5[(idx5.index >= t830) & (idx5.index < t845)]
    shock = 0.0
    if len(win) >= 2:
        rng_today = win["High"].max() - win["Low"].min()
        past = idx5[(idx5.index < datetime.combine(session, dtime(0, 0), ET))]
        pt = past.index.time
        pw = past[(pt >= dtime(8, 30)) & (pt < dtime(8, 45))]
        hist_r = pw.groupby(pw.index.date).apply(lambda x: x["High"].max() - x["Low"].min()).iloc[-20:]
        if len(hist_r) >= 5 and hist_r.median() > 0:
            shock = float(rng_today / hist_r.median())
    p0, p1 = _last_before(idx5, t830), _last_before(idx5, cut)
    news_move = (p1 / p0 - 1) if p0 and p1 else 0.0
    eur_react = 0.0
    if eur5 is not None and len(eur5):
        e0, e1 = _last_before(eur5, t830), _last_before(eur5, cut)
        eur_react = (e1 / e0 - 1) if e0 and e1 else 0.0
    if shock >= 2.5:
        f["news_830"] = clamp(news_move / 0.003)
        f["fx_news"] = clamp(eur_react / 0.002)
        why["news_830"] = ("good" if news_move > 0 else "bad",
                           f"Big 8:30 news hit (moves {shock:.1f}x normal); stocks reacted {news_move * 100:+.2f}% by the open.")
        why["fx_news"] = ("good" if eur_react > 0 else "bad",
                          f"The dollar {'weakened' if eur_react > 0 else 'strengthened'} on the 8:30 news.")
    else:
        why["news_830"] = ("meh", "No big 8:30 economic news reaction this morning.")
        why["fx_news"] = ("meh", "No dollar reaction to 8:30 news.")
    prev_close = datetime.combine(session, dtime(0, 0), ET) - timedelta(hours=7)   # ~5 PM ET the evening before
    parts, txt = [], []
    if eur5 is not None and len(eur5):
        a, b = _last_before(eur5, prev_close), _last_before(eur5, cut)
        if a and b:
            parts.append(clamp((b / a - 1) / 0.003) * 0.5)
            txt.append(f"EUR/USD {(b / a - 1) * 100:+.2f}%")
    if jpy5 is not None and len(jpy5):
        a, b = _last_before(jpy5, prev_close), _last_before(jpy5, cut)
        if a and b:
            parts.append(clamp((b / a - 1) / 0.004) * 0.5)
            txt.append(f"USD/JPY {(b / a - 1) * 100:+.2f}%")
    f["fx_overnight"] = clamp(sum(parts))
    why["fx_overnight"] = ("good" if f["fx_overnight"] > 0.15 else "bad" if f["fx_overnight"] < -0.15 else "meh",
                           "Forex overnight: " + (", ".join(txt) or "n/a") +
                           (" (risk-on)" if f["fx_overnight"] > 0.15 else " (risk-off)" if f["fx_overnight"] < -0.15 else ""))
    return {"feats": f, "why": why, "shock": shock, "fomc": session in FOMC}


def ict_plan(ref: float, atr: float, levels: list[tuple[float, str, float]]) -> dict | None:
    """
    ICT break-and-continue plan: the nearest liquidity pool above/below the open is the trigger,
    the next pool beyond it is the target (draw on liquidity).
    """
    liq = sorted({round(p, 2): (p, n) for p, n, _ in levels if n in LIQUIDITY and p}.values())
    min_gap, min_run = 0.10 * atr, 0.25 * atr
    up = [x for x in liq if x[0] > ref + min_gap]
    dn = sorted([x for x in liq if x[0] < ref - min_gap], key=lambda x: -x[0])

    def side(lst, sgn):
        if not lst:
            return None
        trig = lst[0]
        tgt = next((x for x in lst[1:] if (x[0] - trig[0]) * sgn >= min_run), None)
        if not tgt:
            return None
        names = [n for p, n in lst if abs(p - trig[0]) < 0.05 * atr]
        return {"trigger": trig[0], "trigger_names": names, "target": tgt[0], "target_name": tgt[1]}
    return {"up": side(up, 1), "down": side(dn, -1)}


def fixed_score(feats: dict, groups: tuple[str, ...]) -> float:
    """Weighted score normalised to -100..100 over the chosen groups."""
    keys = [k for k in WEIGHTS if GROUP[k] in groups]
    tot = sum(WEIGHTS[k] for k in keys)
    return sum(feats.get(k, 0.0) * WEIGHTS[k] for k in keys) / tot * 100 if tot else 0.0


class Learner:
    """
    Online logistic regression on the confluence values. It starts from the fixed
    weights, predicts a day, and only after that day's result is known nudges each
    confluence's weight toward whatever actually predicted the move.
    """

    def __init__(self, keys: list[str], lr: float = 0.05, l2: float = 0.01, prior_scale: float = 0.02):
        self.keys = keys
        self.lr, self.l2 = lr, l2
        self.prior = {k: WEIGHTS[k] * prior_scale for k in keys}
        self.w = dict(self.prior)
        self.b = 0.0
        self.n = 0

    def prob_up(self, feats: dict) -> float:
        z = self.b + sum(self.w[k] * feats.get(k, 0.0) for k in self.keys)
        return 1 / (1 + math.exp(-max(-30, min(30, z))))

    def score(self, feats: dict) -> float:
        return (self.prob_up(feats) - 0.5) * 200

    def update(self, feats: dict, went_up: bool) -> None:
        err = (1.0 if went_up else 0.0) - self.prob_up(feats)
        for k in self.keys:
            # shrink toward the prior, not toward zero, so one bad week can't wipe a factor out
            self.w[k] += self.lr * (err * feats.get(k, 0.0) - self.l2 * (self.w[k] - self.prior[k]))
        self.b += self.lr * err * 0.5
        self.n += 1

    def to_json(self) -> dict:
        return {"keys": self.keys, "w": self.w, "b": self.b, "n": self.n, "lr": self.lr, "l2": self.l2,
                "prior": self.prior}

    @classmethod
    def from_json(cls, d: dict) -> "Learner":
        m = cls(d["keys"], d.get("lr", 0.05), d.get("l2", 0.01))
        m.w.update(d["w"])
        m.prior.update(d.get("prior", {}))
        m.b, m.n = d.get("b", 0.0), d.get("n", 0)
        return m

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(self.to_json(), indent=1), encoding="utf-8")
