"""
Open forecast for the 8am plan (round 8, history/round8_results.json):
  * how big the 9:30-10:00 high-to-low range will likely be (passed: test correlation 0.50)
  * gap-fill odds by gap size in ATR (descriptive table, 2022-2026 SPX/NDX)
Direction is NOT forecast here: the open-direction tests did not pass.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, time as dtime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

ET = ZoneInfo("America/New_York")
RES = Path(__file__).resolve().parent / "history" / "round8_results.json"
TYPICAL_RNG30_ATR = 0.34          # median first-30 range, 2022-2026
FUT = {"QQQ": "NQ=F", "TQQQ": "NQ=F", "SQQQ": "NQ=F", "NVDA": "NQ=F", "IWM": "RTY=F"}


def _load():
    r = json.loads(RES.read_text())
    return r["R8-2 first-30 range size"], r["R8-1 gap fill vs mirror"]["by_size"]


def _gap_row(gap_atr: float, table: list) -> dict | None:
    a = abs(gap_atr)
    for row in table:
        lo, hi = (float(x) for x in row["gap_size_atr"].strip("(]").split(","))
        if lo < a <= hi:
            return row
    return table[0] if a <= 0.1 else None


def compute(fetch, sym: str, session, prior_date, atr: float, pdc: float, now: datetime) -> dict | None:
    """fetch(sym, period, interval) -> DataFrame (bot.hist). Returns None if data is missing."""
    m, table = _load()
    fut = FUT.get(sym, "ES=F")
    f5 = fetch(fut, "60d", "5m")
    if f5 is None or f5.empty or not atr or not pdc:
        return None
    f5 = f5.tz_convert(ET) if f5.index.tz else f5.tz_localize(ET)
    start = datetime.combine(prior_date, dtime(16, 0), ET)
    end = min(now, datetime.combine(session, dtime(9, 30), ET))
    on = f5[(f5.index >= start) & (f5.index < end)]
    if len(on) < 3:
        return None
    atr_pct = atr / pdc
    fut_ref = float(on["Close"].iloc[0])
    on_range_atr = (float(on["High"].max() - on["Low"].min()) / fut_ref) / atr_pct
    gap_pct = float(on["Close"].iloc[-1]) / fut_ref - 1          # futures move since 4:00 = expected gap
    gap_atr = gap_pct / atr_pct
    # overnight volume vs the last 20 overnights (same source, so the ratio is fair)
    vols = []
    for k in range(1, 40):
        d0 = prior_date - timedelta(days=k)
        if d0.weekday() >= 5:
            continue
        s0 = datetime.combine(d0, dtime(16, 0), ET)
        e0 = datetime.combine(d0 + timedelta(days=1 if d0.weekday() < 4 else 3), dtime(9, 30), ET)
        w = f5[(f5.index >= s0) & (f5.index < e0)]
        if len(w) > 50:
            vols.append(float(w["Volume"].sum()))
        if len(vols) >= 20:
            break
    vol_rel = float(on["Volume"].sum()) / np.mean(vols) if vols else 1.0    # partial overnight before 9:25
    pre = f5[(f5.index >= datetime.combine(session, dtime(8, 30), ET)) & (f5.index < end)]
    abs_pre = (abs(float(pre["Close"].iloc[-1]) / float(pre["Open"].iloc[0]) - 1) / atr_pct) if len(pre) else 0.0
    x = {"abs_gap": abs(gap_atr), "on_range_atr": on_range_atr, "prev_range_atr": None, "atr_pct": atr_pct,
         "on_vol_rel": vol_rel, "mon": float(session.weekday() == 0), "abs_pre": abs_pre}
    return {"x": x, "m": m, "table": table, "gap_atr": gap_atr, "final": now >= datetime.combine(session, dtime(9, 25), ET)}


CALIB = Path(__file__).resolve().parent / "history" / "wick_calib.json"


def tag_odds(levels: list[dict], open_px: float, atr: float, first30_atr: float, per_side: int = 3) -> list[dict]:
    """Chance each level is tagged between 9:30 and 10:00 (wick_calib.py: fit 2015-2020, within ~1 pt on 2021-2026).
    levels: [{"price", "label"}]. Returns the nearest `per_side` levels above and below the expected open."""
    t = json.loads(CALIB.read_text())["table"]
    xs = [(r["lo"] + min(r["hi"], 2.5)) / 2 for r in t]
    ys = [r["p_tag_2021_2026"] for r in t]
    out = []
    for side in ("above", "below"):
        cand = [l for l in levels if (l["price"] > open_px if side == "above" else l["price"] < open_px)]
        cand.sort(key=lambda l: abs(l["price"] - open_px))
        for l in cand[:per_side]:
            r = abs(l["price"] - open_px) / atr / first30_atr
            out.append({"price": l["price"], "label": l["label"], "side": side,
                        "p": int(round(float(np.interp(r, xs, ys, left=ys[0], right=ys[-1]))))})
    return out


FOMC_FILE = Path(__file__).resolve().parent / "history" / "long" / "fomc_dates.json"
FOMC_MULT = 0.88        # round 12 (R12-2): Fed-day first 30 min ~12% smaller than forecast, 2015-20 AND 2021-26


def is_fomc(day) -> bool:
    try:
        return str(day) in set(json.loads(FOMC_FILE.read_text()))
    except Exception:
        return False


R14 = Path(__file__).resolve().parent / "history" / "round14_results.json"


def rest_of_day(intra: pd.DataFrame, session, atr: float, prev_range_atr: float, on_range_atr: float,
                levels: list[dict], per_side: int = 3) -> dict | None:
    """Round 14: at/after 10:00, how far the rest of the day (10:00-4:00) likely reaches from the 10:00 price, and the
    chance each nearby level gets tagged. Fit 2015-2020; on 2021-2026 it cut the error 24% vs ATR alone and the odds
    matched within ~1 point. intra: today's 5m bars in ET."""
    res = json.loads(R14.read_text())
    c, table = res["R14-1 rest-of-day size"]["coef"], res["R14-2 tag odds"]["table"]
    day = intra[intra.index.date == session]
    o = day[(day.index.hour == 9) & (day.index.minute == 30)]
    b955 = day[(day.index.hour == 9) & (day.index.minute == 55)]
    if o.empty or b955.empty:
        return None
    first = day[(day.index.hour == 9) & (day.index.minute >= 30)]
    o930, p10 = float(o.Open.iloc[0]), float(b955.Close.iloc[0])
    rng30 = (float(first.High.max()) - float(first.Low.min())) / atr
    feats = {"l_rng30": math.log(max(rng30, 0.02)), "l_prev": math.log(max(prev_range_atr, 0.05)),
             "l_on": math.log(max(on_range_atr, 0.02)), "abs_m30": abs(p10 - o930) / atr,
             "fed": float(is_fomc(session)), "mon": float(session.weekday() == 0)}
    F = math.exp(c["bias"] + sum(c[k] * v for k, v in feats.items()))       # rest-of-day range, ATR units
    xs = [(r["lo"] + min(r["hi"], 2.5)) / 2 for r in table]
    ys = [r["p_tag_2021_2026"] for r in table]
    since = day[day.index >= day.index[0].replace(hour=10, minute=0)]
    hi_since = float(since.High.max()) if len(since) else p10
    lo_since = float(since.Low.min()) if len(since) else p10
    tags = []
    for side in ("above", "below"):
        cand = [l for l in levels if (l["price"] > p10 if side == "above" else l["price"] < p10)]
        cand.sort(key=lambda l: abs(l["price"] - p10))
        for l in cand[:per_side]:
            r = abs(l["price"] - p10) / atr / F
            hit = hi_since >= l["price"] if side == "above" else lo_since <= l["price"]
            tags.append({"price": l["price"], "label": l["label"], "side": side, "hit": hit,
                         "p": int(round(float(np.interp(r, xs, ys, left=ys[0], right=ys[-1]))))})
    reach = float(np.interp(50, ys[::-1], xs[::-1])) * F * atr
    return {"p10": round(p10, 2), "range_usd": round(F * atr, 2), "reach_usd": round(reach, 2), "fed": bool(feats["fed"]),
            "tags": tags,
            "text": (f"From the 10:00 price ({p10:,.2f}), the rest of the day usually spans about ${F * atr:.2f} high to low. "
                     f"On half of days like this it reached at least ${reach:.2f} above 10:00, and on half it reached "
                     f"${reach:.2f} below (often both). Size only, not direction.")
                    + (" Fed decision at 2pm: afternoons on Fed days ran about 40% bigger." if feats["fed"] else "")}


