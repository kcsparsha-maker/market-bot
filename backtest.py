#!/usr/bin/env python
"""
Walk-forward backtest of the bot's 9:30 calls. No peeking:

  for each session, in date order:
    1. PREDICT  - build the call from data cut off before 9:30 that morning
                  (daily bars before the session, futures bars that closed by 9:00,
                  macro closes from the prior day). Written to predictions.csv.
    2. REVEAL   - only now read that day's open/close and 11:30 price.
    3. LEARN    - the learning models update on that one result, then move on.

  python backtest.py            run everything and print the report
  python backtest.py --fresh    re-download data first
"""
from __future__ import annotations

import argparse
import json
import math
import pickle
import time
from datetime import date, datetime, time as dtime, timedelta

import numpy as np
import pandas as pd

import bot
from confluences import ET, GROUP, NAMES, WEIGHTS, Learner, atr14, compute, fixed_score

OUT = bot.HISTORY
CACHE = OUT / "bt_cache.pkl"
VARIANTS = {
    "A_bot_now": ("Bot as it is now (no ICT)", ("base",)),
    "B_bot_plus_ict": ("Bot + ICT", ("base", "ict")),
    "C_ict_only": ("ICT only", ("ict",)),
    "D_everything": ("Bot + ICT + RSI(2)", ("base", "ict", "extra")),
}
THR = 18  # same "confident call" threshold the live bot uses


# ------------------------------------------------------------------ data
def load(fresh: bool = False) -> dict:
    if CACHE.exists() and not fresh and time.time() - CACHE.stat().st_mtime < 6 * 3600:
        return pickle.loads(CACHE.read_bytes())
    print("Downloading history...")
    d = {
        "spy_d": bot.hist("SPY", "5y", "1d"),
        "spy_h": bot.hist("SPY", "730d", "1h", prepost=True),
        "spy_5": bot.hist("SPY", "60d", "5m", prepost=True),
        "es_h": bot.hist("ES=F", "730d", "1h"),
        "nq_h": bot.hist("NQ=F", "730d", "1h"),
        "vix": bot.hist("^VIX", "5y", "1d"),
        "dxy": bot.hist("DX-Y.NYB", "5y", "1d"),
        "tnx": bot.hist("^TNX", "5y", "1d"),
        "jpy": bot.hist("USDJPY=X", "5y", "1d"),
    }
    CACHE.write_bytes(pickle.dumps(d))
    return d


def prior_chg(df: pd.DataFrame, session: date):
    r = df[df.index.date < session]
    if len(r) < 2:
        return 0.0, None
    return float(r["Close"].iloc[-1] / r["Close"].iloc[-2] - 1), float(r["Close"].iloc[-1])


# ------------------------------------------------------------------ step 1: predict (pre-9:30 data only)
def snapshot(D: dict, s: date) -> dict:
    """Everything the bot is allowed to know at 9:30 on session s. Nothing later."""
    daily = D["spy_d"][D["spy_d"].index.date < s]
    pd_date = daily.index[-1].date()
    fut_cut = datetime.combine(s, dtime(8, 30), ET)          # hourly bars that finished by 9:00
    lo = fut_cut - timedelta(days=10)
    es = D["es_h"][(D["es_h"].index < fut_cut) & (D["es_h"].index >= lo)]
    nq = D["nq_h"][(D["nq_h"].index < fut_cut) & (D["nq_h"].index >= lo)]
    es_settle = es[es.index < datetime.combine(pd_date, dtime(16, 0), ET)]
    fchg = float(es["Close"].iloc[-1] / es_settle["Close"].iloc[-1] - 1) if len(es) and len(es_settle) else 0.0
    vchg, vlvl = prior_chg(D["vix"], s)
    return {
        "daily": daily, "es": es, "nq": nq,
        "open": float(D["spy_d"].loc[D["spy_d"].index.date == s, "Open"].iloc[0]),  # the 9:30 print itself
        "mac": {"fchg": fchg, "vix_chg": vchg, "vix_lvl": vlvl or 18.0, "dxy": prior_chg(D["dxy"], s)[0],
                "tnx": prior_chg(D["tnx"], s)[0], "jpy": prior_chg(D["jpy"], s)[0]},
    }


