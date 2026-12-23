"""
Tested setups + the live confidence gate.

Candidates (both found by looking at results, so each must earn "confident" on days that hadn't
happened yet when it was found). Outcome for both: tomorrow's 9:30 open vs today's 4:00 close.

  selloff   Selloff bounce (round 2): at today's close any of 3+ down closes | RSI(2) < 10 |
            down 2%+ today | VIX up 20%+ today.  SPY 2013-26: 63% up vs 55.5% normal; DIA confirmed.
  model_up  Model up-call (round 3): the fixed logistic model (weights fit on 1994-2013 only) says
            "up" with confidence above its train threshold. SPY 2013-26: 61% up vs 55.5% normal.

GATE (fixed 2026-12-12, before any live data). With 2 candidates the p-bar is split (Bonferroni):
  CONFIDENT  live fires >= 25 AND live up-rate > historical normal AND one-sided p < 0.05 / 2
  RETIRED    live fires >= 25 AND live up-rate <= historical normal
  CANDIDATE  otherwise
Every session is recorded at the close and graded at the next open (history/forward_signals.csv).
"""
from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
FWD = ROOT / "history" / "forward_signals.csv"
R2 = ROOT / "history" / "round2_results.json"
R3 = ROOT / "history" / "round3_results.json"
GATE_N = 25
CANDIDATES = ("selloff", "model_up")
GATE_P = 0.05 / len(CANDIDATES)
LIVE_START = "2026-12-11"   # first close recorded before its outcome (Monday's open) was known
COLS = ["date", "close", "on", "parts", "model_p", "on_model", "next_date", "next_open", "up"]


def _rsi2(c: pd.Series) -> pd.Series:
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=0.5, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=0.5, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def _model_p(spy: pd.DataFrame, vix: pd.Series) -> tuple[float | None, bool]:
    try:
        import backtest_round3 as R
        m = json.loads(R3.read_text())["A"]["y_on"]
        spy, vix = spy.copy(), vix.copy()
        spy.index = pd.to_datetime(spy.index.date)     # same plain dates as the backtest
        vix.index = pd.to_datetime(vix.index.date)
        f = R.frame(spy, vix, live=True)
        x = f[R.FEATS].iloc[[-1]]
        mu, sd = pd.Series(m["mu"]), pd.Series(m["sd"])
        z = ((x - mu[R.FEATS]) / sd[R.FEATS]).values
        w = np.array([m["weights"][k] for k in ["bias"] + R.FEATS])
        p = float(R.predict(w, z)[0])
        return p, bool(p > m["base_train"] and abs(p - m["base_train"]) >= m["threshold"])
    except Exception:
        return None, False


def at_close(spy: pd.DataFrame, vix: pd.Series) -> dict:
    """Which setups are on at the LAST row's close."""
    spy, vix = spy.copy(), vix.copy()
    spy.index = pd.to_datetime(spy.index.date)     # VIX and SPY stamps differ by an hour: match on dates
    vix.index = pd.to_datetime(vix.index.date)
    c = spy["Close"]
    down = (c < c.shift()).astype(int)
    streak = int(down.groupby((down == 0).cumsum()).cumsum().iloc[-1])
    r2 = float(_rsi2(c).iloc[-1])
    chg = float(c.iloc[-1] / c.iloc[-2] - 1)
    v = vix.reindex(spy.index).ffill()
    vchg = float(v.iloc[-1] / v.iloc[-2] - 1) if len(v) > 1 else 0.0
    parts = {"H3": streak >= 3, "H4": r2 < 10, "H6": chg <= -0.02, "H8": vchg >= 0.20}
    why = []
    if parts["H3"]:
        why.append(f"{streak} down days in a row")
    if parts["H4"]:
        why.append(f"very oversold short-term (RSI-2 at {r2:.0f})")
    if parts["H6"]:
        why.append(f"fell {abs(chg) * 100:.1f}% today")
    if parts["H8"]:
        why.append(f"VIX jumped {vchg * 100:.0f}% today")
    mp, mon = _model_p(spy, vix)
    on = any(parts.values())
    # Strength tiers from search_setups.py (searched on 1994-2013, scored on sealed 2013-2026)
    h, l = spy["High"], spy["Low"]
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr_prev = float(tr.rolling(14).mean().iloc[-2])
    above200 = len(c) >= 200 and float(c.iloc[-1]) > float(c.rolling(200).mean().iloc[-1])
    calm = atr_prev > 0 and float(h.iloc[-1] - l.iloc[-1]) / atr_prev <= 1.1
    vix_hi = float(v.iloc[-1]) > 19
    tier = None
    if on and above200 and (calm or vix_hi):
        tier = "STRONG"
    elif on and above200:
        tier = "GOOD"
    elif on:
        tier = "BASIC"
    return {"on": on, "parts": parts, "why": why, "close": float(c.iloc[-1]), "tier": tier,
            "above200": above200, "calm": calm, "vix_hi": vix_hi,
            "date": str(spy.index[-1].date()), "model_p": mp, "on_model": mon}


