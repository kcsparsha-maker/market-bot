"""Round 28 (history/preregistered_round28.md): 0DTE move-size edge vs the volatility-index implied move."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

import backtest_round22 as R
from openplan import is_fomc

H = Path(__file__).resolve().parent / "history"
VOL = {"SPX": "^VIX", "NDX": "^VXN"}


def vol_open(tk):
    d = yf.Ticker(tk).history(start="2014-12-01", auto_adjust=False)
    d.index = pd.to_datetime(d.index.date)
    return d.Open


def frame():
    od = pd.read_pickle(R.LONG / "open_days_full.pkl")
    rows = []
    for sym in ("SPX", "NDX"):
        t = R.days_table(sym)
        o = od[od.sym == sym]
        v = vol_open(VOL[sym]).reindex(t.index)
        d = t.join(o[["abs_gap" if "abs_gap" in o else "gap_atr", "on_range_atr", "prev_range_atr", "atr_pct",
                      "on_vol_rel", "pre_60"]].rename(columns={"prev_range_atr": "prev_range_atr_o", "atr_pct": "atr_pct_o"}),
                   how="inner", rsuffix="_o")
        d["vix"] = v
        d["sym"] = sym
        rows.append(d)
    d = pd.concat(rows)
    d = d.dropna(subset=["vix", "p_T30", "on_range_atr", "prev_range_atr"])
    d["abs_gap"] = d.gap_atr.abs()
    d["abs_pre"] = d.pre_60.abs() / d.atr_pct
    d["mon"] = (d.index.dayofweek == 0).astype(float)
    d["fed"] = [float(is_fomc(x.date())) for x in d.index]
    d["is_ndx"] = (d.sym == "NDX").astype(float)
    full = d.open * d.vix / 100 / math.sqrt(252)
    d["IM930"] = full
    d["IM1000"] = full * math.sqrt(6.0 / 6.5)
    d["R930"] = (d.close - d.open).abs() / d.IM930
    d["R1000"] = (d.close - d.p_T30).abs() / d.IM1000
    d["l_atr_im"] = np.log(d.atr / full)
    d["l_on"] = np.log(d.on_range_atr.clip(lower=0.02))
    d["l_prev"] = np.log(d.prev_range_atr.clip(lower=0.05))
    d["l_rng30"] = np.log(d.rng_T30.clip(lower=0.02))
    d["abs_m30"] = (d.p_T30 - d.open).abs() / d.atr
    d["on_vol_rel"] = d.on_vol_rel.fillna(1.0)
    return d


FEATS = {"930": ["l_atr_im", "abs_gap", "l_on", "l_prev", "atr_pct", "on_vol_rel", "mon", "abs_pre", "fed", "is_ndx"],
         "1000": ["l_atr_im", "l_rng30", "l_prev", "l_on", "abs_m30", "fed", "mon", "is_ndx"]}


def ols(X, y):
    X1 = np.column_stack([np.ones(len(X)), X])
    b = np.linalg.lstsq(X1, y, rcond=None)[0]
    return b


def run(d, when):
    F, rc = FEATS[when], f"R{when}"
    d = d.dropna(subset=F + [rc])
    tr, te = d[d.index < "2021-01-01"], d[d.index >= "2021-01-01"]
    y_tr = np.log(tr[rc].clip(lower=0.02)).values
    y_te = np.log(te[rc].clip(lower=0.02)).values
    mu, sd = tr[F].mean(), tr[F].std().replace(0, 1)
    b = ols(((tr[F] - mu) / sd).values, y_tr)
    pred_te = b[0] + ((te[F] - mu) / sd).values @ b[1:]
    pred_tr = b[0] + ((tr[F] - mu) / sd).values @ b[1:]
    mse_m = float(np.mean((y_te - pred_te) ** 2))
    mse_c = float(np.mean((y_te - y_tr.mean()) ** 2))
    cut = float(1 - mse_m / mse_c)
    # straddle buckets
    s = float(tr[rc].mean())                     # fair premium in IM units (2015-20 average payoff)
    pnl_te = s - te[rc].values
    q = np.quantile(pred_tr, [0.2, 0.4, 0.6, 0.8])
    g_te = np.searchsorted(q, pred_te)
    groups = []
    for k in range(5):
        m = g_te == k
        groups.append({"group": k + 1, "n": int(m.sum()), "seller_pnl_im": round(float(pnl_te[m].mean()), 3),
                       "inside_1x_im_pct": round(float((te[rc].values[m] < 1).mean()) * 100, 1),
                       "avg_move_vs_im": round(float(te[rc].values[m].mean()), 3)})
    a, z = pnl_te[g_te == 0], pnl_te[g_te == 4]
    t = (a.mean() - z.mean()) / math.sqrt(a.var(ddof=1) / len(a) + z.var(ddof=1) / len(z))
    p = 0.5 * math.erfc(t / math.sqrt(2))
    gp = [g["seller_pnl_im"] for g in groups]
    rk = pd.Series(gp).rank().values
    spear = float(np.corrcoef(rk, np.arange(5, 0, -1))[0, 1])
    ok1 = cut >= 0.05
    ok2 = gp[0] > 0 and gp[4] < 0 and p < 0.01 and spear >= 0.8
    by_year = {}
    for yr in range(2021, 2027):
        m = te.index.year == yr
        if m.sum() > 50:
            by_year[yr] = {"quiet_pnl": round(float(pnl_te[m & (g_te == 0)].mean()), 3),
                           "loud_pnl": round(float(pnl_te[m & (g_te == 4)].mean()), 3)}
    per_sym = {}
    for sym in ("SPX", "NDX"):
        m = (te.sym == sym).values
        per_sym[sym] = {"quiet_pnl": round(float(pnl_te[m & (g_te == 0)].mean()), 3),
                        "loud_pnl": round(float(pnl_te[m & (g_te == 4)].mean()), 3)}
    return {"n_train": len(tr), "n_test": len(te), "fair_premium_im": round(s, 3), "mse_cut_pct": round(cut * 100, 1),
            "coef": dict(zip(["bias"] + F, [round(float(x), 4) for x in b])), "mu": mu.round(6).to_dict(),
            "sd": sd.round(6).to_dict(), "cuts": [round(float(x), 4) for x in q], "groups_2021_2026": groups,
            "quiet_minus_loud_t": round(float(t), 2), "p": p, "spearman": round(spear, 2), "by_year": by_year,
            "per_index": per_sym, "R28-1_pass": bool(ok1), "R28-2_pass": bool(ok2)}


def main():
    d = frame()
    print("days", len(d), d.index.min().date(), d.index.max().date(), flush=True)
    res = {w: run(d, w) for w in ("930", "1000")}
    for w, r in res.items():
        print(w, "mse cut", r["mse_cut_pct"], "% | fair premium", r["fair_premium_im"], "| t", r["quiet_minus_loud_t"],
              "p", round(r["p"], 5), "spearman", r["spearman"], "| R28-1", r["R28-1_pass"], "R28-2", r["R28-2_pass"])
        for g in r["groups_2021_2026"]:
            print("   ", g)
        print("    by year", r["by_year"])
        print("    per index", r["per_index"])
    res["verdict"] = {"pass": all(res[w]["R28-1_pass"] and res[w]["R28-2_pass"] for w in ("930", "1000"))}
    print(res["verdict"])
    (H / "round28_results.json").write_text(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