R19 = Path(__file__).resolve().parent / "history" / "round19_results.json"
INDEX_LIKE = {"SPY", "QQQ", "IWM", "DIA", "TQQQ", "SQQQ", "SPX", "^GSPC", "^NDX", "VOO", "IVV"}


def stock_adjust(fc: dict, intra_pre: pd.DataFrame, session, atr: float, pdc: float, prev_range_atr: float, sym: str) -> dict:
    """Round 19: for single stocks the index-based forecast ran ~35% too small and barely tracked reality (corr 0.09).
    Stock version (fit 2017-21, unseen 2022-26: corr 0.37-0.41, unbiased on NVDA/TSLA/AAPL/MSFT): own prior-day range +
    own pre-market gap. Gap-fill odds from the stock table (2022-2026)."""
    res = json.loads(R19.read_text())
    c = res["R19-2 verdict"]["coef"]
    day = intra_pre[intra_pre.index.date == session]
    pre = day[day.index.time < dtime(9, 30)]
    last = float(pre.Close.iloc[-1]) if len(pre) else pdc        # before pre-market opens: assume no gap yet
    gap_atr = (last - pdc) / atr
    z = (c["bias"] + c["l_cur"] * math.log(max(fc["first30_atr"], 0.02)) + c["l_prev"] * math.log(max(prev_range_atr, 0.05))
         + c["own_gap"] * abs(gap_atr) + c["mon"] * float(session.weekday() == 0))
    rng = math.exp(z)
    typical = 0.46
    vs = rng / typical
    label = "quiet" if vs < 0.85 else "wild" if vs > 1.2 else "normal"
    usd = rng * atr
    compare = "about the same as a typical open" if label == "normal" else \
        f"{abs(vs - 1) * 100:.0f}% {'bigger' if vs > 1 else 'smaller'} than a typical {sym} open"
    txt = (f"First 30 minutes: expect about ${usd:.2f} from high to low ({label} open, {compare}). Built from {sym}'s own "
           f"pre-market gap and yesterday's range (tested on unseen 2022-2026 stock days); size only, not direction.")
    if pre.empty:
        txt += " (Pre-market hasn't started yet, so this assumes no gap; it updates from 4am.)"
    elif not fc.get("final", True):
        txt += " (Early estimate: firms up by 9:25.)"
    gap_txt, fill = "", None
    for k, v in res["R19-3 gap fill"]["2022_2026"].items():
        lo, hi = (float(x) for x in k.strip("(]").split(","))
        if lo < abs(gap_atr) <= hi:
            fill = v["filled_60"]
            word = "likely" if fill >= 60 else "possible" if fill >= 25 else "unlikely"
            gap_txt = (f"Pre-market points to a gap {'up' if gap_atr > 0 else 'down'} of about {abs(gap_atr):.2f} ATR. For big "
                       f"stocks, gaps this size came back to yesterday's close within the first hour {fill:.0f}% of the time "
                       f"(same distance the other way: {v['mirror_60']:.0f}%), so a wick back to yesterday's close is {word}.")
    return {**fc, "first30_atr": round(rng, 3), "first30_usd": round(usd, 2), "label": label, "gap_atr": round(gap_atr, 3),
            "gap_fill_60": fill, "text": txt, "gap_text": gap_txt, "stock_model": True}


