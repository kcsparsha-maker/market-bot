"""
Does the market regime (distribution days, follow-through state, top-risk score) tell us
anything about the next day or the next weeks?  Walk-forward on SPY daily data since 1999.
Each day's regime is computed from data up to that day's close only; the outcome is the
NEXT session(s).  Writes history/regime_results.json and history/regime_report.md.
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

import regime

ROOT = Path(__file__).resolve().parent
HIST = ROOT / "history"


def load(sym):
    df = yf.Ticker(sym).history(period="max", auto_adjust=False)
    df.index = pd.to_datetime(df.index.date)
    return df[["Open", "High", "Low", "Close", "Volume"]]


def pval(k, n, p=0.5):
    """two-sided binomial p via normal approx"""
    if n == 0:
        return 1.0
    z = (k - n * p) / math.sqrt(n * p * (1 - p))
    return math.erfc(abs(z) / math.sqrt(2))


def main():
    spy = load("SPY")
    secs = {s: load(s) for s in regime.DEFENSIVE + regime.OFFENSIVE}
    rsp = load("RSP")
    spy = spy[spy.index >= "1998-01-01"]
    c, o, h, lo = spy.Close, spy.Open, spy.High, spy.Low
    tr = pd.concat([h - lo, (h - c.shift()).abs(), (lo - c.shift()).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean()

    rows = []
    idx = spy.index
    for i in range(260, len(spy) - 21):
        t = idx[i]
        win = spy.iloc[: i + 1].iloc[-300:]
        dd = regime.distribution_days(win)
        ft = regime.ftd_state(win)
        sec = {s: d[d.index <= t].iloc[-30:] for s, d in secs.items() if (d.index <= t).sum() > 30}
        r_ = rsp[rsp.index <= t].iloc[-30:] if (rsp.index <= t).sum() > 30 else None
        top = regime.top_risk(win, sec, r_, win)
        n1 = i + 1
        rows.append({
            "date": t, "risk": dd["risk"], "d25": dd["d25"], "ftd": ft["state"], "top": top["score"],
            "next_up": c.iloc[n1] > c.iloc[i],
            "next_oc_up": c.iloc[n1] > o.iloc[n1],
            "next_ret": c.iloc[n1] / c.iloc[i] - 1,
            "next_range_atr": (h.iloc[n1] - lo.iloc[n1]) / atr.iloc[i],
            # breakout follow-through: next day trades above today's high -> closes above it?
            "pdh_break": h.iloc[n1] > h.iloc[i], "pdh_hold": c.iloc[n1] > h.iloc[i],
            "pdl_break": lo.iloc[n1] < lo.iloc[i], "pdl_hold": c.iloc[n1] < lo.iloc[i],
            "fwd5": c.iloc[i + 5] / c.iloc[i] - 1, "fwd20": c.iloc[i + 20] / c.iloc[i] - 1,
            "mdd20": lo.iloc[i + 1: i + 21].min() / c.iloc[i] - 1,
        })
    df = pd.DataFrame(rows)
    df.to_csv(HIST / "regime_daily.csv", index=False)
    return analyse(df)


def summarize(g):
    pb, nb = g.pdh_break, g.pdl_break
    return {
        "n": int(len(g)),
        "next_up": round(g.next_up.mean() * 100, 1),
        "next_ret_bp": round(g.next_ret.mean() * 1e4, 1),
        "range_atr": round(g.next_range_atr.mean(), 2),
        "pdh_hold": round(g.pdh_hold[pb].mean() * 100, 1) if pb.sum() else None,
        "pdl_hold": round(g.pdl_hold[nb].mean() * 100, 1) if nb.sum() else None,
        "fwd5": round(g.fwd5.mean() * 100, 2), "fwd20": round(g.fwd20.mean() * 100, 2),
        "fwd20_up": round((g.fwd20 > 0).mean() * 100, 1),
        "mdd20": round(g.mdd20.mean() * 100, 2),
    }


def analyse(df):
    out = {"all": summarize(df), "period": [str(df.date.min().date()), str(df.date.max().date())]}
    out["by_risk"] = {k: summarize(g) for k, g in df.groupby("risk")}
    out["by_ftd"] = {k: summarize(g) for k, g in df.groupby("ftd")}
    df["top_b"] = pd.cut(df.top, [-1, 20, 40, 60, 101], labels=["Low", "Normal", "Elevated", "High"])
    out["by_top"] = {str(k): summarize(g) for k, g in df.groupby("top_b", observed=True)}
    # significance of the headline comparisons vs the all-days base rate
    base = df.next_up.mean()
    for grp in ("by_risk", "by_ftd", "by_top"):
        for k, s in out[grp].items():
            s["p_next_up"] = round(pval(round(s["next_up"] / 100 * s["n"]), s["n"], base), 3)
    # out-of-sample check: split halves
    half = df.date.iloc[len(df) // 2]
    out["halves"] = {
        "first": {k: summarize(g) for k, g in df[df.date < half].groupby("risk")},
        "second": {k: summarize(g) for k, g in df[df.date >= half].groupby("risk")},
        "split": str(half.date()),
    }
    (HIST / "regime_results.json").write_text(json.dumps(out, indent=1, default=str))
    report(out)
    return out


def report(o):
    L = [f"# Market regime test (SPY daily, {o['period'][0]} to {o['period'][1]})", "",
         "Regime is computed from data up to each day's close; outcomes are the following sessions.", "",
         "| group | days | next day up % | next-day range (x ATR) | PDH break holds % | PDL break holds % | avg 20-day % | 20-day up % | avg 20-day worst dip % |",
         "|---|---|---|---|---|---|---|---|---|"]
    def row(name, s):
        L.append(f"| {name} | {s['n']} | {s['next_up']} | {s['range_atr']} | {s['pdh_hold']} | {s['pdl_hold']} | "
                 f"{s['fwd20']} | {s['fwd20_up']} | {s['mdd20']} |")
    row("ALL DAYS", o["all"])
    for grp, title in (("by_risk", "Distribution risk"), ("by_ftd", "Rally state"), ("by_top", "Top-risk score")):
        for k, s in o[grp].items():
            row(f"{title}: {k}", s)
    L += ["", f"Halves split at {o['halves']['split']}:", ""]
    for h in ("first", "second"):
        for k, s in o["halves"][h].items():
            L.append(f"- {h} half, {k}: n={s['n']}, next up {s['next_up']}%, range {s['range_atr']}x ATR, "
                     f"PDH hold {s['pdh_hold']}%, PDL hold {s['pdl_hold']}%, 20d {s['fwd20']}%")
    (HIST / "regime_report.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
