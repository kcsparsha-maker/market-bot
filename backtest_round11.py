"""Round 11 (history/preregistered_round11.md): frozen strong-morning rules on 6 never-used markets."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent / "history"
LONG = OUT / "long"
MARKETS = {  # name: (timezone, open, close)
    "DOW": ("America/New_York", "09:30", "16:00"), "RUT": ("America/New_York", "09:30", "16:00"),
    "DAX": ("Europe/Berlin", "09:00", "17:30"), "CAC": ("Europe/Paris", "09:00", "17:30"),
    "FTSE": ("Europe/London", "08:00", "16:30"), "NIKKEI": ("Asia/Tokyo", "09:00", "15:00")}
ZA, ZB, ZC = -0.58, 0.67, 0.60
ON_RNG, ON_VOL = 0.4123, 0.5662


def p_one(k, n, p0):
    if n < 10:
        return 1.0
    return 0.5 * math.erfc((k - n * p0) / math.sqrt(n * p0 * (1 - p0)) / math.sqrt(2))


def mins(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def days_table(name):
    tz, o, c = MARKETS[name]
    b = pd.read_pickle(LONG / f"{name}_5m_all.pkl")
    b.index = b.index.tz_convert(tz)
    b = b[b.index.dayofweek < 5]
    mm = b.index.hour * 60 + b.index.minute
    O, C = mins(o), mins(c)
    reg = b[(mm >= O) & (mm < C)]
    rm = reg.index.hour * 60 + reg.index.minute
    key = pd.Index(reg.index.date)

    def close_at(start_min):
        s = reg[rm == start_min]["Close"]
        s.index = pd.Index(s.index.date)
        return s

    agg = reg.groupby(key).agg(open=("Open", "first"), high=("High", "max"), low=("Low", "min"), close=("Close", "last"),
                               nbars=("Close", "size"))
    f30 = reg[rm < O + 30].groupby(pd.Index(reg[rm < O + 30].index.date)).agg(h30=("High", "max"))
    t = pd.DataFrame({"p30": close_at(O + 25), "p60": close_at(O + 55), "p90": close_at(O + 85),
                      "p1400": close_at(mins("13:55")), "p1600": close_at(mins("15:55"))})
    df = agg.join(f30).join(t)
    full = df.nbars >= (C - O) // 5 - 2
    df = df[full]                                         # drop half days / gaps
    df["prev_close"], df["prev_high"], df["prev_low"] = df.close.shift(), df.high.shift(), df.low.shift()
    tr = pd.concat([df.high - df.low, (df.high - df.prev_close).abs(), (df.low - df.prev_close).abs()], axis=1).max(axis=1)
    df["atr"] = tr.rolling(14).mean().shift()            # ATR through yesterday, as in round 8 data (incl. prior day)
    df["z"] = (df.p30 - df.prev_close) / df.atr
    df["y30"] = df.p60 / df.p30 - 1
    df["y60"] = df.p90 / df.p30 - 1
    df["broke_pdh"] = df.h30 > df.prev_high
    if tz == "America/New_York":
        df["y_pm"] = df.p1600 / df.p1400 - 1
        on_rng, on_vol = {}, {}
        dates = list(df.index)
        for prev, day in zip(dates[:-1], dates[1:]):
            w = b[(b.index >= pd.Timestamp(f"{prev} 16:00", tz=tz)) & (b.index < pd.Timestamp(f"{day} 09:30", tz=tz))]
            if len(w) > 20:
                on_rng[day], on_vol[day] = float(w.High.max() - w.Low.min()), float(w.Volume.sum())
        df["on_rng_atr"] = pd.Series(on_rng) / df.atr
        v = pd.Series(on_vol).reindex(df.index)
        df["on_vol_rel"] = v / v.rolling(20, min_periods=10).mean().shift()
    return df.dropna(subset=["atr", "z", "p30"])


def score(df, m, ycol, side):
    d = df.dropna(subset=[ycol])
    d = d[d[ycol] != 0]
    mm = m.reindex(d.index).fillna(False).astype(bool)
    y = d[ycol][mm]
    base = float((np.sign(d[ycol]) == side).mean())
    k, n = int((np.sign(y) == side).sum()), len(y)
    return {"n": n, "hit": round(k / n * 100, 1) if n else None, "base": round(base * 100, 1), "p": round(p_one(k, n, base), 4),
            "avg_bp": round(float((y * side).mean()) * 1e4, 2) if n else None, "k": k, "base_raw": base}


def main():
    res = {}
    rules = {"R11-A": None, "R11-B": None, "R11-C": None, "R11-D": None}
    for name in MARKETS:
        df = days_table(name)
        r = {"days": len(df), "from": str(df.index[0]), "to": str(df.index[-1])}
        r["R11-A"] = score(df, df.z <= ZA, "y60", -1)
        r["R11-B"] = score(df, (df.z > ZB) & df.broke_pdh, "y30", 1)
        up, dn = df.z >= ZC, df.z <= -ZC
        a, b = score(df, up, "y60", 1), score(df, dn, "y60", -1)
        n = a["n"] + b["n"]
        k = a["k"] + b["k"]
        base = (a["n"] * a["base_raw"] + b["n"] * b["base_raw"]) / n if n else 0.5
        r["R11-C"] = {"n": n, "hit": round(k / n * 100, 1) if n else None, "base": round(base * 100, 1), "p": round(p_one(k, n, base), 4),
                      "k": k, "base_raw": base, "up_calls_hit": a["hit"], "down_calls_hit": b["hit"]}
        if "y_pm" in df:
            r["R11-D"] = score(df, (df.on_rng_atr <= ON_RNG) & (df.on_vol_rel <= ON_VOL), "y_pm", 1)
        res[name] = r
    verdict = {}
    for rule in rules:
        rows = [res[m][rule] for m in res if rule in res[m] and res[m][rule]["n"]]
        K = sum(x["k"] for x in rows)
        N = sum(x["n"] for x in rows)
        E = sum(x["n"] * x["base_raw"] for x in rows)
        V = sum(x["n"] * x["base_raw"] * (1 - x["base_raw"]) for x in rows)
        p = 0.5 * math.erfc((K - E) / math.sqrt(V) / math.sqrt(2)) if V else 1.0
        right = sum(1 for x in rows if x["hit"] is not None and x["hit"] > x["base"])
        need = 2 if rule == "R11-D" else 4
        verdict[rule] = {"markets_right": f"{right} of {len(rows)}", "pooled_hit": round(K / N * 100, 1) if N else None,
                         "pooled_expected": round(E / N * 100, 1) if N else None, "pooled_p": p,
                         "pass": bool(right >= need and p < 0.01)}
    for m in res:
        for rule in rules:
            if rule in res[m]:
                res[m][rule].pop("k", None)
                res[m][rule].pop("base_raw", None)
    out = {"markets": res, "verdict": verdict}
    (OUT / "round11_results.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