def finish(raw: dict, prev_range_atr: float, atr: float, sym: str, session=None) -> dict:
    m, x = raw["m"], dict(raw["x"])
    x["prev_range_atr"] = prev_range_atr
    w = m["weights"]
    z = w["bias"] + sum(w[k] * (x[k] - m["mu"][k]) / m["sd"][k] for k in m["mu"])
    rng_atr = math.exp(z)
    fed = session is not None and is_fomc(session)
    if fed:
        rng_atr *= FOMC_MULT
    vs = rng_atr / TYPICAL_RNG30_ATR
    label = "quiet" if vs < 0.85 else "wild" if vs > 1.2 else "normal"
    usd = rng_atr * atr
    if label == "normal":
        compare = "about the same as a typical open"
    else:
        compare = f"{abs(vs - 1) * 100:.0f}% {'bigger' if vs > 1 else 'smaller'} than a typical open"
    txt = (f"First 30 minutes: expect about ${usd:.2f} from high to low ({label} open, {compare}). "
           "Tested: this forecast tracked the real size well on unseen days, but it says nothing about direction.")
    if fed:
        txt += (" Fed decision at 2pm today: mornings before it ran about 12% quieter than usual "
                "(tested 2015-2020 and 2021-2026), so this estimate is trimmed for that.")
    gr = _gap_row(raw["gap_atr"], raw["table"])
    gap_txt = ""
    if gr:
        side = "up" if raw["gap_atr"] > 0 else "down"
        odds = gr["filled_60"]
        word = "likely" if odds >= 60 else "possible" if odds >= 25 else "unlikely"
        gap_txt = (f"Futures point to a gap {side} of about {abs(raw['gap_atr']):.2f} ATR. Gaps this size came back to "
                   f"yesterday's close within the first hour {odds:.0f}% of the time (the same distance the other way: "
                   f"{gr['mirror_60']:.0f}%), so a wick back to yesterday's close is {word}.")
    if not raw["final"]:
        txt += " (Early estimate: firms up by 9:25.)"
    return {"first30_atr": round(rng_atr, 3), "first30_usd": round(usd, 2), "label": label, "gap_atr": round(raw["gap_atr"], 3),
            "gap_fill_60": gr["filled_60"] if gr else None, "text": txt, "gap_text": gap_txt, "final": raw["final"],
            "on_range_atr": round(float(x["on_range_atr"]), 4)}
