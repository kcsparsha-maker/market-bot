"""Round 14 (history/preregistered_round14.md): rest-of-day range at 10:00 + level tag odds."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
H = ROOT / "history"
LONG = H / "long"
FOMC = set(json.loads((LONG / "fomc_dates.json").read_text()))
FE = ["l_rng30", "l_prev", "l_on", "abs_m30", "fed", "mon"]
EDGES = [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0, 1.3, 1.7, 9]


def bars(sym):
    d = pd.read_pickle(LONG / f"{sym}_5m.pkl")
    o = pd.read_pickle(LONG / f"{sym}_5m_old.pkl")
    return pd.concat([o[o.index < d.index[0]], d])


def rest_rows(sym, days):
    d = bars(sym)
    tz = d.index.tz
    rows = {}
    for day, g in d.groupby(d.index.date):
        ts = pd.Timestamp(day)
        if ts not in days.index:
            continue
        t955, t1555 = pd.Timestamp(f"{day} 09:55", tz=tz), pd.Timestamp(f"{day} 15:55", tz=tz)
        if t955 not in g.index or t1555 not in g.index:
            continue
        rest = g[(g.index >= pd.Timestamp(f"{day} 10:00", tz=tz)) & (g.index <= t1555)]
        rows[ts] = {"p10": float(g.at[t955, "Close"]), "hi": float(rest.High.max()), "lo": float(rest.Low.min()),
                    "close": float(rest.Close.iloc[-1])}
    return pd.DataFrame(rows).T


def build():
    X = pd.read_pickle(LONG / "open_days_full.pkl").sort_index()
    parts = []
    for sym in ("SPX", "NDX"):
        x = X[(X.sym == sym) & X.full_day].copy()
        r = rest_rows(sym, x)
        x = x.join(r, how="inner")
        atr = x.atr_pct * x.c_prev
        x["up_rest"] = (x.hi - x.p10) / atr
        x["dn_rest"] = (x.p10 - x.lo) / atr
        x["rest_rng"] = (x.hi - x.lo) / atr
        x["l_rng30"] = np.log(x.rng30_atr.clip(lower=0.02))
        x["l_prev"] = np.log(x.prev_range_atr.clip(lower=0.05))
        x["l_on"] = np.log(x.on_range_atr.clip(lower=0.02))
        x["abs_m30"] = ((x.p10 - x.o930) / atr).abs()
        x["fed"] = [float(str(d.date()) in FOMC) for d in x.index]
        x["mon"] = (x.dow == 0).astype(float)
        parts.append(x)
    x = pd.concat(parts).dropna(subset=FE + ["rest_rng", "up_rest", "dn_rest"])
    return x[x.rest_rng > 0]


def main():
    x = build()
    tr, te = x[x.index < "2021-01-01"], x[x.index >= "2021-01-01"]
    y_tr, y_te = np.log(tr.rest_rng.values), np.log(te.rest_rng.values)
    A = np.column_stack([np.ones(len(tr))] + [tr[f].values for f in FE])
    beta, *_ = np.linalg.lstsq(A, y_tr, rcond=None)
    pred_te = np.column_stack([np.ones(len(te))] + [te[f].values for f in FE]) @ beta
    pred_tr = A @ beta
    const = y_tr.mean()
    mse_model, mse_const = float(np.mean((y_te - pred_te) ** 2)), float(np.mean((y_te - const) ** 2))
    corr = float(np.corrcoef(pred_te, y_te)[0, 1])
    r1 = {"n_train": len(tr), "n_test": len(te), "corr_test": round(corr, 3),
          "mse_cut_vs_atr_only_pct": round((1 - mse_model / mse_const) * 100, 1),
          "pass": bool(corr >= 0.40 and mse_model <= 0.85 * mse_const),
          "coef": {k: round(float(v), 4) for k, v in zip(["bias"] + FE, beta)},
          "median_rest_range_atr": round(float(np.exp(np.median(y_tr))), 3)}
    # R14-2 tag odds by distance / forecast
    tr = tr.assign(F=np.exp(pred_tr))
    te = te.assign(F=np.exp(pred_te))

    def curve(df):
        rows = []
        for col in ("up_rest", "dn_rest"):
            for dd in np.arange(0.025, 2.5, 0.025):
                rows.append(pd.DataFrame({"r": dd, "hit": (df[col] >= dd * df.F).astype(float).values}))
        a = pd.concat(rows)
        a["bin"] = pd.cut(a.r, EDGES)
        return a.groupby("bin", observed=True).hit.mean()

    c_tr, c_te = curve(tr), curve(te)
    table = [{"lo": float(b.left), "hi": float(b.right), "p_tag_fit_2015_2020": round(float(c_tr[b]) * 100, 1),
              "p_tag_2021_2026": round(float(c_te[b]) * 100, 1)} for b in c_tr.index]
    gap = float(np.mean([abs(t["p_tag_fit_2015_2020"] - t["p_tag_2021_2026"]) for t in table]))
    r2 = {"table": table, "calibration_gap_pts": round(gap, 2), "pass": bool(gap <= 2.0)}
    res = {"R14-1 rest-of-day size": r1, "R14-2 tag odds": r2}
    (H / "round14_results.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