# SPY next-open-higher rate on the sealed 2013-2026 years (normal: 55.5%)
TIERS = {"BASIC": (63.3, 0.69, "a short selloff"),
         "GOOD": (66.6, 0.44, "a short selloff while SPY is still above its 200-day average"),
         "STRONG": (70.3, 0.30, "a selloff in an uptrend, on a calm-range day or with VIX above 19")}


def _load() -> pd.DataFrame:
    if not FWD.exists():
        return pd.DataFrame(columns=COLS)
    df = pd.read_csv(FWD, dtype=str).fillna("")
    for c in COLS:
        if c not in df:
            df[c] = ""
    return df[COLS]


def record(sig: dict) -> None:
    row = {"date": sig["date"], "close": str(round(sig["close"], 4)), "on": str(sig["on"]),
           "parts": "|".join([k for k, v in sig["parts"].items() if v] + ([sig["tier"]] if sig.get("tier") else [])),
           "model_p": "" if sig.get("model_p") is None else str(round(sig["model_p"], 4)),
           "on_model": str(bool(sig.get("on_model"))), "next_date": "", "next_open": "", "up": ""}
    df = _load()
    df = df[df["date"] != row["date"]]
    pd.concat([df, pd.DataFrame([row])]).to_csv(FWD, index=False)


def grade(spy: pd.DataFrame) -> int:
    """Fill in the next session's open for every recorded close that has one."""
    df = _load()
    if df.empty:
        return 0
    days = [d.date() for d in spy.index]
    n = 0
    for i, r in df.iterrows():
        if r["up"] != "":
            continue
        d = date.fromisoformat(r["date"])
        later = [j for j, x in enumerate(days) if x > d]
        if not later:
            continue
        j = later[0]
        o = float(spy["Open"].iloc[j])
        df.loc[i, ["next_date", "next_open", "up"]] = [str(days[j]), str(round(o, 4)), str(o > float(r["close"]))]
        n += 1
    df.to_csv(FWD, index=False)
    return n


def _p_one_sided(k, n, p0):
    if n == 0:
        return 1.0
    z = (k - n * p0) / math.sqrt(n * p0 * (1 - p0))
    return 0.5 * math.erfc(z / math.sqrt(2))


def _hist() -> dict:
    out = {}
    try:
        c = json.loads(R2.read_text())["candidate_overnight"]["test"]
        out["selloff"] = {"name": "Selloff bounce", "up": c["up"], "base": c["base"], "per_week": c["days_per_week"],
                          "avg_bp": c["avg_bp"], "n": c["n"]}
    except Exception:
        pass
    try:
        a = json.loads(R3.read_text())
        t = a["A"]["y_on"]["test"]
        base = a["B"]["SPY"]["test"]["base"]
        out["model_up"] = {"name": "Model up-call", "up": t["up_calls_hit"], "base": base, "per_week": t["up_calls_per_week"],
                           "avg_bp": t["up_calls_avg_bp"], "n": t["up_calls_n"]}
    except Exception:
        pass
    return out