def predict(snap: dict, s: date, learners: dict) -> dict:
    out = compute("SPY", s, snap["daily"], snap["open"], snap["es"], snap["nq"], snap["mac"])
    f = out["feats"]
    row = {"session": s.isoformat(), "open": snap["open"], **{f"f_{k}": v for k, v in f.items()}}
    for key, (_, groups) in VARIANTS.items():
        row[key] = fixed_score(f, groups)
    for key, m in learners.items():
        row[key] = m.score(f)
    return row


# ------------------------------------------------------------------ step 2: reveal
def reveal(D: dict, s: date) -> dict:
    day = D["spy_d"][D["spy_d"].index.date == s].iloc[0]
    h = D["spy_h"]
    am = h[(h.index == datetime.combine(s, dtime(10, 30), ET))]
    o, c = float(day["Open"]), float(day["Close"])
    return {"close": c, "ret_close": c / o - 1,
            "ret_am": float(am["Close"].iloc[0]) / o - 1 if len(am) else np.nan}


# ------------------------------------------------------------------ level test (5-minute data)
def zones_for(D: dict, s: date, ict: bool):
    daily = D["spy_d"][D["spy_d"].index.date < s]
    pdr = daily.iloc[-1]
    pdh, pdl, pdc = float(pdr["High"]), float(pdr["Low"]), float(pdr["Close"])
    atr = atr14(daily)
    ref = float(D["spy_d"].loc[D["spy_d"].index.date == s, "Open"].iloc[0])
    cut = datetime.combine(s, dtime(9, 30), ET)
    m5 = D["spy_5"][D["spy_5"].index < cut]
    t = m5.index.time
    rth = m5[(t >= dtime(9, 30)) & (t < dtime(16, 0))]
    pdate = daily.index[-1].date()
    prth = rth[rth.index.date == pdate]
    if prth.empty:
        return None
    L = [(pdh, "PDH", 3), (pdl, "PDL", 3), (pdc, "PDC", 2)]
    if prth["Volume"].sum() > 0:
        tp = (prth["High"] + prth["Low"] + prth["Close"]) / 3
        L.append((float((tp * prth["Volume"]).sum() / prth["Volume"].sum()), "pVWAP", 2))
    eth = m5[m5.index >= datetime.combine(pdate, dtime(16, 0), ET)]
    if len(eth):
        L += [(float(eth["High"].max()), "ON-High", 2), (float(eth["Low"].min()), "ON-Low", 2)]
    last5 = sorted(set(rth.index.date))[-5:]
    vp = bot.volume_profile(rth[np.isin(rth.index.date, last5)], max(0.01, round(atr / 25, 2)))
    if vp:
        L += [(vp[0], "5d-POC", 3), (vp[1], "VAH", 2), (vp[2], "VAL", 2)]
    P, rng = (pdh + pdl + pdc) / 3, pdh - pdl
    L += [(P, "Pivot", 2), (2 * P - pdl, "R1", 1), (2 * P - pdh, "S1", 1), (P + rng, "R2", 1), (P - rng, "S2", 1),
          (pdc + rng * 1.1 / 4, "Cam-H3", 1), (pdc - rng * 1.1 / 4, "Cam-L3", 1),
          (pdc + rng * 1.1 / 2, "Cam-H4", 2), (pdc - rng * 1.1 / 2, "Cam-L4", 2)]
    l5 = daily.iloc[-5:]
    L += [(float(l5["High"].max()), "5d-High", 2), (float(l5["Low"].min()), "5d-Low", 2)]
    for k in (20, 50, 200):
        L.append((float(daily["Close"].rolling(k).mean().iloc[-1]), f"SMA{k}", 2 if k != 20 else 1))
    step = 10 if ref > 500 else 5
    base = math.floor(ref / step) * step
    L += [(base + m * step, "Round", 1) for m in (-1, 0, 1, 2)]
    em = 0.8 * atr
    L += [(pdc + em, "EM-High", 2), (pdc - em, "EM-Low", 2)]
    if ict:
        snap = snapshot(D, s)
        L += compute("SPY", s, snap["daily"], ref, snap["es"], snap["nq"], snap["mac"])["levels"]
    zones = [z for z in bot.cluster(L, 0.08 * atr) if abs(z.price - ref) <= 2.5 * atr]
    near = 0.05 * atr
    above = sorted([z for z in zones if z.price > ref + near], key=lambda z: z.price)
    below = sorted([z for z in zones if z.price < ref - near], key=lambda z: -z.price)

    def pick(lst):
        for z in lst[:4]:
            if z.strength >= 4:
                return z
        return lst[0] if lst else None
    bull, bear = pick(above), pick(below)
    if not bull or not bear:
        return None
    bt = [z for z in above if z.price > bull.price + near]
    st = [z for z in below if z.price < bear.price - near]
    return {"ref": ref, "atr": atr, "bull": bull.price, "bear": bear.price,
            "bull_t1": bt[0].price if bt else bull.price + em / 2,
            "bear_t1": st[0].price if st else bear.price - em / 2}


