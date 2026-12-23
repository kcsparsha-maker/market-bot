"""
Open-direction model on LIVE PROBATION (rounds 8-9).
History: walk-forward 9:30->10:00 calls were ~50% in 2018-2024 but 61% (55%+ sure, ~1.4 calls/week/index) in
2025-2026. Not trusted. So: every trading day at 9:26 ET the bot records the model's call for SPY and QQQ BEFORE
the open (history/open_probation.csv), grades it at 10:00, and keeps calls hidden from the plan until the live
record beats a coin flip: 40+ calls, % right > 55%, one-sided p < 0.05 vs 50%.
"""
from __future__ import annotations

import json
import math
import pickle
from datetime import datetime, time as dtime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from ml_walkforward import GBM

ET = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "history" / "open_model.pkl"
LOG = ROOT / "history" / "open_probation.csv"
FEATS = ["atr_pct", "gap", "gap_atr", "gap_vs_prev", "on_ret", "on_range_atr", "on_pos", "pre_60", "pre_30", "prev_ret",
         "prev_range_atr", "prev_clv", "prev_cc", "open_vs_prev_high_atr", "open_vs_prev_low_atr", "dow", "eur", "jpy",
         "on_vol_rel", "ndx_minus_spx_on", "is_ndx"]
PARAMS = dict(n_trees=150, lr=0.05, depth=2, min_leaf=80, l2=10.0, bins=32)
CALL_AT = 0.55          # a call only when the model is 55%+ sure either way
GATE_N, GATE_RIGHT = 40, 0.55
SYMS = {"SPY": ("ES=F", 0.0), "QQQ": ("NQ=F", 1.0)}


def fit() -> None:
    x = pd.read_pickle(ROOT / "history" / "long" / "open_days_full.pkl")
    x["is_ndx"] = (x.sym == "NDX").astype(float)
    y = (x.r30 > 0).astype(float).where(x.r30 != 0)
    m = y.notna().values
    g = GBM(**PARAMS).fit(x[m][FEATS].values.astype(float), y[m].values)
    MODEL.write_bytes(pickle.dumps({"model": g.__dict__, "fit_through": str(x.index.max().date())}))
    print("open model fit through", x.index.max().date())


def _model():
    d = pickle.loads(MODEL.read_bytes())
    g = GBM.__new__(GBM)
    g.__dict__.update(d["model"])
    return g


def _between(df, a, b):
    return df[(df.index >= a) & (df.index < b)]


def features(fetch, sym: str, session, prior_date, now: datetime) -> dict | None:
    """Inputs as known at `now` (should be ~9:25 ET), built like open_data.py but from futures / FX feeds."""
    fut, is_ndx = SYMS[sym]
    daily = fetch(sym, "3mo", "1d")
    dd = daily[daily.index.date <= prior_date]
    if len(dd) < 20:
        return None
    tr = pd.concat([dd.High - dd.Low, (dd.High - dd.Close.shift()).abs(), (dd.Low - dd.Close.shift()).abs()], axis=1).max(axis=1)
    atr = float(tr.rolling(14).mean().iloc[-1])
    P, PP = dd.iloc[-1], dd.iloc[-2]
    pdc, pdh, pdl = float(P.Close), float(P.High), float(P.Low)
    atr_pct = atr / pdc
    start = datetime.combine(prior_date, dtime(16, 0), ET)
    end = min(now, datetime.combine(session, dtime(9, 30), ET))

    def ov(symbol):
        f = fetch(symbol, "60d", "5m")
        if f is None or f.empty:
            return None, None
        f = f.tz_convert(ET)
        return f, _between(f, start, end)

    f5, on = ov(fut)
    if on is None or len(on) < 10:
        return None
    ref = float(on.Open.iloc[0])
    last = float(on.Close.iloc[-1])
    hi, lo = float(on.High.max()), float(on.Low.min())
    ret = last / ref - 1
    imp_open = pdc * (1 + ret)
    pr = lambda hhmm: _between(f5, datetime.combine(session, dtime(*map(int, hhmm.split(":"))), ET),
                               datetime.combine(session, dtime(9, 30), ET))
    p830, p900 = pr("08:30"), pr("09:00")
    vols = []
    for k in range(1, 40):
        d0 = prior_date - timedelta(days=k)
        if d0.weekday() >= 5:
            continue
        w = _between(f5, datetime.combine(d0, dtime(16, 0), ET),
                     datetime.combine(d0 + timedelta(days=1 if d0.weekday() < 4 else 3), dtime(9, 30), ET))
        if len(w) > 50:
            vols.append(float(w.Volume.sum()))
        if len(vols) >= 20:
            break
    fx = {}
    for name, s in (("eur", "EURUSD=X"), ("jpy", "JPY=X")):
        _, w = ov(s)
        fx[name] = float(w.Close.iloc[-1] / w.Open.iloc[0] - 1) if w is not None and len(w) > 10 else np.nan
    other = "NQ=F" if fut == "ES=F" else "ES=F"
    _, w2 = ov(other)
    r2 = float(w2.Close.iloc[-1] / w2.Open.iloc[0] - 1) if w2 is not None and len(w2) > 10 else np.nan
    nq_minus_es = (ret - r2) if fut == "NQ=F" else (r2 - ret)
    return {
        "atr_pct": atr_pct, "gap": ret, "gap_atr": ret / atr_pct,
        "gap_vs_prev": 1.0 if imp_open > pdh else (-1.0 if imp_open < pdl else 0.0),
        "on_ret": ret, "on_range_atr": ((hi - lo) / ref) / atr_pct,
        "on_pos": (last - lo) / (hi - lo) if hi > lo else 0.5,
        "pre_60": last / float(p830.Open.iloc[0]) - 1 if len(p830) else np.nan,
        "pre_30": last / float(p900.Open.iloc[0]) - 1 if len(p900) else np.nan,
        "prev_ret": pdc / float(P.Open) - 1, "prev_range_atr": (pdh - pdl) / atr,
        "prev_clv": (pdc - pdl) / (pdh - pdl) if pdh > pdl else 0.5, "prev_cc": pdc / float(PP.Close) - 1,
        "open_vs_prev_high_atr": (imp_open - pdh) / atr, "open_vs_prev_low_atr": (imp_open - pdl) / atr,
        "dow": float(session.weekday()), "eur": fx["eur"], "jpy": fx["jpy"],
        "on_vol_rel": float(on.Volume.sum()) / np.mean(vols) if vols else np.nan,
        "ndx_minus_spx_on": nq_minus_es, "is_ndx": is_ndx,
    }


