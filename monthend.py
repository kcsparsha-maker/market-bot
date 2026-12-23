"""
Month-end rebalancing flow (round 7, R7-3; published pension-rebalancing effect).

Signal at the close 4 sessions before month end: SPY minus TLT total return since the last close of the prior month.
  stocks LAGGED bonds by 1.68%+  -> last 3 sessions of the month tended UP
     SPY 2002-2026: up 70%, avg +0.75% (QQQ 60%/+0.63%, IWM 66%/+1.00%, DIA 69%/+0.65%), every period since 2002
  stocks BEAT bonds by 3.2%+     -> last 3 sessions tended WEAK
     SPY: up 46%, avg -0.26% (IWM 39%/-0.42%)
  otherwise                      -> no call (SPY up 56%, avg +0.05%)
Thresholds were fixed on 2002-2017 (train) and passed on 2017-2026 (test).
"""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
from dateutil.easter import easter

LAG, BEAT = -0.0168, 0.032
STATS = {"buy": {"SPY": (70, 0.75), "QQQ": (60, 0.63), "IWM": (66, 1.00), "DIA": (69, 0.65)},
         "sell": {"SPY": (46, -0.26), "QQQ": (48, -0.20), "IWM": (39, -0.42), "DIA": (45, -0.24)},
         "none": {"SPY": (56, 0.05)}}


def _observed(d: date) -> date:
    return d - timedelta(days=1) if d.weekday() == 5 else d + timedelta(days=1) if d.weekday() == 6 else d


def _nth_weekday(y, m, wd, n):
    d = date(y, m, 1)
    d += timedelta(days=(wd - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


def _last_weekday(y, m, wd):
    d = date(y, m + 1, 1) - timedelta(days=1) if m < 12 else date(y, 12, 31)
    return d - timedelta(days=(d.weekday() - wd) % 7)


def nyse_holidays(y: int) -> set[date]:
    h = {_observed(date(y, 1, 1)), _nth_weekday(y, 1, 0, 3), _nth_weekday(y, 2, 0, 3), easter(y) - timedelta(days=2),
         _last_weekday(y, 5, 0), _observed(date(y, 7, 4)), _nth_weekday(y, 9, 0, 1), _nth_weekday(y, 11, 3, 4),
         _observed(date(y, 12, 25))}
    if y >= 2022:
        h.add(_observed(date(y, 6, 19)))
    h.discard(date(y - 1, 12, 31))       # New Year on a Saturday is not moved back into the old year
    return h


def trading_days(y: int, m: int) -> list[date]:
    hol = nyse_holidays(y)
    d, out = date(y, m, 1), []
    while d.month == m:
        if d.weekday() < 5 and d not in hol:
            out.append(d)
        d += timedelta(days=1)
    return out


def state(today: date, spy_adj: pd.Series, tlt_adj: pd.Series) -> dict:
    """spy_adj / tlt_adj: dividend-adjusted daily closes indexed by date (last value = latest close)."""
    days = trading_days(today.year, today.month)
    entry = days[-4] if len(days) >= 8 else None
    s = spy_adj.copy()
    t = tlt_adj.copy()
    s.index, t.index = pd.to_datetime(s.index.date), pd.to_datetime(t.index.date)
    first = pd.Timestamp(today.year, today.month, 1)
    prev_s, prev_t = s[s.index < first], t[t.index < first]
    cur_s, cur_t = s[s.index <= pd.Timestamp(today)], t[t.index <= pd.Timestamp(today)]
    if prev_s.empty or cur_s.empty or prev_t.empty or cur_t.empty:
        return {}
    gap = (cur_s.iloc[-1] / prev_s.iloc[-1] - 1) - (cur_t.iloc[-1] / prev_t.iloc[-1] - 1)
    side = "buy" if gap <= LAG else "sell" if gap >= BEAT else "none"
    last_close = cur_s.index[-1].date()
    return {"gap_pct": round(gap * 100, 2), "side": side, "entry_day": str(entry) if entry else None,
            "is_entry_day": entry is not None and last_close == entry, "month_end": str(days[-1]),
            "in_window": entry is not None and entry <= last_close <= days[-1]}


def text(st: dict) -> str:
    if not st:
        return ""
    g = st["gap_pct"]
    lead = (f"Month to date, stocks (SPY) are {'behind' if g < 0 else 'ahead of'} bonds (TLT) by {abs(g):.1f} points.")
    if st["side"] == "buy":
        up, avg = STATS["buy"]["SPY"]
        return (f"{lead} When stocks lag bonds by 1.7+ points, pension funds tend to buy stocks at month end: since 2002 "
                f"SPY rose over the last 3 sessions {up}% of the time (avg {avg:+.2f}%). Window: close of {st['entry_day']} "
                f"to close of {st['month_end']}. (QQQ 60%, IWM 66%, DIA 69%.)")
    if st["side"] == "sell":
        up, avg = STATS["sell"]["SPY"]
        return (f"{lead} When stocks beat bonds by 3.2+ points, funds tend to sell stocks at month end: since 2002 SPY "
                f"rose over the last 3 sessions only {up}% of the time (avg {avg:+.2f}%). Window: close of "
                f"{st['entry_day']} to close of {st['month_end']}. Be careful buying dips then.")
    return f"{lead} Not far enough apart for a month-end flow call (needs 1.7 behind or 3.2 ahead)."