def status() -> dict:
    hist = _hist()
    if not hist:
        return {}
    df = _load()
    df = df[df["date"] >= LIVE_START]
    g = df[df["up"] != ""]
    cands = {}
    for key, h in hist.items():
        col = "on" if key == "selloff" else "on_model"
        on = g[g[col] == "True"]
        n, k = len(on), int((on["up"] == "True").sum())
        base = h["base"] / 100
        p = _p_one_sided(k, n, base)
        if n >= GATE_N and k / n > base and p < GATE_P:
            state = "CONFIDENT"
        elif n >= GATE_N and k / n <= base:
            state = "RETIRED"
        else:
            state = "CANDIDATE"
        # paper trade: buy SPY at the 4:00 close, sell at the 9:30 open, $10,000 each time, 1bp cost
        rets = (on["next_open"].astype(float) / on["close"].astype(float) - 1 - 0.0001) if n else pd.Series(dtype=float)
        cands[key] = {**h, "state": state, "live_fires": n, "live_right": k, "live_p": round(p, 4),
                      "need": max(0, GATE_N - n), "paper_usd": round(float(rets.sum()) * 10000, 2),
                      "paper_avg_pct": round(float(rets.mean()) * 100, 3) if n else None}
    try:
        r5 = json.loads((ROOT / "history" / "round5_results.json").read_text())
        if "selloff" in cands:
            cands["selloff"]["replication"] = (f"Luck check: the same rule beat normal in {r5['wins']} of {r5['of']} "
                                               f"markets never used before (verdict: {r5['verdict'].lower()}).")
    except Exception:
        pass
    last = df.iloc[-1].to_dict() if len(df) else None
    return {"candidates": cands, "last": last, "live_days": len(g), "live_days_up": int((g["up"] == "True").sum()),
            "rule": (f"A setup may say 'I'm confident' only after {GATE_N}+ live signals beat the normal rate "
                     f"with p<{GATE_P:.3f}; if it doesn't beat normal, it's retired.")}


def describe(sig: dict, st: dict) -> str:
    """Plain-English alert text for setups that are on at this close."""
    if not st:
        return ""
    lines = []
    for key in CANDIDATES:
        c = st["candidates"].get(key)
        on = sig["on"] if key == "selloff" else sig.get("on_model")
        if not c or not on or c["state"] == "RETIRED":
            continue
        tag = "I'm confident (passed backtest AND live test)" if c["state"] == "CONFIDENT" else "candidate, not yet proven live"
        if key == "selloff" and sig.get("tier") in TIERS:
            up, pw, txt = TIERS[sig["tier"]]
            what = (f"strength {sig['tier']}: {txt} ({', '.join(sig['why'])}). In this tier SPY opened higher "
                    f"{up}% of the time in 2013-2026")
        else:
            what = (f"after a short selloff ({', '.join(sig['why'])})" if key == "selloff"
                    else f"the model's odds of a higher open are {sig['model_p'] * 100:.0f}%")
        rec = f"live {c['live_right']}/{c['live_fires']}" if c["live_fires"] else "no live signals yet"
        lines.append(f"{c['name']} ({tag}): {what}. Since 2013, SPY opened higher the next morning {c['up']}% of the "
                     f"time in this setup vs {c['base']}% normally (avg +{c['avg_bp'] / 100:.2f}% close to open). "
                     f"It opened lower {100 - c['up']:.0f}% of the time. [{rec}]")
    if lines:
        lines.append("The edge is overnight (4:00 close to 9:30 open); from 9:30 to 4:00 it mostly disappears.")
    return " ".join(lines)

