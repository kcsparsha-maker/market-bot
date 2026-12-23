"""
Economic surprises (actual vs forecast) at 8:30 ET vs the S&P 500 the same day.
Data: history/long/econ_calendar.json (fetch_econ.py, Nasdaq feed) + history/long/SPX_5m.pkl (ET).
Only information available by 9:25 is used to define each signal; outcomes are 9:30-16:00.
A surprise is scored against that event's own past surprises (expanding std): no peeking.
Writes history/econ_results.json and history/econ_report.md.
"""
import json
import math
import re
from datetime import time as dtime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
HIST = ROOT / "history"

# 8:30 ET releases. sign = what a HIGHER-than-forecast number has textbook-meant for stocks
# in the 2022-26 inflation/Fed regime (hot inflation = bad). Labour data is left unsigned.
GROUPS = {
    "inflation": (-1, [r"^CPI\b", r"^Core CPI", r"^PPI\b", r"^Core PPI", r"PCE Price", r"^Core PCE"]),
    "jobs": (0, [r"Nonfarm Payrolls", r"^Unemployment Rate", r"Average Hourly Earnings", r"Initial Jobless Claims"]),
    "growth": (0, [r"^Retail Sales", r"^Core Retail Sales", r"^GDP\b", r"^Durable Goods Orders", r"Philadelphia Fed Manufacturing", r"NY Empire State"]),
}


def num(s):
    if s is None:
        return None
    s = s.replace(",", "").replace("$", "").strip()
    m = re.match(r"^(-?\d+(\.\d+)?)\s*([KMBT%]?)", s)
    if not m:
        return None
    v = float(m.group(1))
    return v * {"K": 1e3, "M": 1e6, "B": 1e9, "T": 1e12}.get(m.group(3), 1)


def pval(k, n, p=0.5):
    if n == 0:
        return 1.0
    z = (k - n * p) / math.sqrt(n * p * (1 - p))
    return math.erfc(abs(z) / math.sqrt(2))


def main():
    cal = json.loads((HIST / "long" / "econ_calendar.json").read_text())
    spx = pd.read_pickle(HIST / "long" / "SPX_5m.pkl")
    t = spx.index.time
    days = {}
    for d, g in spx.groupby(spx.index.date):
        tt = g.index.time
        pre = g[(tt >= dtime(8, 25)) & (tt < dtime(8, 30))]
        at925 = g[(tt >= dtime(9, 20)) & (tt < dtime(9, 30))]
        rth = g[(tt >= dtime(9, 30)) & (tt < dtime(16, 0))]
        if pre.empty or at925.empty or len(rth) < 60:
            continue
        days[str(d)] = {"p830": pre.Close.iloc[-1], "p925": at925.Close.iloc[-1], "o": rth.Open.iloc[0],
                        "c": rth.Close.iloc[-1], "h": rth.High.max(), "l": rth.Low.min()}
    rng = pd.Series({k: (v["h"] - v["l"]) / v["o"] for k, v in days.items()}).sort_index()
    atr_pct = rng.rolling(14).mean().shift(1)      # yesterday's 14-day average range, known pre-open

    rows, hist_surp = [], {}
    for d in sorted(cal):
        if d not in days:
            continue
        best = {}
        for ev in cal[d]:
            name = ev.get("event") or ""
            a, c = num(ev.get("actual")), num(ev.get("consensus"))
            for grp, (sign, pats) in GROUPS.items():
                if any(re.search(p, name) for p in pats) and a is not None and c is not None:
                    key = re.sub(r"\s*\(.*?\)", "", name).strip()
                    past = hist_surp.setdefault(key, [])
                    s = a - c
                    sd = np.std(past) if len(past) >= 6 else None
                    past.append(s)
                    if not sd:
                        continue
                    z = s / sd
                    if grp not in best or abs(z) > abs(best[grp]["z"]):
                        best[grp] = {"z": z, "event": key, "sign": sign}
        dv = days[d]
        react = dv["p925"] / dv["p830"] - 1
        oc = dv["c"] / dv["o"] - 1
        for grp, b in best.items():
            rows.append({"date": d, "group": grp, "event": b["event"], "z": b["z"], "react": react, "oc": oc,
                         "range_x": rng[d] / atr_pct[d] if d in atr_pct and atr_pct[d] > 0 else np.nan})
    df = pd.DataFrame(rows)
    df.to_csv(HIST / "econ_events_graded.csv", index=False)

    out = {"n_days_with_events": int(df.date.nunique()), "period": [df.date.min(), df.date.max()]}
    no_event = [k for k in days if k not in set(df.date) and k in atr_pct and atr_pct[k] > 0]
    out["normal_range_x"] = round(float(np.nanmean([rng[k] / atr_pct[k] for k in no_event])), 3)
    res = {}
    for grp, g in df.groupby("group"):
        big = g[g.z.abs() >= 1]
        r = {"n": int(len(g)), "n_big": int(len(big)),
             "range_x_all": round(float(g.range_x.mean()), 3), "range_x_big": round(float(big.range_x.mean()), 3) if len(big) else None}
        # 1) does the pre-open reaction continue into the session?  (same sign 8:30->9:25 and 9:30->16:00)
        for name, sub in (("all", g), ("big", big)):
            s = sub[(sub.react.abs() > 1e-4) & (sub.oc.abs() > 1e-4)]
            k = int((np.sign(s.react) == np.sign(s.oc)).sum())
            r[f"continue_{name}"] = {"n": int(len(s)), "pct": round(k / len(s) * 100, 1) if len(s) else None,
                                     "p": round(pval(k, len(s)), 3)}
        # 2) textbook sign (inflation only): hot -> stocks down during the session?
        sign = GROUPS[grp][0]
        if sign:
            s = big[big.oc.abs() > 1e-4]
            k = int((np.sign(s.z * sign) == np.sign(s.oc)).sum())
            r["textbook_big"] = {"n": int(len(s)), "pct": round(k / len(s) * 100, 1) if len(s) else None,
                                 "p": round(pval(k, len(s)), 3)}
            s = big[big.react.abs() > 1e-4]
            k = int((np.sign(s.z * sign) == np.sign(s.react)).sum())
            r["textbook_reaction_big"] = {"n": int(len(s)), "pct": round(k / len(s) * 100, 1) if len(s) else None}
        res[grp] = r
    out["groups"] = res
    (HIST / "econ_results.json").write_text(json.dumps(out, indent=1, default=str))

    L = [f"# Economic surprise test ({out['period'][0]} to {out['period'][1]})", "",
         f"Days with a graded 8:30 release: {out['n_days_with_events']}. Normal-day range = {out['normal_range_x']}x the 14-day average.", "",
         "| group | releases | big surprises (|z|>=1) | range x avg (all / big) | pre-open move continued 9:30-16:00 (all) | same, big surprises | textbook direction, big |",
         "|---|---|---|---|---|---|---|"]
    for grp, r in res.items():
        tb = r.get("textbook_big")
        L.append(f"| {grp} | {r['n']} | {r['n_big']} | {r['range_x_all']} / {r['range_x_big']} | "
                 f"{r['continue_all']['pct']}% (n={r['continue_all']['n']}, p={r['continue_all']['p']}) | "
                 f"{r['continue_big']['pct']}% (n={r['continue_big']['n']}, p={r['continue_big']['p']}) | "
                 + (f"{tb['pct']}% (n={tb['n']}, p={tb['p']})" if tb else "n/a") + " |")
    (HIST / "econ_report.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