def predict(feat: dict) -> float:
    x = np.array([[feat[k] for k in FEATS]], dtype=float)
    return float(_model().predict(x)[0])


def _load() -> pd.DataFrame:
    cols = ["date", "sym", "p_up", "call", "recorded_at", "o930", "p1000", "right"]
    if not LOG.exists():
        return pd.DataFrame(columns=cols)
    return pd.read_csv(LOG, dtype=str).fillna("")


def record(fetch, session, prior_date, now: datetime) -> list[dict]:
    df = _load()
    out = []
    for sym in SYMS:
        if ((df.date == str(session)) & (df.sym == sym)).any():
            continue
        f = features(fetch, sym, session, prior_date, now)
        if not f:
            continue
        p = predict(f)
        call = "UP" if p >= CALL_AT else "DOWN" if p <= 1 - CALL_AT else "NONE"
        row = {"date": str(session), "sym": sym, "p_up": f"{p:.4f}", "call": call, "recorded_at": now.strftime("%H:%M:%S"),
               "o930": "", "p1000": "", "right": ""}
        df = pd.concat([df, pd.DataFrame([row])])
        out.append(row)
    df.to_csv(LOG, index=False)
    return out


def grade(fetch) -> int:
    df = _load()
    n = 0
    for i, r in df.iterrows():
        if r["right"] != "" or r["call"] == "NONE" and r["o930"] != "":
            continue
        intra = fetch(r["sym"], "5d", "5m")
        if intra is None or intra.empty:
            continue
        intra = intra.tz_convert(ET)
        day = intra[intra.index.date == pd.Timestamp(r["date"]).date()]
        o = day[(day.index.hour == 9) & (day.index.minute == 30)]
        c = day[(day.index.hour == 9) & (day.index.minute == 55)]
        if o.empty or c.empty:
            continue
        o930, p1000 = float(o.Open.iloc[0]), float(c.Close.iloc[0])
        df.loc[i, ["o930", "p1000"]] = [f"{o930:.4f}", f"{p1000:.4f}"]
        if r["call"] != "NONE" and p1000 != o930:
            df.loc[i, "right"] = str((p1000 > o930) == (r["call"] == "UP"))
        n += 1
    df.to_csv(LOG, index=False)
    return n


def status() -> dict:
    df = _load()
    g = df[(df.right != "") & (df.call != "NONE")]
    n, k = len(g), int((g.right == "True").sum())
    p = 0.5 * math.erfc((k - n * 0.5) / math.sqrt(n * 0.25) / math.sqrt(2)) if n else 1.0
    earned = n >= GATE_N and k / n > GATE_RIGHT and p < 0.05
    last = df[df.right != ""].tail(2).to_dict("records") if len(df) else []
    return {"calls": n, "right": k, "p": round(p, 4), "earned": earned, "need": max(0, GATE_N - n), "last": last,
            "rule": f"Calls stay hidden until {GATE_N}+ live calls are right more than {GATE_RIGHT * 100:.0f}% of the time (p<0.05)."}


if __name__ == "__main__":
    fit()
