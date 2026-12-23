"""
0DTE move-size read at 10:00 (round 28, history/round28_results.json).
Direction is a coin flip, so this says nothing about up/down. It sorts days by how big the rest-of-day move should be
COMPARED TO what options price in (VIX/VXN-implied move). On sealed 2021-2026 SPX/NDX data the quietest fifth of days
finished inside the implied move 97% of the time (move ~0.33x of it), the loudest fifth 82% (~0.59x): an ATM straddle
seller made ~+0.12 implied-move units on quiet days and lost ~-0.14 on loud ones (t=11, every year except 2022).
Round 32: against the REAL 1-day vol index (VIX1D, 2023-26) the quiet-vs-loud seller gap vanished (p=0.27), so it is
NOT a premium edge; kept as a move-size note. Live log continues:
every day at 10:01 the bot records the REAL SPY/QQQ 0DTE at-the-money straddle price and grades it at the close
(history/forward_0dte.csv).
"""
from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from openplan import is_fomc

ROOT = Path(__file__).resolve().parent
RES = ROOT / "history" / "round28_results.json"
LOG = ROOT / "history" / "forward_0dte.csv"
NDX_LIKE = {"QQQ", "NDX", "^NDX", "TQQQ", "SQQQ"}
VOLX = lambda sym: "^VXN" if sym in NDX_LIKE else "^VIX"
LABEL = {1: "VERY QUIET", 2: "QUIET", 3: "NORMAL", 4: "LOUD", 5: "VERY LOUD"}
COLS = ["date", "sym", "group", "p10", "strike", "straddle", "close", "seller_pnl", "seller_pnl_pct"]


def group(day: pd.DataFrame, session: date, atr: float, prev_range_atr: float, on_range_atr: float, vix_open: float,
          sym: str) -> dict | None:
    """day: today's 5m bars (ET). Needs the 9:30-10:00 bars."""
    r = json.loads(RES.read_text())["1000"]
    first = day[(day.index.hour == 9) & (day.index.minute >= 30)]
    b955 = day[(day.index.hour == 9) & (day.index.minute == 55)]
    if first.empty or b955.empty or not vix_open or vix_open <= 0:
        return None
    o, p10 = float(first.Open.iloc[0]), float(b955.Close.iloc[0])
    im_full = o * vix_open / 100 / math.sqrt(252)
    im = im_full * math.sqrt(6.0 / 6.5)
    x = {"l_atr_im": math.log(atr / im_full), "l_rng30": math.log(max((first.High.max() - first.Low.min()) / atr, 0.02)),
         "l_prev": math.log(max(prev_range_atr, 0.05)), "l_on": math.log(max(on_range_atr, 0.02)),
         "abs_m30": abs(p10 - o) / atr, "fed": float(is_fomc(session)), "mon": float(session.weekday() == 0),
         "is_ndx": float(sym in NDX_LIKE)}
    c, mu, sd = r["coef"], r["mu"], r["sd"]
    pred = c["bias"] + sum(c[k] * (v - mu[k]) / sd[k] for k, v in x.items())
    g = int(np.searchsorted(r["cuts"], pred)) + 1
    st = r["groups_2021_2026"][g - 1]
    fair = r["fair_premium_im"]
    edge_pct = st["seller_pnl_im"] / fair * 100
    side = "expect a smaller move than usual" if g <= 2 else "expect a bigger move than usual" if g >= 4 else "a normal-sized move"
    text = (f"0DTE read: {LABEL[g]} compared to what options price in (group {g} of 5). Options imply about "
            f"${im:.2f} of movement from 10:00 to the close. On 2021-2026 days like this, the close landed within that "
            f"{st['inside_1x_im_pct']:.0f}% of the time ({side}). NOT a trading edge: re-tested against the real 0DTE "
            f"volatility index (VIX1D, 2023-2026), 0DTE prices already reflect this, so quiet days were not better for "
            f"premium sellers than loud days. Use it for sizing expectations only. Size, not direction.")
    return {"group": g, "label": LABEL[g], "im_usd": round(im, 2), "p10": round(p10, 2), "text": text,
            "inside_pct": st["inside_1x_im_pct"], "seller_edge_pct": round(edge_pct)}


def _load():
    return pd.read_csv(LOG, dtype=str).fillna("") if LOG.exists() else pd.DataFrame(columns=COLS)


