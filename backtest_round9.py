"""Round 9 (history/preregistered_round9.md): round 8 rules on never-seen 2015-2021 + longer walk-forward model.
Needs history/long/open_days_full.pkl (python open_data.py --full). Writes history/round9_results.json."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from ml_walkforward import GBM

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "history"
LONG = OUT / "long"
D = pd.read_pickle(LONG / "open_days_full.pkl").sort_index()
OLD = D[D.index < "2022-01-01"]
R8 = json.loads((OUT / "round8_results.json").read_text())


def p_one(k, n, p0):
    if n < 10 or p0 <= 0 or p0 >= 1:
        return 1.0
    z = (k - n * p0) / math.sqrt(n * p0 * (1 - p0))
    return 0.5 * math.erfc(z / math.sqrt(2))


def bars(sym):
    new = pd.read_pickle(LONG / f"{sym}_5m.pkl")
    old = pd.read_pickle(LONG / f"{sym}_5m_old.pkl")
    return pd.concat([old[old.index < new.index[0]], new])


def r9_1():
    B = {s: bars(s) for s in ("SPX", "NDX")}
    rows = []
    for day, r in OLD.iterrows():
        if abs(r.gap) < 0.0005:
            continue
        b = B[r.sym]
        tz = b.index.tz
        w = b[(b.index >= pd.Timestamp(f"{day.date()} 09:30", tz=tz)) & (b.index <= pd.Timestamp(f"{day.date()} 10:25", tz=tz))]
        if w.empty:
            continue
        dist = abs(r.o930 - r.c_prev)
        mirror = r.o930 + dist if r.c_prev < r.o930 else r.o930 - dist
        rows.append({"fill": bool(w.Low.min() <= r.c_prev <= w.High.max()), "mirror": bool(w.Low.min() <= mirror <= w.High.max()),
                     "gap_atr": r.gap_atr})
    x = pd.DataFrame(rows)
    a, b = int((x.fill & ~x.mirror).sum()), int((x.mirror & ~x.fill).sum())
    return {"days": len(x), "gap_filled_60": round(x.fill.mean() * 100, 1), "mirror_60": round(x.mirror.mean() * 100, 1),
            "p": round(p_one(a, a + b, 0.5), 4), "pass": bool(x.fill.mean() > x.mirror.mean() and p_one(a, a + b, 0.5) < 0.05)}


def r9_2():
    m = R8["R8-2 first-30 range size"]
    x = OLD.copy()
    x["abs_gap"], x["abs_pre"], x["mon"] = x.gap_atr.abs(), x.pre_60.abs() / x.atr_pct, (x.dow == 0).astype(float)
    feats = list(m["mu"])
    x = x.dropna(subset=feats + ["rng30_atr"])
    pred = m["weights"]["bias"] + sum(m["weights"][k] * (x[k] - m["mu"][k]) / m["sd"][k] for k in feats)
    y = np.log(x.rng30_atr)
    corr = float(np.corrcoef(pred, y)[0, 1])
    n = len(x)
    p = 0.5 * math.erfc(0.5 * math.log((1 + corr) / (1 - corr)) * math.sqrt(n - 3) / math.sqrt(2))
    q = pd.qcut(pred, 5, labels=False)
    return {"days": n, "corr": round(corr, 3), "p": p, "pass": bool(corr > 0.2 and p < 0.05),
            "quintiles_actual_atr": [round(float(x.rng30_atr[q == k].mean()), 3) for k in range(5)]}


def r9_3():
    x = OLD.dropna(subset=["up_first"])
    base_up = x.up_first.mean()
    rules = {"R8-3a gap fade": (x.gap_atr >= 0.25, x.gap_atr <= -0.25),
             "R8-3b overnight-range fade": (x.on_pos >= 0.8, x.on_pos <= 0.2),
             "R8-3c prior-day range fade": (x.open_vs_prev_high_atr > 0, x.open_vs_prev_low_atr < 0)}
    out = {}
    for nm, (dn_call, up_call) in rules.items():
        dn, up = x[dn_call], x[up_call]
        k = int((dn.up_first == 0).sum() + (up.up_first == 1).sum())
        n = len(dn) + len(up)
        base = (len(dn) * (1 - base_up) + len(up) * base_up) / n
        out[nm] = {"calls": n, "right_%": round(k / n * 100, 1), "base_%": round(base * 100, 1), "p": round(p_one(k, n, base), 4),
                   "down_first_after_down_call_%": round((dn.up_first == 0).mean() * 100, 1),
                   "up_first_after_up_call_%": round((up.up_first == 1).mean() * 100, 1),
                   "pass": bool(k / n > base and p_one(k, n, base) < 0.05)}
    return out


FEATS = ["atr_pct", "gap", "gap_atr", "gap_vs_prev", "on_ret", "on_range_atr", "on_pos", "pre_60", "pre_30", "prev_ret",
         "prev_range_atr", "prev_clv", "prev_cc", "open_vs_prev_high_atr", "open_vs_prev_low_atr", "dow", "eur", "jpy",
         "on_vol_rel", "ndx_minus_spx_on", "is_ndx"]
PARAMS = dict(n_trees=150, lr=0.05, depth=2, min_leaf=80, l2=10.0, bins=32)


def r9_4():
    x = D.copy()
    x["is_ndx"] = (x.sym == "NDX").astype(float)
    targets = {"r30_up": (x.r30 > 0).astype(float).where(x.r30 != 0), "r60_up": (x.r60 > 0).astype(float).where(x.r60 != 0),
               "up_first": x.up_first}
    starts = pd.date_range("2018-01-01", "2027-01-01", freq="6MS")
    res = {}
    for tn, y in targets.items():
        preds = []
        for a, b in zip(starts[:-1], starts[1:]):
            mtr = ((x.index < a) & y.notna()).values
            mte = ((x.index >= a) & (x.index < b) & y.notna()).values
            if not mte.any():
                continue
            m = GBM(**PARAMS).fit(x[mtr][FEATS].values.astype(float), y[mtr].values)
            preds.append(pd.DataFrame({"p": m.predict(x[mte][FEATS].values.astype(float)), "y": y[mte].values,
                                       "sym": x[mte].sym.values}, index=x[mte].index))
        P = pd.concat(preds)
        P.to_csv(OUT / f"round9_preds_{tn}.csv")
        r = {}
        for nm, lo, hi in (("2018-2021 (never seen)", "2018-01-01", "2022-01-01"), ("2022-2024", "2022-01-01", "2025-01-01"),
                           ("2025-2026", "2025-01-01", "2027-01-01")):
            s = P[(P.index >= lo) & (P.index < hi)]
            up_rate = s.y.mean()
            naive = max(up_rate, 1 - up_rate)
            row = {"days": int(s.index.nunique())}
            for cut in (0.55, 0.58, 0.60, 0.62):
                conf = s[(s.p - 0.5).abs() >= cut - 0.5]
                right = ((conf.p > 0.5) == (conf.y == 1))
                k, n = int(right.sum()), len(conf)
                row[f"{cut:.2f}"] = {"calls_per_week_per_index": round(n / 2 / row["days"] * 5, 2) if row["days"] else 0,
                                     "right_%": round(k / n * 100, 1) if n else None, "naive_%": round(naive * 100, 1),
                                     "p": round(p_one(k, n, naive), 4) if n else 1.0}
            r[nm] = row
        r["pass"] = bool(r["2018-2021 (never seen)"]["0.58"]["p"] < 0.05 and r["2025-2026"]["0.58"]["p"] < 0.05)
        res[tn] = r
    return res


def main():
    res = {"R9-1 gap fill": r9_1(), "R9-2 first-30 size (frozen)": r9_2(), "R9-3 side-first fades": r9_3(),
           "R9-4 open model": r9_4(), "old_days": int(OLD.index.nunique())}
    (OUT / "round9_results.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
