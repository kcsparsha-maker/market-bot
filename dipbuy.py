"""
Published multi-day dip rule (Connors & Alvarez 2008). Round 18: near-miss on SPY/QQQ/IWM/DIA. Round 26: REPLICATED on
30 unseen tickers (14 funds 14/14, 16 stocks 16/16 above random entries; pooled ~69-72% wins vs ~55%, p<1e-9 in both
2009-17 and 2018-26). Still a live CANDIDATE until the live record confirms. Rare: ~1 trade per ticker every 2-3 months.
Per-ticker stats: history/dipbuy_rates.json (build_dipbuy_rates.py).
Rule: close above the 200-day average AND RSI(2) < 5 -> enter at the close; exit at the first close above the 5-day
average (max 10 days). Live trades are logged to history/forward_dipbuy.csv.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from signals import _rsi2

ROOT = Path(__file__).resolve().parent
LOG = ROOT / "history" / "forward_dipbuy.csv"
RES = ROOT / "history" / "dipbuy_rates.json"
FUNDS = tuple(json.loads(RES.read_text()))   # every tested ticker (funds and stocks)
COLS = ["sym", "entry_date", "entry", "exit_date", "exit", "days", "ret_pct"]


def _load():
    return pd.read_csv(LOG, dtype=str).fillna("") if LOG.exists() else pd.DataFrame(columns=COLS)


def update(sym: str, daily: pd.DataFrame) -> list[tuple[str, str]]:
    """Call once at each close. Returns alerts [(kind, text)] where kind is 'enter' or 'exit'."""
    c = daily.Close.copy()
    c.index = pd.to_datetime(c.index.date)
    if len(c) < 210:
        return []
    today, px = str(c.index[-1].date()), float(c.iloc[-1])
    sma5, sma200, r2 = float(c.rolling(5).mean().iloc[-1]), float(c.rolling(200).mean().iloc[-1]), float(_rsi2(c).iloc[-1])
    df, out = _load(), []
    open_ = df[(df.sym == sym) & (df.exit_date == "")]
    r = json.loads(RES.read_text())[sym]
    if len(open_):
        i = open_.index[0]
        entry_d = open_.at[i, "entry_date"]
        days = int((c.index > pd.Timestamp(entry_d)).sum())
        if today != entry_d and (px > sma5 or days >= 10):
            ret = px / float(open_.at[i, "entry"]) - 1
            df.loc[i, ["exit_date", "exit", "days", "ret_pct"]] = [today, f"{px:.4f}", str(days), f"{ret * 100:.3f}"]
            out.append(("exit", f"{sym} dip-buy setup ended at today's close ({'back above its 5-day average' if px > sma5 else '10-day limit'}). "
                                f"Entry {entry_d} at {float(open_.at[i, 'entry']):,.2f}, now {px:,.2f}: {ret * 100:+.2f}% in {days} days."))
    elif px > sma200 and r2 < 5:
        df = pd.concat([df, pd.DataFrame([{"sym": sym, "entry_date": today, "entry": f"{px:.4f}", "exit_date": "",
                                           "exit": "", "days": "", "ret_pct": ""}])])
        strong = r2 < 2   # round 27: deeper dips (RSI-2 < 2) passed on sealed 2018-26 AND 20 new tickers
        tier = ("STRONG tier: RSI-2 under 2. In round 27 these deeper dips averaged about +0.7% per trade vs +0.5% for the "
                "normal setup, profit factor ~2.0 vs ~1.7, win rate ~71-73%, on years and tickers never used to pick them. ") if strong else ""
        out.append(("enter", f"{sym} dip-buy setup ON{' (STRONG)' if strong else ''} (published 2008 rule: above its 200-day average and RSI-2 at {r2:.1f}, "
                             f"under 5). 2009-2026 on {sym} it won {r['win']}% of {r['trades']} trades vs {r['base_win']}% for random entries; "
                             f"avg win {r['avg_win_pct']:+.2f}%, avg loss {r['avg_loss_pct']:.2f}%, worst {r['worst_pct']:.1f}%, "
                             f"~{r['avg_days']:.0f} days. "
                             f"{tier}Ends at the first close above the 5-day average ({sma5:,.2f} today) or after 10 days. "
                             f"Tested on 34 tickers; still being tracked live. Losses are bigger than wins, so size small."))
    df.to_csv(LOG, index=False)
    return out


def status() -> dict:
    df = _load()
    done = df[df.exit_date != ""]
    return {"open": df[df.exit_date == ""].to_dict("records"), "closed": len(done),
            "wins": int((done.ret_pct.astype(float) > 0).sum()) if len(done) else 0}


def preview(sym: str, daily: pd.DataFrame) -> str | None:
    """Read-only version of update() for a pre-close heads-up with the live price: 'enter', 'exit' or None."""
    c = daily.Close.copy()
    c.index = pd.to_datetime(c.index.date)
    if len(c) < 210:
        return None
    today, px = str(c.index[-1].date()), float(c.iloc[-1])
    sma5, sma200, r2 = float(c.rolling(5).mean().iloc[-1]), float(c.rolling(200).mean().iloc[-1]), float(_rsi2(c).iloc[-1])
    df = _load()
    open_ = df[(df.sym == sym) & (df.exit_date == "")]
    if len(open_):
        entry_d = open_.iloc[0]["entry_date"]
        days = int((c.index > pd.Timestamp(entry_d)).sum())
        return "exit" if today != entry_d and (px > sma5 or days >= 10) else None
    return "enter" if px > sma200 and r2 < 5 else None