def record(sym: str, session: date, g: dict) -> None:
    """At 10:01: log the real 0DTE ATM straddle mid (yfinance chain) next to the group."""
    import yfinance as yf
    df = _load()
    if ((df.date == str(session)) & (df.sym == sym)).any():
        return
    t = yf.Ticker(sym)
    exp = str(session)
    if exp not in (t.options or ()):
        return
    ch = t.option_chain(exp)
    k = float(min(ch.calls.strike, key=lambda s: abs(s - g["p10"])))

    def mid(tab):
        row = tab[tab.strike == k].iloc[0]
        b, a = float(row.get("bid", 0) or 0), float(row.get("ask", 0) or 0)
        return (b + a) / 2 if b > 0 and a > 0 else float(row.get("lastPrice", 0) or 0)

    s = mid(ch.calls) + mid(ch.puts)
    if s <= 0:
        return
    df = pd.concat([df, pd.DataFrame([{"date": str(session), "sym": sym, "group": str(g["group"]), "p10": f"{g['p10']:.2f}",
                                       "strike": f"{k:.2f}", "straddle": f"{s:.2f}", "close": "", "seller_pnl": "",
                                       "seller_pnl_pct": ""}])])
    df.to_csv(LOG, index=False)


def grade(close_of) -> None:
    """After the close: close_of(sym, date_str) -> official close or None."""
    df = _load()
    for i, r in df[df.close == ""].iterrows():
        c = close_of(r["sym"], r["date"])
        if c is None:
            continue
        pay = abs(c - float(r["strike"]))
        pnl = float(r["straddle"]) - pay
        df.loc[i, ["close", "seller_pnl", "seller_pnl_pct"]] = [f"{c:.2f}", f"{pnl:.2f}", f"{pnl / float(r['straddle']) * 100:.1f}"]
    df.to_csv(LOG, index=False)


def status() -> dict:
    df = _load()
    g = df[df.close != ""]
    out = {"days": len(g)}
    for name, gs in (("quiet", ("1", "2")), ("loud", ("4", "5"))):
        m = g[g.group.isin(gs)]
        out[name] = {"n": len(m), "seller_avg_pct": round(float(m.seller_pnl_pct.astype(float).mean()), 1) if len(m) else None}
    return out


# ---------------------------------------------------------------- round 35: SPY 0DTE iron condor (REAL-price tested)
CONDOR_LOG = ROOT / "history" / "forward_condor.csv"
CCOLS = ["date", "sym", "spot", "kp_long", "kp", "kc", "kc_long", "credit", "close", "pnl", "pnl_on_risk", "credit2", "pnl2"]


def condor_setup(sym: str, session: date, dist: float = 0.5) -> dict | None:
    """At ~10:00: short call/put at the money +/- the straddle mid, long wings $5 beyond, same-day expiry.
    Round 35 (ThetaData real bid/ask, SPY 2020-2026, 928 days): won 74% of days, +3.7% of max risk per day on
    average, positive every year; worst day = full max loss. Live CANDIDATE."""
    import yfinance as yf
    t = yf.Ticker(sym)
    if str(session) not in (t.options or ()):
        return None
    ch = t.option_chain(str(session))
    c, p = ch.calls.set_index("strike"), ch.puts.set_index("strike")
    both = c.index.intersection(p.index)
    if len(both) < 10:
        return None
    mid = lambda tab, k: (float(tab.loc[k, "bid"]) + float(tab.loc[k, "ask"])) / 2
    S = float(np.median([k + mid(c, k) - mid(p, k) for k in both]))
    K = float(min(both, key=lambda k: abs(k - S)))
    w = mid(c, K) + mid(p, K)
    ks = sorted(both)
    kc = float(min(ks, key=lambda k: abs(k - (K + dist * w))))
    kp = float(min(ks, key=lambda k: abs(k - (K - dist * w))))
    lc, lp = kc + 5, kp - 5
    if lc not in c.index or lp not in p.index:
        return None
    credit = float(c.loc[kc, "bid"] + p.loc[kp, "bid"] - c.loc[lc, "ask"] - p.loc[lp, "ask"])
    if not 0 < credit < 5:
        return None
    risk = 5 - credit
    credit2 = None                       # $2-wide wings: the version a ~$300 account can take (round 41: also passed)
    if kc + 2 in c.index and kp - 2 in p.index:
        c2 = float(c.loc[kc, "bid"] + p.loc[kp, "bid"] - c.loc[kc + 2, "ask"] - p.loc[kp - 2, "ask"])
        credit2 = round(c2, 2) if 0 < c2 < 2 else None
    small = (f" Small-account version (same short strikes, wings $2 out: buy the {kp - 2:g} put and {kc + 2:g} call): credit "
             f"about ${credit2:.2f}, max loss ${(2 - credit2) * 100:.0f}; also passed in round 41 (about +6% of max risk per "
             f"trade) but loses the full amount about 1 day in 6." if credit2 else "")
    small += (" SIZE WARNING: keep one condor's max loss near 5% of the account. In testing (real prices), a $300 account "
              "taking one $2-wide condor a day was wiped out in 2023 and fell to $92 in 2020-22 even though the strategy "
              "wins on average: a few full losses in a row are normal. About $2,500+ per $2-wide condor is the safer size.")
    text = (f"Midday 0DTE iron condor ({sym}, expires today, enter ~12:00): sell the {kp:g} put / buy the {lp:g} put, "
            f"sell the {kc:g} call / buy the {lc:g} call. Credit about ${credit:.2f} (${credit * 100:.0f}), max loss "
            f"${risk * 100:.0f}. Round 41 (real bid/ask quotes, picked on SPY 2020-23, then confirmed on SPY AND QQQ "
            f"2023-26): won ~66-68% of days, about +4% of max risk per trade, positive every year 2020-2025; about 1 day "
            f"in 25 loses the full ${risk * 100:.0f}. Hold to the close. Needs options Level 3. "
            "ROUND 55 WARNING: Robinhood stops opening same-day options at 3:30 pm ET and starts closing expiring positions "
            "then. The edge came only from holding to the 4:00 settlement; re-scored with a 3:25 buy-back on days a short "
            "strike is near (about 9 days in 10), it lost about 1% per trade. Not tradeable at Robinhood; logged only." + small)
    return {"spot": round(S, 2), "kp_long": lp, "kp": kp, "kc": kc, "kc_long": lc, "credit": round(credit, 2),
            "max_loss": round(risk * 100), "credit2": credit2 if credit2 else "", "text": text}


