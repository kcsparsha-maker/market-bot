"""Round 19 (history/preregistered_round19.md): open-size forecast + gap fill on single stocks."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
H = ROOT / "history"
LONG = H / "long"
STOCKS = ["NVDA", "TSLA", "AAPL", "MSFT"]
R8 = json.loads((H / "round8_results.json").read_text())["R8-2 first-30 range size"]
WC = json.loads((H / "wick_calib.json").read_text())["table"]
FE = list(R8["mu"])
EDGES = [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0, 1.3, 1.7, 9]


def stock_days(sym):
    b = pd.read_pickle(LONG / f"{sym}_5m_stock.pkl").tz_convert("America/New_York")
    b = b[(b.index.time >= pd.Timestamp("09:30").time()) & (b.index.time <= pd.Timestamp("15:55").time())]
    rows = {}
    for day, g in b.groupby(b.index.date):
        if g.index[0].time() != pd.Timestamp("09:30").time() or len(g) < 60:
            continue
        f30 = g[g.index.time < pd.Timestamp("10:00").time()]
        f60 = g[g.index.time < pd.Timestamp("10:30").time()]
        rows[pd.Timestamp(day)] = {"o": float(g.Open.iloc[0]), "h": float(g.High.max()), "l": float(g.Low.min()),
                                   "c": float(g.Close.iloc[-1]), "h30": float(f30.High.max()), "l30": float(f30.Low.min()),
                                   "h60": float(f60.High.max()), "l60": float(f60.Low.min())}
    d = pd.DataFrame(rows).T.sort_index()
    pc = d.c.shift()
    tr = pd.concat([d.h - d.l, (d.h - pc).abs(), (d.l - pc).abs()], axis=1).max(axis=1)
    d["atr"] = tr.rolling(14).mean().shift()           # known before today
    d["pc"] = pc
    d["prev_range_atr"] = ((d.h - d.l) / d.atr).shift()
    return d.dropna()


def main():
    idx = pd.read_pickle(LONG / "open_days_full.pkl")
    ndx = idx[idx.sym == "NDX"]
    out, pooled = {}, []
    for s in STOCKS:
        d = stock_days(s).join(ndx[["atr_pct", "gap", "on_range_atr", "on_vol_rel", "pre_60", "dow"]].add_prefix("i_"), how="inner")
        sp = d.atr / d.pc                                    # stock ATR %
        x = pd.DataFrame(index=d.index)
        x["abs_gap"] = d.i_gap.abs() / sp                    # index gap in STOCK ATR units (current recipe)
        x["on_range_atr"] = d.i_on_range_atr * d.i_atr_pct / sp
        x["prev_range_atr"] = d.prev_range_atr
        x["atr_pct"] = sp
        x["on_vol_rel"] = d.i_on_vol_rel
        x["mon"] = (d.i_dow == 0).astype(float)
        x["abs_pre"] = d.i_pre_60.abs() / sp
        ok = x.notna().all(axis=1)
        x, d = x[ok], d[ok]
        z = R8["weights"]["bias"] + sum(R8["weights"][k] * (x[k] - R8["mu"][k]) / R8["sd"][k] for k in FE)
        d = d.assign(F_cur=np.exp(z), rng30=(d.h30 - d.l30) / d.atr, up30=(d.h30 - d.o) / d.atr, dn30=(d.o - d.l30) / d.atr,
                     own_gap=(d.o - d.pc).abs() / d.atr, gap_atr=(d.o - d.pc) / d.atr, sym=s)
        d = d[d.rng30 > 0]
        ratio = d.rng30 / d.F_cur
        out[s] = {"R19-1": {"n": len(d), "corr": round(float(np.corrcoef(np.log(d.F_cur), np.log(d.rng30))[0, 1]), 3),
                            "median_actual_over_forecast": round(float(ratio.median()), 3),
                            "typical_actual_rng30_atr": round(float(d.rng30.median()), 3)}}
        r = out[s]["R19-1"]
        r["unreliable"] = bool(not (0.85 <= r["median_actual_over_forecast"] <= 1.15) or r["corr"] < 0.30)
        pooled.append(d)
    P = pd.concat(pooled)
    P["l_cur"], P["l_prev"], P["mon"] = np.log(P.F_cur), np.log(P.prev_range_atr.clip(lower=0.05)), (P.index.dayofweek == 0).astype(float)
    FE2 = ["l_cur", "l_prev", "own_gap", "mon"]
    tr, te = P[P.index < "2022-01-01"], P[P.index >= "2022-01-01"]
    A = np.column_stack([np.ones(len(tr))] + [tr[f].values for f in FE2])
    beta, *_ = np.linalg.lstsq(A, np.log(tr.rng30.values), rcond=None)
    te = te.assign(F_new=np.exp(np.column_stack([np.ones(len(te))] + [te[f].values for f in FE2]) @ beta))
    good_c = good_b = 0
    for s in STOCKS:
        t = te[te.sym == s]
        c = float(np.corrcoef(np.log(t.F_new), np.log(t.rng30))[0, 1])
        mb = float((t.rng30 / t.F_new).median())
        out[s]["R19-2"] = {"n_test": len(t), "corr": round(c, 3), "median_actual_over_forecast": round(mb, 3)}
        good_c += c >= 0.35
        good_b += 0.9 <= mb <= 1.1
    xs = [(r["lo"] + min(r["hi"], 2.5)) / 2 for r in WC]
    ys = [r["p_tag_2021_2026"] for r in WC]
    rows = []
    for col in ("up30", "dn30"):
        for dd in np.arange(0.05, 2.5, 0.05):
            rows.append(pd.DataFrame({"r": dd, "hit": (te[col] >= dd * te.F_new).astype(float).values}))
    a = pd.concat(rows)
    a["bin"] = pd.cut(a.r, EDGES)
    emp = a.groupby("bin", observed=True).hit.mean() * 100
    cal = [{"bin": str(b), "table_says": round(float(np.interp((b.left + min(b.right, 2.5)) / 2, xs, ys)), 1),
            "stocks_2022_2026": round(float(emp[b]), 1)} for b in emp.index]
    gap_pts = float(np.mean([abs(c["table_says"] - c["stocks_2022_2026"]) for c in cal]))
    verdict2 = {"corr_ok": f"{good_c} of 4", "bias_ok": f"{good_b} of 4", "tag_odds_gap_pts": round(gap_pts, 2),
                "pass": bool(good_c >= 3 and good_b >= 3 and gap_pts <= 3), "coef": dict(zip(["bias"] + FE2, [round(float(b), 4) for b in beta]))}
    # R19-3 gap fill vs mirror for stocks
    P["filled60"] = np.where(P.gap_atr > 0, P.l60 <= P.pc, P.h60 >= P.pc)
    mirror = np.where(P.gap_atr > 0, P.h60 >= P.o + (P.o - P.pc), P.l60 <= P.o - (P.pc - P.o))
    P["mirror60"] = mirror
    bins = [0.05, 0.15, 0.3, 0.5, 0.8, 9]
    P["gbin"] = pd.cut(P.gap_atr.abs(), bins)
    g3 = {}
    for name, part in (("2017_2021", P[P.index < "2022-01-01"]), ("2022_2026", P[P.index >= "2022-01-01"])):
        g = part.dropna(subset=["gbin"]).groupby("gbin", observed=True)
        g3[name] = {str(k): {"n": int(len(v)), "filled_60": round(float(v.filled60.mean()) * 100, 1),
                             "mirror_60": round(float(v.mirror60.mean()) * 100, 1)} for k, v in g}
    agree = all(abs(g3["2017_2021"][k]["filled_60"] - g3["2022_2026"][k]["filled_60"]) <= 5 for k in g3["2017_2021"])
    res = {"stocks": out, "R19-2 verdict": verdict2, "R19-2 tag calibration": cal, "R19-3 gap fill": g3, "R19-3 periods_agree": agree}
    (H / "round19_results.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({"stocks": out, "R19-2 verdict": verdict2, "R19-3 periods_agree": agree}, indent=1))
    for k in g3["2022_2026"]:
        print("gap", k, g3["2017_2021"][k], g3["2022_2026"][k])


if __name__ == "__main__":
    main()
