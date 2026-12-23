"""
Chance a level gets tagged in the first 30 minutes, given its distance from the 9:30 open and the forecast size of
the first 30 minutes (round 8 model, frozen). Fit 2015-2020, checked on 2021-2026.
Writes history/wick_calib.json.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "history"
R8 = json.loads((OUT / "round8_results.json").read_text())["R8-2 first-30 range size"]
X = pd.read_pickle(OUT / "long" / "open_days_full.pkl").sort_index()
X["abs_gap"], X["abs_pre"], X["mon"] = X.gap_atr.abs(), X.pre_60.abs() / X.atr_pct, (X.dow == 0).astype(float)
feats = list(R8["mu"])
X = X.dropna(subset=feats + ["up_wick30_atr", "dn_wick30_atr"])
z = R8["weights"]["bias"] + sum(R8["weights"][k] * (X[k] - R8["mu"][k]) / R8["sd"][k] for k in feats)
X["pred_rng"] = np.exp(z)
EDGES = [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0, 1.3, 1.7, 9]


def curve(df):
    rows = []
    for side, col in (("above", "up_wick30_atr"), ("below", "dn_wick30_atr")):
        for d in np.arange(0.05, 2.5, 0.05):                   # level distance in "forecast range" units
            dist_atr = d * df.pred_rng
            rows.append(pd.DataFrame({"r": d, "hit": (df[col] >= dist_atr).astype(float)}))
    a = pd.concat(rows)
    a["bin"] = pd.cut(a.r, EDGES)
    return a.groupby("bin", observed=True).hit.mean()


def main():
    tr, te = X[X.index < "2021-01-01"], X[X.index >= "2021-01-01"]
    c_tr, c_te = curve(tr), curve(te)
    table = [{"distance_vs_forecast": str(b), "lo": float(b.left), "hi": float(b.right),
              "p_tag_fit_2015_2020": round(float(c_tr[b]) * 100, 1), "p_tag_2021_2026": round(float(c_te[b]) * 100, 1)}
             for b in c_tr.index]
    mae = float(np.mean([abs(r["p_tag_fit_2015_2020"] - r["p_tag_2021_2026"]) for r in table]))
    # does the forecast help? compare with ignoring it (distance in plain ATR, same bins by median scale)
    med = float(tr.pred_rng.median())
    naive_rows, model_rows = [], []
    for side, col in (("above", "up_wick30_atr"), ("below", "dn_wick30_atr")):
        for d_atr in (0.1, 0.2, 0.3, 0.4):
            hit = (te[col] >= d_atr).astype(float).values
            p_naive = float((tr[col] >= d_atr).mean())
            r = d_atr / te.pred_rng.values
            p_model = np.interp(r, [(t["lo"] + t["hi"]) / 2 for t in table[:-1]], [t["p_tag_fit_2015_2020"] / 100 for t in table[:-1]])
            naive_rows.append(np.mean((hit - p_naive) ** 2))
            model_rows.append(np.mean((hit - p_model) ** 2))
    res = {"table": table, "calibration_gap_pts": round(mae, 2), "brier_naive": round(float(np.mean(naive_rows)), 4),
           "brier_with_forecast": round(float(np.mean(model_rows)), 4), "median_forecast_range_atr": round(med, 3)}
    (OUT / "wick_calib.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
