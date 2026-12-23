#!/usr/bin/env python
"""
1000-day walk-forward test on S&P 500 index data (Dukascopy 5-minute bars, which SPY tracks).

Every session, strictly in order:
  1. PREDICT  with data that ended before 9:25 ET: direction call (or UNSURE) + ICT level plan
  2. LOCK     the call into predictions_long.csv
  3. REVEAL   that day's 9:30-16:00 bars, grade the call and the level plan
  4. LEARN    the learning models update on that single day, then move to the next

Run fetch_history.py first.  python backtest_long.py [--days 1000]
"""
from __future__ import annotations

import argparse
import json
import math
import pickle
import random
import time
from datetime import date, datetime, time as dtime, timedelta

import numpy as np
import pandas as pd

import bot
from confluences import (ET, FOMC, GROUP, NAMES, WEIGHTS, Learner, atr14, compute, fixed_score, ict_plan,
                         news_fx)

LONG = bot.HISTORY / "long"
OUT = bot.HISTORY
COVER = 0.40          # aim: confident on ~2 of 5 days (fixed in advance, not tuned on results)
CONFIRM = 2           # 5-min closes beyond the level = "it held"
BUF_ATR = 0.03

FIXED = {
    "A": ("Bot as it was (no ICT, no news)", ("base",)),
    "C": ("ICT only", ("ict",)),
    "D": ("Bot + ICT + RSI(2)", ("base", "ict", "extra")),
    "E": ("Bot + ICT + RSI(2) + news/forex", ("base", "ict", "extra", "news")),
}
LEARN = {
    "LD": ("Best previous model (learning, no news)", [k for k in WEIGHTS if GROUP[k] != "news"]),
    "LE": ("Best model + news/forex (learning)", list(WEIGHTS)),
}


