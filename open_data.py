"""
Opening dataset from 5-minute SPX / NDX (+ EURUSD, USDJPY) 2022-2026.
One row per trading day per index. Everything in 'features' is known by 9:25 ET; 'targets' happen after 9:30.
Writes history/long/open_days.pkl.  Bars are stamped at their START time (9:55 bar closes at 10:00).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import sys

LONG = Path(__file__).resolve().parent / "history" / "long"
K_FIRST = 0.25      # "which side first": +/- 0.25 ATR from the 9:30 open
FULL = "--full" in sys.argv     # also use the 2015-2021 files (fetch_history_old.py) -> open_days_full.pkl


def _bars(sym):
    d = pd.read_pickle(LONG / f"{sym}_5m.pkl")
    old = LONG / f"{sym}_5m_old.pkl"
    if FULL and old.exists():
        o = pd.read_pickle(old)
        d = pd.concat([o[o.index < d.index[0]], d])
    return d


def _fx_moves(sym, days):
    d = _bars(sym)
    out = {}
    for day, prev in zip(days[1:], days[:-1]):
        a = d[(d.index >= pd.Timestamp(f"{prev} 16:00", tz=d.index.tz)) & (d.index < pd.Timestamp(f"{day} 09:30", tz=d.index.tz))]
        out[day] = float(a.Close.iloc[-1] / a.Open.iloc[0] - 1) if len(a) > 10 else np.nan
    return out


def build_index(sym, fx):
    d = _bars(sym)
    d = d[d.index.dayofweek < 6]
    tz = d.index.tz
    by_day = {k: g for k, g in d.groupby(d.index.date)}
    days = sorted(k for k, g in by_day.items()
                  if k.weekday() < 5 and pd.Timestamp(f"{k} 09:30", tz=tz) in g.index)
    rows, hist = [], []
    for i, day in enumerate(days):
        g = by_day[day]
        reg = g[(g.index >= pd.Timestamp(f"{day} 09:30", tz=tz)) & (g.index <= pd.Timestamp(f"{day} 15:55", tz=tz))]
        full = pd.Timestamp(f"{day} 15:55", tz=tz) in reg.index
        rec = {"date": pd.Timestamp(day), "sym": sym, "full_day": full,
               "r_open": float(reg.Open.iloc[0]), "r_high": float(reg.High.max()), "r_low": float(reg.Low.min()),
               "r_close": float(reg.Close.iloc[-1])}
        if i == 0:
            hist.append(rec)
            continue
        P = hist[-1]
        prev_day = days[i - 1]
        tr = max(P["r_high"] - P["r_low"], abs(P["r_high"] - (hist[-2]["r_close"] if len(hist) > 1 else P["r_open"])),
                 abs(P["r_low"] - (hist[-2]["r_close"] if len(hist) > 1 else P["r_open"])))
        P["tr"] = tr
        trs = [h.get("tr") for h in hist[-14:] if h.get("tr")]
        atr = float(np.mean(trs)) if len(trs) >= 10 else np.nan
        ov = d[(d.index >= pd.Timestamp(f"{prev_day} 16:00", tz=tz)) & (d.index < pd.Timestamp(f"{day} 09:30", tz=tz))]
        o930 = rec["r_open"]
        c_prev = P["r_close"]
        def px(hhmm, col="Close"):
            t = pd.Timestamp(f"{day} {hhmm}", tz=tz)
            return float(g.at[t, col]) if t in g.index else np.nan
        p925, p900, p830 = px("09:25"), px("08:55"), px("08:25")
        f = {
            "atr_pct": atr / c_prev, "gap": o930 / c_prev - 1, "gap_atr": (o930 - c_prev) / atr,
            "gap_vs_prev": 1.0 if o930 > P["r_high"] else (-1.0 if o930 < P["r_low"] else 0.0),
            "on_ret": p925 / c_prev - 1 if len(ov) else np.nan,
            "on_range_atr": (ov.High.max() - ov.Low.min()) / atr if len(ov) else np.nan,
            "on_pos": (o930 - ov.Low.min()) / (ov.High.max() - ov.Low.min()) if len(ov) and ov.High.max() > ov.Low.min() else np.nan,
            "pre_60": p925 / p830 - 1, "pre_30": p925 / p900 - 1,
            "on_vol": float(ov.Volume.sum()) if len(ov) else np.nan,
            "prev_ret": P["r_close"] / P["r_open"] - 1,
            "prev_range_atr": (P["r_high"] - P["r_low"]) / atr,
            "prev_clv": (P["r_close"] - P["r_low"]) / (P["r_high"] - P["r_low"]) if P["r_high"] > P["r_low"] else 0.5,
            "prev_cc": P["r_close"] / hist[-2]["r_close"] - 1 if len(hist) > 1 else np.nan,
            "open_vs_prev_high_atr": (o930 - P["r_high"]) / atr, "open_vs_prev_low_atr": (o930 - P["r_low"]) / atr,
            "dow": float(day.weekday()),
            "eur": fx["EURUSD"].get(day, np.nan), "jpy": fx["USDJPY"].get(day, np.nan),
        }
        # targets
        m30 = reg[reg.index <= pd.Timestamp(f"{day} 09:55", tz=tz)]
        m60 = reg[reg.index <= pd.Timestamp(f"{day} 10:25", tz=tz)]
        t = {"r30": px("09:55") / o930 - 1, "r60": px("10:25") / o930 - 1,
             "r_day": rec["r_close"] / o930 - 1 if full else np.nan,
             "rng30_atr": (m30.High.max() - m30.Low.min()) / atr,
             "up_wick30_atr": (m30.High.max() - o930) / atr, "dn_wick30_atr": (o930 - m30.Low.min()) / atr,
             "rng_day_atr": (rec["r_high"] - rec["r_low"]) / atr if full else np.nan}
        # which side first: +/- K ATR from the open, scanning the regular session
        up_lvl, dn_lvl = o930 + K_FIRST * atr, o930 - K_FIRST * atr
        first, first_bar = np.nan, np.nan
        for j, (ts, b) in enumerate(reg.iterrows()):
            hu, hd = b.High >= up_lvl, b.Low <= dn_lvl
            if hu and hd:
                first = np.nan        # both in one 5-min bar: can't tell
                break
            if hu or hd:
                first, first_bar = (1.0 if hu else 0.0), j
                break
        t["up_first"], t["first_bar"] = first, first_bar
        # gap fill: touch of yesterday's close after the open
        def touched(until):
            w = reg[reg.index <= pd.Timestamp(f"{day} {until}", tz=tz)]
            return bool(((w.Low <= c_prev) & (w.High >= c_prev)).any() or (w.Low.min() <= c_prev <= w.High.max()))
        t["fill_30"], t["fill_60"] = touched("09:55"), touched("10:25")
        t["fill_day"] = touched("15:55") if full else np.nan
        rows.append({**{"date": rec["date"], "sym": sym, "full_day": full, "o930": o930, "c_prev": c_prev, "atr": atr},
                     **f, **t})
        hist.append(rec)
    df = pd.DataFrame(rows).set_index("date")
    df["on_vol_rel"] = df.on_vol / df.on_vol.rolling(20, min_periods=10).mean().shift()
    return df


def main():
    spx = _bars("SPX")
    days = sorted({ts.date() for ts in spx.index if ts.hour == 9 and ts.minute == 30 and ts.weekday() < 5})
    fx = {s: _fx_moves(s, days) for s in ("EURUSD", "USDJPY")}
    out = pd.concat([build_index("SPX", fx), build_index("NDX", fx)])
    # cross-index overnight divergence
    on = out.pivot_table(index=out.index, columns="sym", values="on_ret")
    out["ndx_minus_spx_on"] = (on["NDX"] - on["SPX"]).reindex(out.index).values
    out = out[out.atr.notna()]
    out.to_pickle(LONG / ("open_days_full.pkl" if FULL else "open_days.pkl"))
    print(out.groupby("sym").size(), out.index.min(), out.index.max())
    print(out[["gap", "gap_atr", "on_pos", "r30", "rng30_atr", "up_first", "fill_60"]].describe().round(4))


if __name__ == "__main__":
    main()