def grade_level(bars: pd.DataFrame, trig: float, t1: float, buf: float, side: int, confirm: int = 2) -> str:
    """'none' (never broke and held), 'win' (hit target first), 'fake' (closed back through), 'stall'."""
    streak, conf_i = 0, None
    C = bars["Close"].values
    H, Lo = bars["High"].values, bars["Low"].values
    for i in range(len(bars)):
        beyond = C[i] > trig + buf if side > 0 else C[i] < trig - buf
        streak = streak + 1 if beyond else 0
        if streak >= confirm:
            conf_i = i
            break
    if conf_i is None:
        return "none"
    for j in range(conf_i, len(bars)):
        if (side > 0 and H[j] >= t1) or (side < 0 and Lo[j] <= t1):
            return "win"
        if (side > 0 and C[j] < trig - buf) or (side < 0 and C[j] > trig + buf):
            return "fake"
    return "stall"


# ------------------------------------------------------------------ stats
def binom_p(k: int, n: int, p: float = 0.5) -> float:
    if n == 0:
        return 1.0
    pk = [math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(n + 1)]
    obs = pk[k]
    return min(1.0, sum(x for x in pk if x <= obs + 1e-12))


def evaluate(df: pd.DataFrame, col: str, ret: str = "ret_close") -> dict:
    d = df[df[ret].notna() & (df[ret] != 0)]
    every = d[d[col] != 0]
    hit_e = int((np.sign(every[col]) == np.sign(every[ret])).sum())
    calls = d[d[col].abs() >= THR]
    hit_c = int((np.sign(calls[col]) == np.sign(calls[ret])).sum())
    pnl = (np.sign(calls[col]) * calls[ret]).sum() * 100
    return {"every_n": len(every), "every_acc": hit_e / len(every) if len(every) else np.nan,
            "every_p": binom_p(hit_e, len(every)),
            "calls_n": len(calls), "coverage": len(calls) / len(d) if len(d) else 0,
            "calls_acc": hit_c / len(calls) if len(calls) else np.nan, "calls_p": binom_p(hit_c, len(calls)),
            "calls_pnl_pct": pnl,
            "avg_bp": (np.sign(calls[col]) * calls[ret]).mean() * 1e4 if len(calls) else np.nan}


