"""Round 12 (see history/preregistered_round12.md). R12-1..3: size residuals on news / FOMC / OPEX days.
R12-4: Bitcoin overnight move vs first-30-minute direction (needs history/long/BTC_5m_all.pkl)."""
import json
import math
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
H = ROOT / "history"
R8 = json.loads((H / "round8_results.json").read_text())["R8-2 first-30 range size"]
X = pd.read_pickle(H / "long" / "open_days_full.pkl").sort_index()
X["abs_gap"], X["abs_pre"], X["mon"] = X.gap_atr.abs(), X.pre_60.abs() / X.atr_pct, (X.dow == 0).astype(float)
FE = list(R8["mu"])
X = X.dropna(subset=FE + ["rng30_atr"])
X = X[X.rng30_atr > 0]
z = R8["weights"]["bias"] + sum(R8["weights"][k] * (X[k] - R8["mu"][k]) / R8["sd"][k] for k in FE)
X["resid"] = np.log(X.rng30_atr) - z
DAY = X.groupby(level=0).resid.mean()          # one value per day (SPX/NDX averaged)


def pnorm_upper(zv):
    return 0.5 * math.erfc(zv / math.sqrt(2))


def welch(a, b, side):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 5:
        return {"n": len(a), "diff": None, "p": None}
    d = a.mean() - b.mean()
    se = math.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    zv = d / se
    p = pnorm_upper(zv) if side == ">" else pnorm_upper(-zv) if side == "<" else 2 * pnorm_upper(abs(zv))
    return {"n": int(len(a)), "diff_pct": round((math.exp(d) - 1) * 100, 1), "p": round(p, 4)}


def window_test(dates, lo, hi, side):
    w = DAY[(DAY.index >= lo) & (DAY.index < hi)]
    ev = w.index.isin(pd.DatetimeIndex(dates))
    return welch(w[ev], w[~ev], side)


def r12_1():
    cal = json.loads((H / "long" / "econ_calendar.json").read_text())
    keys = ("CPI", "PPI", "Nonfarm Payrolls", "Retail Sales", "GDP", "PCE")
    big = sorted(pd.Timestamp(d) for d, evs in cal.items()
                 if any(e["time"] == "08:30" and any(k in e["event"] for k in keys) for e in evs))
    big = [d for d in big if d in DAY.index]
    cut = big[int(len(big) * 0.6)]
    lo, hi = pd.Timestamp(min(cal)), pd.Timestamp(max(cal)) + timedelta(days=1)
    a = window_test(big, lo, cut, ">")
    b = window_test(big, cut, hi, ">")
    return {"first_60pct": a, "last_40pct": b, "split": str(cut.date()),
            "pass": bool(a["p"] is not None and b["p"] is not None and a["p"] < 0.05 and b["p"] < 0.05)}


def r12_2():
    f = [pd.Timestamp(d) for d in json.loads((H / "long" / "fomc_dates.json").read_text())]
    a = window_test(f, pd.Timestamp("2015-01-01"), pd.Timestamp("2021-01-01"), "<")
    b = window_test(f, pd.Timestamp("2021-01-01"), pd.Timestamp("2027-01-01"), "<")
    return {"2015_2020": a, "2021_2026": b, "pass": bool(a["p"] < 0.05 and b["p"] < 0.05)}


def r12_3():
    opex = [d for d in DAY.index if d.weekday() == 4 and 15 <= d.day <= 21]
    a = window_test(opex, pd.Timestamp("2015-01-01"), pd.Timestamp("2021-01-01"), "two")
    b = window_test(opex, pd.Timestamp("2021-01-01"), pd.Timestamp("2027-01-01"), "two")
    same = a["diff_pct"] is not None and b["diff_pct"] is not None and np.sign(a["diff_pct"]) == np.sign(b["diff_pct"])
    return {"2015_2020": a, "2021_2026": b, "pass": bool(a["p"] < 0.05 and b["p"] < 0.05 and same)}


def r12_4():
    p = H / "long" / "BTC_5m_all.pkl"
    if not p.exists():
        return {"skipped": "no BTC data yet"}
    btc = pd.read_pickle(p).tz_convert("America/New_York")
    c = btc.Close
    rows = []
    days = sorted(set(X.index))
    tz = c.index.tz
    for i in range(1, len(days)):
        d, pd_ = days[i], days[i - 1]
        ta = pd.Timestamp(f"{pd_.date()} 15:55", tz=tz)      # bar closing at 4:00 pm
        tb = pd.Timestamp(f"{d.date()} 09:20", tz=tz)        # bar closing at 9:25 am
        ia, ib = c.index.searchsorted(ta, "right") - 1, c.index.searchsorted(tb, "right") - 1
        if ia < 0 or ib < 0 or ta - c.index[ia] > pd.Timedelta("30min") or tb - c.index[ib] > pd.Timedelta("30min"):
            continue
        rows.append((d, float(c.iloc[ib] / c.iloc[ia] - 1)))
    bt = pd.Series(dict(rows))
    X2 = X.join(bt.rename("btc_on"), how="inner")
    X2 = X2[X2.r30 != 0]
    X2["up"] = (X2.r30 > 0).astype(float)
    fit = X2[(X2.index >= "2018-01-01") & (X2.index < "2022-01-01")]
    if len(fit) < 200:
        return {"skipped": f"too little BTC overlap ({len(fit)})"}
    hi_cut, lo_cut = fit.btc_on.quantile(0.8), fit.btc_on.quantile(0.2)
    out = {"cuts": [round(lo_cut * 100, 2), round(hi_cut * 100, 2)]}
    for name, lo, hi in (("2018_2021", "2018-01-01", "2022-01-01"), ("2022_2026", "2022-01-01", "2027-01-01")):
        w = X2[(X2.index >= lo) & (X2.index < hi)]
        res = {}
        k_all = n_all = e_all = 0.0
        for sym in ("SPX", "NDX"):
            s = w[w.sym == sym]
            base_up = s.up.mean()
            up_sig, dn_sig = s[s.btc_on >= hi_cut], s[s.btc_on <= lo_cut]
            k = up_sig.up.sum() + (1 - dn_sig.up).sum()
            n = len(up_sig) + len(dn_sig)
            exp = len(up_sig) * base_up + len(dn_sig) * (1 - base_up)
            res[sym] = {"n": int(n), "hit": round(k / n * 100, 1), "base": round(exp / n * 100, 1)}
            k_all, n_all, e_all = k_all + k, n_all + n, e_all + exp
        var = e_all / n_all * (1 - e_all / n_all) * n_all
        res["pooled_p"] = round(pnorm_upper((k_all - e_all) / math.sqrt(var)), 4)
        res["right_both"] = all(res[s]["hit"] > res[s]["base"] for s in ("SPX", "NDX"))
        out[name] = res
    out["pass"] = bool(all(out[w]["right_both"] and out[w]["pooled_p"] < 0.05 for w in ("2018_2021", "2022_2026")))
    return out


if __name__ == "__main__":
    which = sys.argv[1:] or ["1", "2", "3", "4"]
    res = {}
    for k in which:
        res[f"R12-{k}"] = {"1": r12_1, "2": r12_2, "3": r12_3, "4": r12_4}[k]()
    path = H / "round12_results.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    old.update(res)
    path.write_text(json.dumps(old, indent=1))
    print(json.dumps(res, indent=1))