def condor_record(sym: str, session: date, cs: dict) -> None:
    df = pd.read_csv(CONDOR_LOG, dtype=str).fillna("") if CONDOR_LOG.exists() else pd.DataFrame(columns=CCOLS)
    if ((df.date == str(session)) & (df.sym == sym)).any():
        return
    row = {k: str(cs.get(k, "")) for k in CCOLS}
    row.update({"date": str(session), "sym": sym, "close": "", "pnl": "", "pnl_on_risk": ""})
    pd.concat([df, pd.DataFrame([row])]).to_csv(CONDOR_LOG, index=False)


def condor_grade(close_of) -> None:
    if not CONDOR_LOG.exists():
        return
    df = pd.read_csv(CONDOR_LOG, dtype=str).fillna("")
    for col in ("credit2", "pnl2"):
        if col not in df.columns:
            df[col] = ""
    for i, r in df[df.close == ""].iterrows():
        c = close_of(r["sym"], r["date"])
        if c is None:
            continue
        kc, kp, cr = float(r["kc"]), float(r["kp"]), float(r["credit"])
        pay = max(0.0, min(c - kc, 5.0)) + max(0.0, min(kp - c, 5.0))
        df.loc[i, ["close", "pnl", "pnl_on_risk"]] = [f"{c:.2f}", f"{(cr - pay) * 100:.0f}", f"{(cr - pay) / (5 - cr) * 100:.1f}"]
        if r.get("credit2", ""):
            c2 = float(r["credit2"])
            pay2 = max(0.0, min(c - kc, 2.0)) + max(0.0, min(kp - c, 2.0))
            df.loc[i, "pnl2"] = f"{(c2 - pay2) * 100:.0f}"
    df.to_csv(CONDOR_LOG, index=False)


def condor_status() -> dict:
    if not CONDOR_LOG.exists():
        return {"days": 0}
    g = pd.read_csv(CONDOR_LOG, dtype=str).fillna("")
    g = g[g.close != ""]
    return {"days": len(g), "wins": int((g.pnl.astype(float) > 0).sum()) if len(g) else 0,
            "total_usd": round(float(g.pnl.astype(float).sum())) if len(g) else 0}


def paper_account(start: float = 300.0, sym: str = "SPY") -> dict:
    """Fake-money account: takes each graded midday condor for `sym` (1 condor): the $5-wide one when its max loss fits
    the balance, else the $2-wide version (same short strikes) when that fits.
    Paper only; the bot never places real orders."""
    bal, taken, skipped, wins = start, 0, 0, 0
    if CONDOR_LOG.exists():
        g = pd.read_csv(CONDOR_LOG, dtype=str).fillna("")
        g = g[(g.sym == sym) & (g.pnl != "")].sort_values("date")
        for _, r in g.iterrows():
            risk = (5 - float(r["credit"])) * 100
            pnl = float(r["pnl"])
            if risk > bal:                       # $5 wings don't fit: take the $2-wide version if it fits
                c2, p2 = r.get("credit2", ""), r.get("pnl2", "")
                if not c2 or not p2 or (2 - float(c2)) * 100 > bal:
                    skipped += 1
                    continue
                pnl = float(p2)
            pnl -= 0.20                          # ~regulatory fees on 4 legs
            bal += pnl
            taken += 1
            wins += pnl > 0
    return {"start": start, "balance": round(bal, 2), "trades": taken, "wins": wins, "skipped_too_big": skipped}
