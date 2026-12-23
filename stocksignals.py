"""
Single-stock overnight setups (rounds 15-16; numbers in history/stock_rates.json, built by build_stock_rates.py).
Sealed 2013-2026, 20 big stocks (8 in round 15, 12 brand-new in round 16 as a replication):
  - SPY's GOOD/STRONG selloff tier firing -> every one of the 20 opened higher more often than normal (56-68%).
  - The stock's OWN selloff (frozen SPY rule, the -2% day scaled to the stock's volatility), GOOD/STRONG: passed in
    both rounds, but the edge is small on most names; own_ok = its own STRONG beat normal in testing.
Scored as the stock's next 9:30 open vs its 4:00 close, before costs. Live calls are logged to history/forward_stocks.csv.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from backtest_round15 import tiers

ROOT = Path(__file__).resolve().parent
RATES = ROOT / "history" / "stock_rates.json"
FWD = ROOT / "history" / "forward_stocks.csv"
COLS = ["date", "sym", "source", "tier", "close", "next_date", "next_open", "up"]


def rates() -> dict:
    return json.loads(RATES.read_text())


def stocks() -> set[str]:
    return set(rates())


_EARN: dict = {}


def earnings_tonight(sym: str, day) -> bool:
    """True if `sym` reports after `day`'s close or before the next open (round 21: skip calls on those nights:
    overnight moves averaged 4.7% vs 0.7%, and the edge was not clear, p=0.11)."""
    key = (sym, str(day))
    if key not in _EARN:
        try:
            import yfinance as yf
            e = yf.Ticker(sym).get_earnings_dates(limit=8)
            hit = False
            for ts in e.index.tz_convert("America/New_York"):
                d = ts.date()
                if (d == day and ts.hour >= 16) or (0 < (d - day).days <= 3 and ts.hour < 10):
                    hit = True
            _EARN[key] = hit
        except Exception:
            _EARN[key] = False
    return _EARN[key]


def check(sym: str, df: pd.DataFrame, vix: pd.Series, spy: pd.DataFrame, spy_tier: str | None) -> list[dict]:
    """Calls for `sym` at the last row's close. df/spy: daily OHLC (any tz), vix: daily closes."""
    R = rates().get(sym)
    if not R:
        return []
    df, spy, vix = df.copy(), spy.copy(), vix.copy()
    for x in (df, spy, vix):
        x.index = pd.to_datetime(x.index.date)
    if earnings_tonight(sym, df.index[-1].date()):
        return []
    out, base = [], R["base"]
    if spy_tier in ("GOOD", "STRONG"):          # BASIC was weak on stocks (NVDA 60%, p=0.06): no call
        r = R["spy"][spy_tier]
        out.append({"source": "spy", "tier": spy_tier, "up": r["up"], "base": base, "avg_pct": r["avg_pct"], "n": r["n"],
                    "text": f"SPY's {spy_tier} selloff setup is on. Since 2013, when it fired, {sym} opened higher the next "
                            f"morning {r['up']}% of the time vs {base}% normally (avg {r['avg_pct']:+.2f}% close to open, "
                            f"{r['n']} times)."})
    if R["own_ok"]:
        sd = spy.Close.pct_change().rolling(20).std()
        t = tiers(df, vix, sd).iloc[-1]
        tier = "STRONG" if t.STRONG else "GOOD" if t.GOOD else None
        if tier and R["own"][tier]["up"] > base:
            r = R["own"][tier]
            out.append({"source": "own", "tier": tier, "up": r["up"], "base": base, "avg_pct": r["avg_pct"], "n": r["n"],
                        "text": f"{sym} had its own {tier} selloff (a sharp drop for {sym}, still above its 200-day average). "
                                f"Since 2013 it opened higher the next morning {r['up']}% of the time vs {base}% normally "
                                f"(avg {r['avg_pct']:+.2f}% close to open, {r['n']} times)."})
    for o in out:
        o.update(sym=sym, date=str(df.index[-1].date()), close=float(df.Close.iloc[-1]))
    return out


def idle_text(sym: str, last_day=None) -> str:
    R = rates()[sym]
    if last_day is not None and earnings_tonight(sym, last_day):
        return (f"Skipped: {sym} reports earnings tonight. On earnings nights the overnight move averaged 4.7% (vs 0.7% "
                f"normally) and the tested edge was not clear, so the bot makes no call.")
    t = (f"Not on after the last close. When SPY's STRONG selloff setup fires (about once every 3 weeks), {sym} opened "
         f"higher {R['spy']['STRONG']['up']}% of the time vs {R['base']}% normally.")
    if R["own_ok"]:
        t += f" After {sym}'s own STRONG selloff: {R['own']['STRONG']['up']}%."
    else:
        t += f" {sym}'s own selloffs did not beat normal in testing, so only the SPY signal counts for it."
    return t


def _load() -> pd.DataFrame:
    if not FWD.exists():
        return pd.DataFrame(columns=COLS)
    return pd.read_csv(FWD, dtype=str).fillna("")


def record(calls: list[dict]) -> None:
    df = _load()
    for c in calls:
        df = df[~((df.date == c["date"]) & (df.sym == c["sym"]) & (df.source == c["source"]))]
        df = pd.concat([df, pd.DataFrame([{"date": c["date"], "sym": c["sym"], "source": c["source"], "tier": c["tier"],
                                           "close": f"{c['close']:.4f}", "next_date": "", "next_open": "", "up": ""}])])
    df.sort_values(["date", "sym"]).to_csv(FWD, index=False)


def grade(fetch) -> int:
    df = _load()
    n = 0
    for sym in set(df[df.up == ""].sym):
        d = fetch(sym, "1mo", "1d")
        if d is None or d.empty:
            continue
        d.index = pd.to_datetime(d.index.date)
        for i, r in df[(df.sym == sym) & (df.up == "")].iterrows():
            later = d[d.index > pd.Timestamp(r["date"])]
            if later.empty:
                continue
            o = float(later.Open.iloc[0])
            df.loc[i, ["next_date", "next_open", "up"]] = [str(later.index[0].date()), f"{o:.4f}", str(o > float(r["close"]))]
            n += 1
    df.to_csv(FWD, index=False)
    return n


def status() -> dict:
    df = _load()
    g = df[df.up != ""]
    return {"live_calls": len(g), "live_right": int((g.up == "True").sum()), "last": df.tail(3).to_dict("records")}
