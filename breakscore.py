"""Round 42 live helper: odds that a level break pushes +0.5 ATR before failing (GBM trained on 2015-2021 index
breaks; sealed 2022-2026: top-10% breaks pushed 61% vs 25% normally, S&P 60% / Nasdaq 58%). Did NOT reach the
pre-set 'confident' bar (65%); shown as tested odds, a CANDIDATE."""
import pickle
from datetime import time as dtime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "history" / "breakscore_model.pkl"
F = ["f_hour", "f_pd", "f_gap", "f_from_open", "f_z", "f_rng", "f_last30", "f_prev_ret", "f_prev_rng", "f_atr_pct",
     "f_vix", "f_trend20", "f_above200", "f_both", "f_lvl_dist", "f_side"]


def train():
    from ml_walkforward import GBM
    d = pd.read_pickle(ROOT / "history" / "long" / "breaks.pkl")
    d["f_side"] = d.side.astype(float)
    L = d[d.day < pd.Timestamp("2022-01-01")]
    g = GBM(200, 0.05, 3, 100, 1.0, 32).fit(L[F].values.astype(float), L.push.values.astype(float))
    thr = float(np.quantile(g.predict(L[F].values.astype(float)), 0.9))
    MODEL.write_bytes(pickle.dumps({"gbm": g, "thr": thr, "F": F}))
    return thr


_M = None


def model():
    global _M
    if _M is None and MODEL.exists():
        _M = pickle.loads(MODEL.read_bytes())
    return _M


def daily_ctx(daily: pd.DataFrame, vix_open: float) -> dict:
    """daily: completed daily bars BEFORE today (Open/High/Low/Close)."""
    c, h, l = daily.Close, daily.High, daily.Low
    pc = c.shift()
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    atr = float(tr.rolling(14).mean().iloc[-1])
    prev_close = float(c.iloc[-1])
    return {"atr": atr, "prev_close": prev_close, "prev_high": float(h.iloc[-1]), "prev_low": float(l.iloc[-1]),
            "prev_ret": prev_close / float(c.iloc[-2]) - 1, "atr_pct": atr / prev_close,
            "prev_range_atr": (float(h.iloc[-1]) - float(l.iloc[-1])) / atr, "vix": vix_open,
            "trend20": (prev_close - float(c.rolling(20).mean().iloc[-1])) / atr,
            "above200": float(np.sign(prev_close - float(c.rolling(200).mean().iloc[-1])))}


class BreakTracker:
    """Tracks PDH/PDL and the 9:30-10:00 range with the tested rule; returns strong-break alerts."""

    def __init__(self, ctx: dict):
        self.ctx, self.done = ctx, set()

    def check(self, b5: pd.DataFrame) -> list[dict]:
        m, ctx = model(), self.ctx
        if m is None or len(b5) < 8:
            return []
        atr = ctx["atr"]
        o = float(b5.Open.iloc[0])
        orb = b5[b5.index.time < dtime(10, 0)]
        if b5.index[-1].time() < dtime(9, 55):
            return []
        lv = {("PD", 1): ctx["prev_high"], ("PD", -1): ctx["prev_low"],
              ("OR", 1): float(orb.High.max()), ("OR", -1): float(orb.Low.min())}
        C = b5.Close.values
        i = len(C) - 1
        t = b5.index[-1] + pd.Timedelta(minutes=5)          # bar close time, as in the test's bar stamps
        tt = b5.index[-1]
        if tt.time() < dtime(10, 0) or tt.time() > dtime(15, 0):
            return []
        out = []
        for (typ, sd), lvl in lv.items():
            if (typ, sd) in self.done or not np.isfinite(lvl):
                continue
            if typ == "PD" and sd * (o - lvl) > 0:
                self.done.add((typ, sd))
                continue
            beyond = sd * (C - lvl) > 0.03 * atr
            if not (beyond[i] and beyond[i - 1]):
                continue
            self.done.add((typ, sd))
            px = C[i]
            other = lv[("OR" if typ == "PD" else "PD", sd)]
            f = {"f_hour": tt.hour + tt.minute / 60, "f_pd": float(typ == "PD"),
                 "f_gap": sd * (o - ctx["prev_close"]) / atr, "f_from_open": sd * (px - o) / atr,
                 "f_z": sd * (px - ctx["prev_close"]) / atr, "f_rng": (b5.High.max() - b5.Low.min()) / atr,
                 "f_last30": sd * (px - C[max(0, i - 6)]) / atr, "f_prev_ret": sd * ctx["prev_ret"] / ctx["atr_pct"],
                 "f_prev_rng": ctx["prev_range_atr"], "f_atr_pct": ctx["atr_pct"], "f_vix": ctx["vix"],
                 "f_trend20": sd * ctx["trend20"], "f_above200": sd * ctx["above200"],
                 "f_both": float(sd * (px - other) > 0), "f_lvl_dist": sd * (lvl - o) / atr, "f_side": float(sd)}
            p = float(m["gbm"].predict(np.array([[f[k] for k in m["F"]]], float))[0])
            if p >= m["thr"]:
                out.append({"type": typ, "side": sd, "level": lvl, "target": lvl + sd * 0.5 * atr, "p": p})
        return out