def pctf(x):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x * 100:.1f}%"


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fresh", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    D = load(a.fresh)
    es_start = D["es_h"].index[0].date() + timedelta(days=5)
    sessions = [d for d in sorted(set(D["spy_d"].index.date)) if d >= es_start and d <= D["es_h"].index[-1].date()]
    sessions = [d for d in sessions if (D["es_h"].index.date == d).any()]
    print(f"Testing {len(sessions)} sessions: {sessions[0]} -> {sessions[-1]}")

    learners = {
        "L_bot_learning": Learner([k for k in WEIGHTS if GROUP[k] == "base"]),
        "L_all_learning": Learner(list(WEIGHTS)),
    }
    pred_path = OUT / "bt_predictions.csv"
    rows = []
    with open(pred_path, "w", encoding="utf-8") as fh:
        header_written = False
        for i, s in enumerate(sessions):
            try:
                row = predict(snapshot(D, s), s, learners)      # 1. locked before 9:30
            except Exception as e:
                print(f"  skip {s}: {e}")
                continue
            if not header_written:
                fh.write(",".join(row) + "\n")
                header_written = True
            fh.write(",".join(str(row[k]) for k in row) + "\n")
            fh.flush()
            res = reveal(D, s)                                  # 2. only now look at the result
            for m in learners.values():                         # 3. learn from it
                m.update({k[2:]: v for k, v in row.items() if k.startswith("f_")}, res["ret_close"] > 0)
            rows.append({**row, **res})
            if (i + 1) % 100 == 0:
                print(f"  {i + 1} sessions done")
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "bt_results.csv", index=False)
    learners["L_all_learning"].save(OUT / "learned_weights.json")

    cols = list(VARIANTS) + list(learners)
    labels = {**{k: v[0] for k, v in VARIANTS.items()},
              "L_bot_learning": "Bot, learning as it goes", "L_all_learning": "Bot + ICT + RSI(2), learning as it goes"}
    base_up = (df["ret_close"] > 0).mean()
    R = {"sessions": len(df), "from": sessions[0].isoformat(), "to": sessions[-1].isoformat(),
         "always_long": base_up, "variants": {}, "confluences": {}, "halves": {}, "levels": {}}
    for c in cols:
        R["variants"][c] = {"label": labels[c], "close": evaluate(df, c), "am": evaluate(df, c, "ret_am")}
        half = len(df) // 2
        R["halves"][c] = [evaluate(df.iloc[:half], c)["every_acc"], evaluate(df.iloc[half:], c)["every_acc"]]
    for k in WEIGHTS:
        col = f"f_{k}"
        d = df[(df[col] != 0) & (df["ret_close"] != 0)]
        hit = int((np.sign(d[col]) == np.sign(d["ret_close"])).sum())
        dam = df[(df[col] != 0) & df["ret_am"].notna() & (df["ret_am"] != 0)]
        hit_am = int((np.sign(dam[col]) == np.sign(dam["ret_am"])).sum())
        R["confluences"][k] = {"name": NAMES[k], "group": GROUP[k], "n": len(d),
                               "acc": hit / len(d) if len(d) else np.nan, "p": binom_p(hit, len(d)),
                               "acc_am": hit_am / len(dam) if len(dam) else np.nan,
                               "learned_w": learners["L_all_learning"].w[k], "start_w": learners["L_all_learning"].prior[k]}

    # ---- level test on the sessions that have 5-minute data
    lv_days = sorted(set(D["spy_5"].index.date))[6:]
    lv_days = [d for d in lv_days if d in set(sessions) or d in set(D["spy_d"].index.date)]
    import random
    random.seed(7)
    ctrl = {"win": 0, "fake": 0, "stall": 0, "none": 0}
    for ict in (False, True):
        tally = {"win": 0, "fake": 0, "stall": 0, "none": 0}
        detail = []
        for s in lv_days:
            try:
                z = zones_for(D, s, ict)                         # locked from pre-9:30 data
            except Exception:
                z = None
            if not z:
                continue
            bars = D["spy_5"][(D["spy_5"].index.date == s)]
            bars = bars[(bars.index.time >= dtime(9, 30)) & (bars.index.time < dtime(16, 0))]
            if bars.empty:
                continue
            buf = 0.03 * z["atr"]
            for side, trig, t1 in ((1, z["bull"], z["bull_t1"]), (-1, z["bear"], z["bear_t1"])):
                g = grade_level(bars, trig, t1, buf, side)
                tally[g] += 1
                if not ict:  # control: random levels at similar distances from the open
                    for _ in range(20):
                        rt = z["ref"] + side * abs(trig - z["ref"]) * random.uniform(0.5, 1.5)
                        ctrl[grade_level(bars, rt, rt + side * abs(t1 - trig) * random.uniform(0.8, 1.2), buf, side)] += 1
                detail.append((s.isoformat(), "up" if side > 0 else "down", round(trig, 2), round(t1, 2), g))
        broke = tally["win"] + tally["fake"] + tally["stall"]
        R["levels"]["with_ict" if ict else "without_ict"] = {
            "days": len({d[0] for d in detail}), "triggers": len(detail), "broke_and_held": broke, **tally,
            "win_rate": tally["win"] / broke if broke else np.nan,
            "fake_rate": tally["fake"] / broke if broke else np.nan}
        pd.DataFrame(detail, columns=["session", "side", "trigger", "target", "result"]).to_csv(
            OUT / f"bt_levels_{'ict' if ict else 'base'}.csv", index=False)

    cb = ctrl["win"] + ctrl["fake"] + ctrl["stall"]
    R["levels"]["random_control"] = {"days": R["levels"]["without_ict"]["days"], "triggers": 0, "broke_and_held": cb,
                                     **ctrl, "win_rate": ctrl["win"] / cb if cb else np.nan,
                                     "fake_rate": ctrl["fake"] / cb if cb else np.nan}
    # calibration: what the learner's probability actually turned into (linear fit, slope kept >= 0)
    praw = df["L_all_learning"] / 200 + 0.5
    slope, icpt = np.polyfit(praw, (df["ret_close"] > 0).astype(float), 1)
    slope = max(0.0, float(slope))
    R["calibration"] = {"slope": slope, "intercept": float((df["ret_close"] > 0).mean() - slope * praw.mean())}
    R["seconds"] = time.time() - t0
    (OUT / "backtest_results.json").write_text(json.dumps(bot.jclean(R), indent=1), encoding="utf-8")
    report(R)


