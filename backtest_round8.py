"""Round 8 (history/preregistered_round8.md): the 9:30 open. Writes history/round8_results.json + report."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from ml_walkforward import GBM

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "history"
D = pd.read_pickle(OUT / "long" / "open_days.pkl").sort_index()
DATES = sorted(set(D.index))
CUT = DATES[int(len(DATES) * 0.6)]


def p_one(k, n, p0):
    if n < 10 or p0 <= 0 or p0 >= 1:
        return 1.0
    z = (k - n * p0) / math.sqrt(n * p0 * (1 - p0))
    return 0.5 * math.erfc(z / math.sqrt(2))


def split(df):
    return {"train": df[df.index < CUT], "test": df[df.index >= CUT]}


# ---------------------------------------------------------------- R8-1 gap fill vs mirror
def r8_1():
    bars = {s: pd.read_pickle(OUT / "long" / f"{s}_5m.pkl") for s in ("SPX", "NDX")}
    res, rows = {}, []
    for day, r in D.iterrows():
        if abs(r.gap) < 0.0005:
            continue
        b = bars[r.sym]
        tz = b.index.tz
        dist = abs(r.o930 - r.c_prev)
        mirror = r.o930 + dist if r.c_prev < r.o930 else r.o930 - dist
        out = {"date": day, "sym": r.sym, "gap_atr": r.gap_atr}
        for mins, until in ((30, "09:55"), (60, "10:25")):
            w = b[(b.index >= pd.Timestamp(f"{day.date()} 09:30", tz=tz)) & (b.index <= pd.Timestamp(f"{day.date()} {until}", tz=tz))]
            lo, hi = w.Low.min(), w.High.max()
            out[f"fill{mins}"] = bool(lo <= r.c_prev <= hi)
            out[f"mirror{mins}"] = bool(lo <= mirror <= hi)
        rows.append(out)
    x = pd.DataFrame(rows).set_index("date")
    for nm, part in split(x).items():
        for mins in (30, 60):
            f, m = part[f"fill{mins}"], part[f"mirror{mins}"]
            only_f, only_m = int((f & ~m).sum()), int((m & ~f).sum())     # McNemar: discordant pairs
            n = only_f + only_m
            res[f"{nm}_{mins}"] = {"days": len(part), "gap_filled": round(f.mean() * 100, 1), "mirror_touched": round(m.mean() * 100, 1),
                                   "p": round(p_one(only_f, n, 0.5), 4)}
    res["pass_60"] = bool(res["train_60"]["p"] < 0.05 and res["test_60"]["p"] < 0.05 and res["test_60"]["gap_filled"] > res["test_60"]["mirror_touched"])
    res["pass_30"] = bool(res["train_30"]["p"] < 0.05 and res["test_30"]["p"] < 0.05 and res["test_30"]["gap_filled"] > res["test_30"]["mirror_touched"])
    tab = []
    bins = [0, 0.1, 0.25, 0.5, 1.0, 9]
    x["size"] = pd.cut(x.gap_atr.abs(), bins)
    for b_, g in x.groupby("size", observed=True):
        tab.append({"gap_size_atr": str(b_), "days": len(g), "filled_30": round(g.fill30.mean() * 100, 1),
                    "mirror_30": round(g.mirror30.mean() * 100, 1), "filled_60": round(g.fill60.mean() * 100, 1),
                    "mirror_60": round(g.mirror60.mean() * 100, 1)})
    res["by_size"] = tab
    return res


# ---------------------------------------------------------------- R8-2 first-30 range size
def r8_2():
    x = D.copy()
    x["abs_gap"], x["abs_pre"], x["mon"] = x.gap_atr.abs(), x.pre_60.abs() / x.atr_pct, (x.dow == 0).astype(float)
    feats = ["abs_gap", "on_range_atr", "prev_range_atr", "atr_pct", "on_vol_rel", "mon", "abs_pre"]
    x = x.dropna(subset=feats + ["rng30_atr"])
    x["y"] = np.log(x.rng30_atr)
    s = split(x)
    tr, te = s["train"], s["test"]
    mu, sd = tr[feats].mean(), tr[feats].std()
    A = np.column_stack([np.ones(len(tr)), ((tr[feats] - mu) / sd).values])
    w, *_ = np.linalg.lstsq(A, tr.y.values, rcond=None)
    pred = np.column_stack([np.ones(len(te)), ((te[feats] - mu) / sd).values]) @ w
    corr = float(np.corrcoef(pred, te.y)[0, 1])
    n = len(te)
    z = 0.5 * math.log((1 + corr) / (1 - corr)) * math.sqrt(n - 3)
    p = 0.5 * math.erfc(z / math.sqrt(2))
    mse_model, mse_naive = float(np.mean((pred - te.y) ** 2)), float(np.mean((tr.y.mean() - te.y) ** 2))
    q = pd.qcut(pred, 5, labels=False)
    act = np.exp(te.y)
    buckets = [{"predicted_quintile": int(k) + 1, "actual_avg_first30_range_atr": round(float(act[q == k].mean()), 3)} for k in range(5)]
    return {"test_corr": round(corr, 3), "p": round(p, 6), "mse_model": round(mse_model, 4), "mse_naive": round(mse_naive, 4),
            "pass": bool(corr > 0.2 and p < 0.05 and mse_model < mse_naive), "weights": dict(zip(["bias"] + feats, np.round(w, 4).tolist())),
            "mu": mu.to_dict(), "sd": sd.to_dict(), "test_buckets": buckets}


# ---------------------------------------------------------------- R8-3 which side first, fade rules
def r8_3():
    x = D.dropna(subset=["up_first"])
    rules = {"R8-3a gap fade": (x.gap_atr >= 0.25, x.gap_atr <= -0.25),
             "R8-3b overnight-range fade": (x.on_pos >= 0.8, x.on_pos <= 0.2),
             "R8-3c prior-day range fade": (x.open_vs_prev_high_atr > 0, x.open_vs_prev_low_atr < 0)}
    res = {}
    for nm, (dn_call, up_call) in rules.items():
        r = {}
        for part_nm in ("train", "test"):
            m = (x.index < CUT) if part_nm == "train" else (x.index >= CUT)
            base_up = x.up_first[m].mean()
            dn, up = x[m & dn_call], x[m & up_call]
            k = int((dn.up_first == 0).sum() + (up.up_first == 1).sum())
            n = len(dn) + len(up)
            base = (len(dn) * (1 - base_up) + len(up) * base_up) / n
            r[part_nm] = {"down_calls": len(dn), "down_first_%": round((dn.up_first == 0).mean() * 100, 1),
                          "up_calls": len(up), "up_first_%": round((up.up_first == 1).mean() * 100, 1),
                          "right_%": round(k / n * 100, 1), "base_%": round(base * 100, 1), "p": round(p_one(k, n, base), 4)}
        r["pass"] = bool(r["train"]["p"] < 0.05 and r["test"]["p"] < 0.05)
        res[nm] = r
    return res


# ---------------------------------------------------------------- R8-4 walk-forward model
FEATS = ["atr_pct", "gap", "gap_atr", "gap_vs_prev", "on_ret", "on_range_atr", "on_pos", "pre_60", "pre_30", "prev_ret",
         "prev_range_atr", "prev_clv", "prev_cc", "open_vs_prev_high_atr", "open_vs_prev_low_atr", "dow", "eur", "jpy",
         "on_vol_rel", "ndx_minus_spx_on", "is_ndx"]
PARAMS = dict(n_trees=150, lr=0.05, depth=2, min_leaf=80, l2=10.0, bins=32)


def r8_4():
    x = D.copy()
    x["is_ndx"] = (x.sym == "NDX").astype(float)
    targets = {"r30_up": (x.r30 > 0).astype(float).where(x.r30 != 0), "r60_up": (x.r60 > 0).astype(float).where(x.r60 != 0),
               "up_first": x.up_first}
    starts = pd.date_range("2023-07-01", "2027-01-01", freq="6MS")
    res = {}
    for tn, y in targets.items():
        preds = []
        for a, b in zip(starts[:-1], starts[1:]):
            mtr = ((x.index < a) & y.notna()).values
            mte = ((x.index >= a) & (x.index < b) & y.notna()).values
            if not mte.any():
                continue
            tr, te = x[mtr], x[mte]
            m = GBM(**PARAMS).fit(tr[FEATS].values.astype(float), y[mtr].values)
            preds.append(pd.DataFrame({"p": m.predict(te[FEATS].values.astype(float)), "y": y[mte].values,
                                       "sym": te.sym.values}, index=te.index))
        P = pd.concat(preds)
        r = {}
        for nm, lo, hi in (("2023H2-2024", "2023-07-01", "2025-01-01"), ("2025-2026", "2025-01-01", "2027-01-01")):
            s = P[(P.index >= lo) & (P.index < hi)]
            up_rate = s.y.mean()
            naive = max(up_rate, 1 - up_rate)
            conf = s[(s.p - 0.5).abs() >= 0.08]
            right = ((conf.p > 0.5) == (conf.y == 1))
            k, n = int(right.sum()), len(conf)
            ndays = s.index.nunique()
            r[nm] = {"days": ndays, "confident_calls": n, "calls_per_week_per_index": round(n / 2 / ndays * 5, 2),
                     "right_%": round(k / n * 100, 1) if n else None, "naive_best_%": round(naive * 100, 1),
                     "p": round(p_one(k, n, naive), 4) if n else 1.0,
                     "all_days_right_%": round(float(((s.p > 0.5) == (s.y == 1)).mean()) * 100, 1)}
        r["pass"] = bool(all(r[k]["p"] < 0.05 for k in ("2023H2-2024", "2025-2026")))
        res[tn] = r
        P.to_csv(OUT / f"round8_preds_{tn}.csv")
    return res


def main():
    res = {"R8-1 gap fill vs mirror": r8_1(), "R8-2 first-30 range size": r8_2(), "R8-3 which side first": r8_3(),
           "R8-4 walk-forward model": r8_4(), "split": str(CUT.date())}
    (OUT / "round8_results.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