def load():
    D = {k: pd.read_pickle(LONG / f"{k}_5m.pkl") for k in ("SPX", "NDX", "EURUSD", "USDJPY")}
    cache = pickle.loads((OUT / "bt_cache.pkl").read_bytes())
    for k in ("vix", "dxy", "tnx", "jpy"):
        D[k] = cache[k]
    s = D["SPX"]
    t = s.index.time
    rth = s[(t >= dtime(9, 30)) & (t < dtime(16, 0))]
    g = rth.groupby(rth.index.date)
    daily = pd.DataFrame({"Open": g["Open"].first(), "High": g["High"].max(), "Low": g["Low"].min(),
                          "Close": g["Close"].last(), "Volume": g["Volume"].sum(), "n": g.size()})
    daily = daily[daily["n"] >= 70]
    daily.index = pd.DatetimeIndex([datetime.combine(d, dtime(0, 0), ET) for d in daily.index])
    D["daily"] = daily
    for k in ("SPX", "NDX"):
        D[k + "_h"] = D[k].resample("1h", label="left", closed="left").agg(
            {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
    D["rth"] = rth
    return D


def prior_chg(df, s):
    r = df[df.index.date < s]
    return (float(r["Close"].iloc[-1] / r["Close"].iloc[-2] - 1), float(r["Close"].iloc[-1])) if len(r) > 1 else (0.0, 18.0)


# ---------------------------------------------------------------- 1. predict (pre-9:25 data only)
def predict(D, s: date):
    cut = datetime.combine(s, dtime(9, 25), ET)
    daily = D["daily"][D["daily"].index.date < s]
    ref = float(D["daily"].loc[D["daily"].index.date == s, "Open"].iloc[0])   # the 9:30 print
    lo = cut - timedelta(days=12)
    es = D["SPX_h"][(D["SPX_h"].index >= lo) & (D["SPX_h"].index < cut - timedelta(minutes=55))]
    nq = D["NDX_h"][(D["NDX_h"].index >= lo) & (D["NDX_h"].index < cut - timedelta(minutes=55))]
    m5lo = cut - timedelta(days=32)
    spx5 = D["SPX"][(D["SPX"].index >= m5lo) & (D["SPX"].index < cut)]
    eur5 = D["EURUSD"][(D["EURUSD"].index >= m5lo) & (D["EURUSD"].index < cut)]
    jpy5 = D["USDJPY"][(D["USDJPY"].index >= m5lo) & (D["USDJPY"].index < cut)]
    pdate = daily.index[-1].date()
    p_close_t = datetime.combine(pdate, dtime(16, 0), ET)
    settle = spx5[spx5.index < p_close_t]
    fchg = float(spx5["Close"].iloc[-1] / settle["Close"].iloc[-1] - 1) if len(settle) else 0.0
    vchg, vlvl = prior_chg(D["vix"], s)
    mac = {"fchg": fchg, "vix_chg": vchg, "vix_lvl": vlvl, "dxy": prior_chg(D["dxy"], s)[0],
           "tnx": prior_chg(D["tnx"], s)[0], "jpy": prior_chg(D["jpy"], s)[0]}
    out = compute("SPY", s, daily, ref, es, nq, mac)
    nf = news_fx(s, spx5, eur5, jpy5, cut)
    feats = {**out["feats"], **nf["feats"]}
    atr = atr14(daily)
    pr = daily.iloc[-1]
    on = spx5[spx5.index >= p_close_t]
    l5 = daily.iloc[-5:]
    levels = out["levels"] + [(float(pr["High"]), "PDH", 3), (float(pr["Low"]), "PDL", 3),
                              (float(l5["High"].max()), "5d-High", 2), (float(l5["Low"].min()), "5d-Low", 2)]
    if len(on):
        levels += [(float(on["High"].max()), "ON-High", 2), (float(on["Low"].min()), "ON-Low", 2)]
    return {"feats": feats, "ref": ref, "atr": atr, "plan": ict_plan(ref, atr, levels),
            "fomc": nf["fomc"], "shock": nf["shock"], "levels": levels}


# ---------------------------------------------------------------- 3. reveal / grade
def trade(bars: pd.DataFrame, trig: float, tgt: float, buf: float, side: int):
    """Wait for CONFIRM closes beyond the trigger, enter at that close, exit at target, at a close back
    through the trigger (fake-out), or at 4 PM. Returns (result, % return, R multiple)."""
    C, H, L = bars["Close"].values, bars["High"].values, bars["Low"].values
    streak = 0
    for i in range(len(C)):
        streak = streak + 1 if ((C[i] > trig + buf) if side > 0 else (C[i] < trig - buf)) else 0
        if streak >= CONFIRM:
            entry = C[i]
            risk = abs(entry - (trig - side * buf))
            if (tgt - entry) * side <= 0:          # already past the target when confirmed
                return "win", 0.0, 0.0
            for j in range(i + 1, len(C)):
                if (side > 0 and H[j] >= tgt) or (side < 0 and L[j] <= tgt):
                    r = side * (tgt - entry)
                    return "win", r / entry * 100, r / risk if risk else 0
                if (side > 0 and C[j] < trig - buf) or (side < 0 and C[j] > trig + buf):
                    r = side * (C[j] - entry)
                    return "fake", r / entry * 100, r / risk if risk else 0
            r = side * (C[-1] - entry)
            return "stall", r / entry * 100, r / risk if risk else 0
    return "none", 0.0, 0.0


def reveal(D, s: date):
    bars = D["rth"][D["rth"].index.date == s]
    o, c = float(bars["Open"].iloc[0]), float(bars["Close"].iloc[-1])
    am = bars[bars.index < datetime.combine(s, dtime(11, 30), ET)]
    return bars, {"ret_close": c / o - 1, "ret_am": float(am["Close"].iloc[-1]) / o - 1}


# ---------------------------------------------------------------- run
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=1000)
    ap.add_argument("--analyse", action="store_true", help="re-run the summary on saved results")
    a = ap.parse_args()
    t0 = time.time()
    if a.analyse:
        return finish(pd.read_pickle(OUT / "bt_long_results.pkl"), t0)
    D = load()
    all_days = [d.date() for d in D["daily"].index]
    sessions = [d for d in all_days[210:] if (D["SPX_h"].index.date == d).any()][-a.days:]
    print(f"Testing {len(sessions)} sessions: {sessions[0]} -> {sessions[-1]}", flush=True)

    learners = {k: Learner(keys) for k, (_, keys) in LEARN.items()}
    past_conf = {k: [] for k in list(FIXED) + list(LEARN)}
    random.seed(11)
    rows = []
    fh = open(OUT / "predictions_long.csv", "w", encoding="utf-8")
    fh.write("session,model,score,call\n")
    for i, s in enumerate(sessions):
        try:
            P = predict(D, s)                                     # 1. predict
        except Exception as e:
            print("  skip", s, e)
            continue
        f = P["feats"]
        row = {"session": s, "fomc": P["fomc"], "shock": P["shock"], "atr": P["atr"], "ref": P["ref"],
               **{f"f_{k}": v for k, v in f.items()}}
        for k, (_, groups) in FIXED.items():
            row[k] = fixed_score(f, groups)
        for k, m in learners.items():
            row[k] = m.score(f)
        for k in past_conf:                                        # confident or unsure, using past days only
            hist_c = past_conf[k][-250:]
            thr = np.quantile(hist_c, 1 - COVER) if len(hist_c) >= 20 else float("inf")
            conf = abs(row[k])
            row[f"{k}_call"] = (0 if (P["fomc"] or conf < thr or conf == 0) else int(np.sign(row[k])))
            past_conf[k].append(conf)
            fh.write(f"{s},{k},{row[k]:.3f},{row[f'{k}_call']}\n")  # 2. lock
        fh.flush()

        bars, res = reveal(D, s)                                   # 3. reveal
        row.update(res)
        buf = BUF_ATR * P["atr"]
        plan = P["plan"] or {}
        for side_name, sgn in (("up", 1), ("down", -1)):
            p = plan.get(side_name)
            if p:
                r, pct, R = trade(bars, p["trigger"], p["target"], buf, sgn)
                row[f"{side_name}_res"], row[f"{side_name}_pct"], row[f"{side_name}_R"] = r, pct, R
                row[f"{side_name}_trig"], row[f"{side_name}_tgt"] = p["trigger"], p["target"]
                # control: random level at a similar distance, same target distance
                dist = abs(p["trigger"] - P["ref"]) * random.uniform(0.5, 1.5)
                run = abs(p["target"] - p["trigger"]) * random.uniform(0.8, 1.2)
                rt = P["ref"] + sgn * dist
                rr, rpct, rR = trade(bars, rt, rt + sgn * run, buf, sgn)
                row[f"{side_name}_rand_res"], row[f"{side_name}_rand_pct"], row[f"{side_name}_rand_R"] = rr, rpct, rR
        rows.append(row)
        for m in learners.values():                                 # 4. learn
            m.update(f, res["ret_close"] > 0)
        if (i + 1) % 200 == 0:
            print(f"  {i + 1} sessions", flush=True)
    fh.close()
    df = pd.DataFrame(rows)
    df.to_pickle(OUT / "bt_long_results.pkl")
    learners["LE"].save(OUT / "learned_weights.json")
    finish(df, t0)


def finish(df: pd.DataFrame, t0: float):
    R = analyse(df)
    praw = df["LE"] / 200 + 0.5
    slope, _ = np.polyfit(praw, (df["ret_close"] > 0).astype(float), 1)
    slope = max(0.0, float(slope))
    R["calibration"] = {"slope": slope, "intercept": float((df["ret_close"] > 0).mean() - slope * praw.mean())}
    hist_c = np.abs(df["LE"].values[-250:])
    R["live_threshold"] = float(np.quantile(hist_c, 1 - COVER))
    R["seconds"] = time.time() - t0
    (OUT / "backtest_long_results.json").write_text(json.dumps(bot.jclean(R), indent=1), encoding="utf-8")
    report(R)


def idea_stats(d: pd.DataFrame, prefix_fn) -> dict:
    res = [prefix_fn(r) for _, r in d.iterrows()]
    res = [x for x in res if x and isinstance(x[0], str) and x[0] != "none" and x[1] is not None]
    n = len(res)
    wins = sum(1 for x in res if x[0] == "win")
    fakes = sum(1 for x in res if x[0] == "fake")
    pcts = [x[1] for x in res]
    Rs = [x[2] for x in res]
    return {"n": n, "win": wins / n if n else np.nan, "fake": fakes / n if n else np.nan,
            "avg_pct": float(np.mean(pcts)) if n else np.nan, "total_pct": float(np.sum(pcts)) if n else 0.0,
            "avg_R": float(np.mean(Rs)) if n else np.nan,
            "pf": (sum(p for p in pcts if p > 0) / -sum(p for p in pcts if p < 0)) if any(p < 0 for p in pcts) else np.nan}


def get(r, key):
    v = r.get(key)
    return None if v is None or (isinstance(v, float) and math.isnan(v)) else v


def analyse(df: pd.DataFrame) -> dict:
    R = {"sessions": len(df), "from": str(df["session"].iloc[0]), "to": str(df["session"].iloc[-1]),
         "always_up": float((df["ret_close"] > 0).mean()), "models": {}, "confluences": {}, "years": {}}
    weeks = len(df) / 5
    for k in list(FIXED) + list(LEARN):
        label = (FIXED.get(k) or LEARN.get(k))[0]
        c = df[df[f"{k}_call"] != 0]
        u = df[df[f"{k}_call"] == 0]
        hit = (np.sign(c[f"{k}_call"]) == np.sign(c["ret_close"]))
        hit_am = (np.sign(c[f"{k}_call"]) == np.sign(c["ret_am"]))
        u_hit = (np.sign(u[k]) == np.sign(u["ret_close"]))[u[k] != 0]
        n, kk = len(c), int(hit.sum())
        # the ICT level idea in the called direction
        with_bias = idea_stats(c, lambda r: (get(r, "up_res"), get(r, "up_pct"), get(r, "up_R")) if r[f"{k}_call"] > 0
                               else (get(r, "down_res"), get(r, "down_pct"), get(r, "down_R")))
        against = idea_stats(c, lambda r: (get(r, "down_res"), get(r, "down_pct"), get(r, "down_R")) if r[f"{k}_call"] > 0
                             else (get(r, "up_res"), get(r, "up_pct"), get(r, "up_R")))
        R["models"][k] = {
            "label": label, "confident_days": n, "per_week": n / weeks, "coverage": n / len(df),
            "acc": kk / n if n else np.nan, "p": bot_binom(kk, n), "acc_am": float(hit_am.mean()) if n else np.nan,
            "unsure_acc": float(u_hit.mean()) if len(u_hit) else np.nan,
            "pnl_open_close": float((np.sign(c[f"{k}_call"]) * c["ret_close"]).sum() * 100),
            "idea_with_bias": with_bias, "idea_against_bias": against,
        }
        yrs = {}
        for y, g in c.groupby(pd.to_datetime(c["session"]).dt.year):
            yrs[int(y)] = float((np.sign(g[f"{k}_call"]) == np.sign(g["ret_close"])).mean())
        R["years"][k] = yrs
    R["all_ideas"] = {
        "both_sides_every_day": idea_stats(pd.concat([
            df[["up_res", "up_pct", "up_R"]].set_axis(["res", "pct", "R"], axis=1),
            df[["down_res", "down_pct", "down_R"]].set_axis(["res", "pct", "R"], axis=1)]),
            lambda r: (get(r, "res"), get(r, "pct"), get(r, "R"))),
        "random_levels": idea_stats(pd.concat([
            df[["up_rand_res", "up_rand_pct", "up_rand_R"]].set_axis(["res", "pct", "R"], axis=1),
            df[["down_rand_res", "down_rand_pct", "down_rand_R"]].set_axis(["res", "pct", "R"], axis=1)]),
            lambda r: (get(r, "res"), get(r, "pct"), get(r, "R"))),
    }
    for k in WEIGHTS:
        col = f"f_{k}"
        d = df[(df[col] != 0) & (df["ret_close"] != 0)]
        h = int((np.sign(d[col]) == np.sign(d["ret_close"])).sum())
        R["confluences"][k] = {"name": NAMES[k], "group": GROUP[k], "n": len(d),
                               "acc": h / len(d) if len(d) else np.nan, "p": bot_binom(h, len(d))}
    return R


def bot_binom(k, n):
    if n == 0:
        return 1.0
    # normal approximation (two-sided) - fine for n > 30
    z = (k - n / 2) / math.sqrt(n / 4)
    return float(math.erfc(abs(z) / math.sqrt(2)))


def P(x, d=1):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x * 100:.{d}f}%"


