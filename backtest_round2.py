"""
Round 2: the pre-registered ideas in history/preregistered_round2.md, on SPY daily 1994-2026.
Every signal uses only information known before 9:30 ET that day. Outcomes: open->close and
prior close->close direction. Train = first 60% of days, test = last 40%.
Writes history/round2_results.json and history/round2_report.md.
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "history"
TRAIN = 0.60

SIGNALS = {   # id: (description, expected direction)
    "H1": ("Turn of month (last day + first 3)", 1),
    "H2": ("Day before a market holiday", 1),
    "H3": ("After 3+ down closes in a row", 1),
    "H4": ("RSI(2) below 10", 1),
    "H5": ("RSI(2) above 90", -1),
    "H6": ("Yesterday fell 2%+", 1),
    "H7": ("VIX closed above 30", 1),
    "H8": ("VIX jumped 20%+ yesterday", 1),
    "H9": ("Week after monthly options expiration", -1),
    "H10": ("Washout: below 200-day avg and at a 10-day low", 1),
    "H11": ("New 20-day closing high yesterday", 1),
    "H12": ("Mid-month (trading days 9-15)", -1),
}


def pval(k, n, p):
    if n < 10 or p <= 0 or p >= 1:
        return 1.0
    return math.erfc(abs(k - n * p) / math.sqrt(n * p * (1 - p)) / math.sqrt(2))


def rsi2(c):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=0.5, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=0.5, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def load():
    spy = yf.Ticker("SPY").history(period="max", auto_adjust=False)
    vix = yf.Ticker("^VIX").history(period="max", auto_adjust=False)
    for d in (spy, vix):
        d.index = pd.to_datetime(d.index.date)
    return spy, vix["Close"]


def features(spy, vix):
    c, o = spy.Close, spy.Open
    df = pd.DataFrame(index=spy.index)
    df["oc"] = c / o - 1                      # outcome (a)
    df["cc"] = c / c.shift() - 1              # outcome (b)
    df["on"] = o / c.shift() - 1              # overnight: prior close -> open (candidate only)
    # calendar (known in advance)
    dates = df.index
    ym = dates.to_period("M")
    pos = pd.Series(range(len(dates)), index=dates)
    first = pos.groupby(ym).transform("min")
    last = pos.groupby(ym).transform("max")
    day_no = pos - first + 1
    df["H1"] = (pos == last) | (day_no <= 3)
    nxt = pd.Series(dates[1:].append(pd.DatetimeIndex([dates[-1] + pd.Timedelta(days=1)])), index=dates)
    gap_bd = np.busday_count(dates.values.astype("datetime64[D]") + np.timedelta64(1, "D"),
                             nxt.values.astype("datetime64[D]"))
    df["H2"] = gap_bd > 0
    df["H12"] = (day_no >= 9) & (day_no <= 15)
    third_fri = {}
    for p in ym.unique():
        d0 = p.to_timestamp()
        fr = [d0 + pd.Timedelta(days=i) for i in range(31) if (d0 + pd.Timedelta(days=i)).weekday() == 4
              and (d0 + pd.Timedelta(days=i)).month == d0.month]
        third_fri[p] = fr[2]
    tf = pd.Series([third_fri[p] for p in ym], index=dates)
    df["H9"] = (dates > tf) & (dates <= tf + pd.Timedelta(days=7))
    # price/vol state at YESTERDAY's close (shift 1)
    down = (c < c.shift()).astype(int)
    streak = down.groupby((down == 0).cumsum()).cumsum()
    df["H3"] = (streak >= 3).shift(1, fill_value=False)
    r2 = rsi2(c)
    df["H4"] = (r2 < 10).shift(1, fill_value=False)
    df["H5"] = (r2 > 90).shift(1, fill_value=False)
    df["H6"] = (c / c.shift() - 1 <= -0.02).shift(1, fill_value=False)
    v = vix.reindex(dates).ffill()
    df["H7"] = (v > 30).shift(1, fill_value=False)
    df["H8"] = (v / v.shift() - 1 >= 0.20).shift(1, fill_value=False)
    df["H10"] = ((c < c.rolling(200).mean()) & (c <= c.rolling(10).min())).shift(1, fill_value=False)
    df["H11"] = (c >= c.rolling(20).max()).shift(1, fill_value=False)
    df = df[df.index >= "1994-01-01"].dropna(subset=["oc", "cc"])
    return df


def evaluate(df):
    split = df.index[int(len(df) * TRAIN)]
    parts = {"train": df[df.index < split], "test": df[df.index >= split]}
    res = {"split": str(split.date()), "period": [str(df.index[0].date()), str(df.index[-1].date())], "signals": {}}
    pvals = []
    for sid, (desc, exp) in SIGNALS.items():
        r = {"desc": desc, "expected": exp}
        for out in ("oc", "cc"):
            for nm, part in parts.items():
                base = float((part[out] > 0).mean())
                on = part[part[sid].astype(bool)]
                k = int((on[out] > 0).sum())
                n = len(on)
                r[f"{out}_{nm}"] = {"n": n, "up": round(k / n * 100, 1) if n else None, "base": round(base * 100, 1),
                                    "avg_bp": round(float(on[out].mean()) * 1e4, 1) if n else None,
                                    "base_bp": round(float(part[out].mean()) * 1e4, 1),
                                    "p": round(pval(k, n, base), 4),
                                    "right_way": bool(n and ((k / n - base) * exp > 0))}
            tr, te = r[f"{out}_train"], r[f"{out}_test"]
            r[f"{out}_pass_raw"] = tr["right_way"] and te["right_way"] and tr["p"] < 0.05 and te["p"] < 0.05
            pvals.append((sid, out, max(tr["p"], te["p"]) if tr["right_way"] and te["right_way"] else 1.0))
        res["signals"][sid] = r
    # Benjamini-Hochberg on the larger of the two p-values (both splits must hold)
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i][2])
    cut = 0
    for rank, i in enumerate(order, 1):
        if pvals[i][2] <= 0.10 * rank / m:
            cut = rank
    for rank, i in enumerate(order, 1):
        sid, out, p = pvals[i]
        res["signals"][sid][f"{out}_pass"] = bool(rank <= cut and res["signals"][sid][f"{out}_pass_raw"])
    # combine survivors into confident days
    for out in ("oc", "cc"):
        surv = [s for s in SIGNALS if res["signals"][s][f"{out}_pass"]]
        combo = {"signals": surv}
        if surv:
            for nm, part in parts.items():
                vote = sum(part[s].astype(int) * SIGNALS[s][1] for s in surv)
                on = part[vote != 0]
                d = np.sign(vote[vote != 0])
                hit = (np.sign(on[out]) == d)
                gain = on[out] * d
                combo[nm] = {"days_per_week": round(len(on) / len(part) * 5, 2), "n": len(on),
                             "hit": round(float(hit.mean()) * 100, 1),
                             "avg_bp": round(float(gain.mean()) * 1e4, 2),
                             "avg_bp_after_1bp_cost": round(float(gain.mean()) * 1e4 - 1, 2),
                             "base_up": round(float((part[out] > 0).mean()) * 100, 1),
                             "always_long_bp": round(float(part[out].mean()) * 1e4, 2)}
        res[f"combo_{out}"] = combo
    # Post-hoc candidate (grouped AFTER seeing results, so it must prove itself live before the bot
    # may call it confident): any of H3/H4/H6/H8 at today's close -> next overnight session (close -> open).
    fam = df[["H3", "H4", "H6", "H8"]].any(axis=1)
    cand = {"name": "Selloff bounce (overnight)", "signals": ["H3", "H4", "H6", "H8"], "post_hoc": True}
    for nm, part in parts.items():
        f = fam.reindex(part.index)
        on = part[f]
        base = float((part["on"] > 0).mean())
        k, n = int((on["on"] > 0).sum()), len(on)
        cand[nm] = {"n": n, "days_per_week": round(n / len(part) * 5, 2), "up": round(k / n * 100, 1),
                    "base": round(base * 100, 1), "avg_bp": round(float(on["on"].mean()) * 1e4, 1),
                    "base_bp": round(float(part["on"].mean()) * 1e4, 1), "p": round(pval(k, n, base), 4)}
    res["candidate_overnight"] = cand
    return res


def report(res):
    L = [f"# Round 2 results (SPY {res['period'][0]} to {res['period'][1]}, test from {res['split']})", "",
         "Pass = right direction AND p<0.05 on both train and test AND survives the multiple-testing correction.", "",
         "| id | idea | outcome | train: up% (base) | test: up% (base) | test avg move vs normal (bp) | pass |",
         "|---|---|---|---|---|---|---|"]
    for sid, r in res["signals"].items():
        for out, nm in (("oc", "9:30-4:00"), ("cc", "close-close")):
            tr, te = r[f"{out}_train"], r[f"{out}_test"]
            L.append(f"| {sid} | {r['desc']} | {nm} | {tr['up']} ({tr['base']}) n={tr['n']} | {te['up']} ({te['base']}) n={te['n']} | "
                     f"{te['avg_bp']} vs {te['base_bp']} | {'YES' if r[f'{out}_pass'] else 'no'} |")
    for out, nm in (("oc", "9:30-4:00"), ("cc", "close-close")):
        c = res[f"combo_{out}"]
        L += ["", f"## Combined survivors, {nm}: {', '.join(c['signals']) or 'none'}"]
        for sp in ("train", "test"):
            if sp in c:
                x = c[sp]
                L.append(f"- {sp}: {x['days_per_week']} days/week, right {x['hit']}% (market up {x['base_up']}% of all days), "
                         f"avg {x['avg_bp']}bp per day ({x['avg_bp_after_1bp_cost']}bp after cost) vs always-long {x['always_long_bp']}bp")
    (OUT / "round2_report.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    spy, vix = load()
    df = features(spy, vix)
    res = evaluate(df)
    (OUT / "round2_results.json").write_text(json.dumps(res, indent=1, default=str))
    report(res)