def report(R: dict):
    L = [f"# Backtest: {R['sessions']} market opens ({R['from']} to {R['to']})", "",
         f"Baseline: SPY closed above its open on {pctf(R['always_long'])} of days (\"always bet up\").", "",
         "## Direction calls (open -> close)", "",
         "| Version | Every-day accuracy | Confident calls | Confident accuracy | Profit if followed* | Chance it's luck |",
         "|:--|--:|--:|--:|--:|--:|"]
    for c, v in R["variants"].items():
        e = v["close"]
        L.append(f"| {v['label']} | {pctf(e['every_acc'])} ({e['every_n']}) | {e['calls_n']} ({pctf(e['coverage'])} of days) | "
                 f"{pctf(e['calls_acc'])} | {e['calls_pnl_pct']:+.1f}% | {e['calls_p'] * 100:.0f}% |")
    L += ["", "_*Sum of open-to-close % moves on confident calls, no costs. 'Chance it's luck' = binomial p-value vs a coin flip._", "",
          "## Morning session (open -> 11:30)", "", "| Version | Every-day | Confident accuracy |", "|:--|--:|--:|"]
    for c, v in R["variants"].items():
        e = v["am"]
        L.append(f"| {v['label']} | {pctf(e['every_acc'])} | {pctf(e['calls_acc'])} ({e['calls_n']}) |")
    L += ["", "## Stability (every-day accuracy, first half vs second half)", "", "| Version | 1st half | 2nd half |", "|:--|--:|--:|"]
    for c, (h1, h2) in R["halves"].items():
        L.append(f"| {R['variants'][c]['label']} | {pctf(h1)} | {pctf(h2)} |")
    L += ["", "## Each confluence on its own", "", "| Confluence | Days it fired | Right (close) | Right (AM) | Luck? | Start weight -> learned |",
          "|:--|--:|--:|--:|--:|--:|"]
    for k, v in sorted(R["confluences"].items(), key=lambda kv: -(kv[1]["acc"] or 0)):
        L.append(f"| {v['name']} | {v['n']} | {pctf(v['acc'])} | {pctf(v['acc_am'])} | {v['p'] * 100:.0f}% | "
                 f"{v['start_w']:+.2f} -> {v['learned_w']:+.2f} |")
    L += ["", "## Level calls: \"breaks and holds 10 min, then continues to target\"", "",
          "| Levels | Days | Breaks that held 10 min | Reached target | Fake-out (closed back) | Stalled |", "|:--|--:|--:|--:|--:|--:|"]
    for k, v in R["levels"].items():
        name = {"with_ict": "With ICT levels", "without_ict": "Without ICT levels",
                "random_control": "Random levels (control)"}[k]
        L.append(f"| {name} | {v['days']} | {v['broke_and_held']} | "
                 f"{pctf(v['win_rate'])} ({v['win']}) | {pctf(v['fake_rate'])} ({v['fake']}) | {v['stall']} |")
    L += ["", f"_Ran in {R['seconds']:.0f} s._"]
    md = "\n".join(L)
    (OUT / "backtest_report.md").write_text(md, encoding="utf-8")
    bot.console.print(bot.Markdown(md))


if __name__ == "__main__":
    main()