def report(R):
    L = [f"# 1000-day walk-forward test: {R['sessions']} opens ({R['from']} to {R['to']})", "",
         f"S&P 500 closed above its 9:30 open on {P(R['always_up'])} of days.", "",
         "## Direction: confident days only (unsure on the rest)", "",
         "| Model | Confident days | Per week | Right (close) | Right (11:30) | Luck? | Unsure days' hit rate |",
         "|:--|--:|--:|--:|--:|--:|--:|"]
    for k, m in R["models"].items():
        L.append(f"| {m['label']} | {m['confident_days']} | {m['per_week']:.1f} | **{P(m['acc'])}** | {P(m['acc_am'])} | "
                 f"{m['p'] * 100:.0f}% | {P(m['unsure_acc'])} |")
    L += ["", "## ICT level idea on confident days", "",
          "_Idea = \"if it breaks [ICT level] in the called direction and holds 10 min, it continues to the next liquidity level.\" "
          "Entry on the 2nd 5-min close beyond, exit at target, on a close back through the level, or at 4 PM._", "",
          "| Model | Ideas triggered | Reached target | Fake-outs | Avg per idea | Total | Avg R | Profit factor |",
          "|:--|--:|--:|--:|--:|--:|--:|--:|"]
    for k, m in R["models"].items():
        w = m["idea_with_bias"]
        L.append(f"| {m['label']} | {w['n']} | {P(w['win'])} | {P(w['fake'])} | {w['avg_pct']:+.3f}% | "
                 f"{w['total_pct']:+.1f}% | {w['avg_R']:+.2f} | {w['pf']:.2f} |")
    L += ["", "**Same days, the level in the opposite direction (against the call):**", "",
          "| Model | Triggered | Reached target | Avg per idea | Total |", "|:--|--:|--:|--:|--:|"]
    for k, m in R["models"].items():
        w = m["idea_against_bias"]
        L.append(f"| {m['label']} | {w['n']} | {P(w['win'])} | {w['avg_pct']:+.3f}% | {w['total_pct']:+.1f}% |")
    a, r = R["all_ideas"]["both_sides_every_day"], R["all_ideas"]["random_levels"]
    L += ["", "**Baselines (every day, both directions):**", "",
          "| | Triggered | Reached target | Fake-outs | Avg per idea | Total | Profit factor |", "|:--|--:|--:|--:|--:|--:|--:|",
          f"| ICT levels, no direction filter | {a['n']} | {P(a['win'])} | {P(a['fake'])} | {a['avg_pct']:+.3f}% | {a['total_pct']:+.1f}% | {a['pf']:.2f} |",
          f"| Random levels (control) | {r['n']} | {P(r['win'])} | {P(r['fake'])} | {r['avg_pct']:+.3f}% | {r['total_pct']:+.1f}% | {r['pf']:.2f} |",
          "", "## Accuracy of confident calls by year", "", "| Model | " + " | ".join(str(y) for y in sorted(next(iter(R["years"].values())))) + " |",
          "|:--|" + "--:|" * len(next(iter(R["years"].values())))]
    for k, yrs in R["years"].items():
        L.append(f"| {R['models'][k]['label']} | " + " | ".join(P(yrs.get(y)) for y in sorted(yrs)) + " |")
    L += ["", "## Each confluence alone (1000 days)", "", "| Confluence | Days | Right | Luck? |", "|:--|--:|--:|--:|"]
    for k, v in sorted(R["confluences"].items(), key=lambda kv: -(kv[1]["acc"] if kv[1]["acc"] == kv[1]["acc"] else 0)):
        L.append(f"| {v['name']} | {v['n']} | {P(v['acc'])} | {v['p'] * 100:.0f}% |")
    L += ["", f"_Ran in {R['seconds']:.0f} s. Costs/slippage not included._"]
    md = "\n".join(L)
    (OUT / "backtest_long_report.md").write_text(md, encoding="utf-8")
    bot.console.print(bot.Markdown(md))


if __name__ == "__main__":
    main()
