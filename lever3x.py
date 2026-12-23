"""3x-ETF versions of the tested timing setups (Rounds 45-46). CANDIDATE, tracked live from LIVE_START.

Why: every way of BUYING options we tested lost money (the option premium eats the edge). The timing edges themselves
(overnight selloff bounce, dip-buy, month-end) are real, and 3x ETFs give leverage with no premium and need no options
level. Tested 2013-2026 with real UPRO/TQQQ/TNA/UDOW prices and 0.05%/side slippage:
  overnight bounce (SPY->UPRO, QQQ->TQQQ, STRONG or GOOD tier): +0.25%/night, 62% up, worst night -16%  (p 0.02)
  dip-buy (RSI2<5 above 200d) SPY/QQQ/IWM/DIA -> UPRO/TQQQ/TNA/UDOW: +1.5%/trade, 76% wins, worst -18%    (p<0.0001)
  month-end (SPY lags TLT 1.68%+, last 3 sessions) -> UPRO: +2.2%/window, 66% wins, worst -15%            (p 0.006)
  all together, $300, cash otherwise: $3,389 (19%/yr), worst drop -33%; 1999-2012 simulated 3x: 8.6%/yr, worst -48%.
Round 61 added TMF over the last 3 sessions of every month (bond-index month-end buying): TLT up 63% of those windows
  2002-26 (+0.35%), 81-91% in 1988-2002 (Treasury fund data); account 2013-26 $7,308 (25.7%/yr), worst -29%; 2002-12
  simulated 26.8%/yr, worst -41%. TMF windows were up every year 2009-2025 but -15% in 2026.
Round 53 added the pre-holiday session (UPRO from the close two sessions before a market holiday to the next close):
  S&P up 58% of those days since 2000 (+0.11% vs +0.04% a normal day; 1950-99 69%, +0.28%); account 2013-26
  $4,048 (20.5%/yr), worst -34%; 1999-2012 simulated 9.1%/yr but worst drop -58% (deeper than -48%).
"""
from __future__ import annotations

import time
from datetime import date, timedelta

LEV = {"SPY": "UPRO", "QQQ": "TQQQ", "IWM": "TNA", "DIA": "UDOW"}
NAME = {"UPRO": "UPRO (3x S&P 500)", "TQQQ": "TQQQ (3x Nasdaq-100)", "TNA": "TNA (3x Russell 2000)", "UDOW": "UDOW (3x Dow)",
        "TMF": "TMF (3x 20+ year Treasuries)"}
LIVE_START = "2026-12-14"
_CACHE: dict = {}

RISK = ("3x funds move about 3 times the index: a -3% night for the S&P is about -9% for UPRO. "
        "Tested 2013-26 (real prices); not yet proven live. I'm not a licensed advisor.")


def night_text(on: dict) -> str:
    """on: {fund: tier} for SPY/QQQ nights that are STRONG or GOOD."""
    parts = [f"{NAME[LEV[f]]} ({f} {t})" for f, t in on.items()]
    return (f"3x way, no options needed: buy {' and '.join(parts)} near the close (3:55-4:00 pm, or in after-hours right after), sell at tomorrow's 9:30 open. "
            "Tested 2013-26 on real prices: +0.25% per night on average after costs, 62% of nights up, "
            "worst night -16%. " + RISK)


def dip_line(fund: str, kind: str) -> str:
    if fund not in LEV:
        return ""
    if kind == "enter":
        return (f" 3x way: {NAME[LEV[fund]]} bought near this close (or after-hours right after) and sold when this setup ends. Tested 2013-26: "
                f"+1.5% per trade on average, 76% wins, worst trade -18%. " + RISK)
    return f" 3x way: sell the {LEV[fund]} near this close (or after-hours right after)."


def month_line() -> str:
    return (" 3x way: UPRO (3x S&P 500) from this close to the month's last close. Tested 2013-26: +2.2% per window, "
            "66% up, worst -15%. " + RISK)


_HOL: dict = {}
HOLNAME = {1: "New Year's Day", 2: "Presidents Day", 3: "Good Friday", 4: "Good Friday", 5: "Memorial Day",
           6: "Juneteenth", 7: "Independence Day", 9: "Labor Day", 11: "Thanksgiving", 12: "Christmas"}


def _hols(y: int) -> set:
    if y not in _HOL:
        import backtest_round53 as H
        _HOL[y] = {d.date() for d in H.holidays(y)}
    return _HOL[y]


def is_session(d: date) -> bool:
    return d.weekday() < 5 and d not in _hols(d.year)


def next_session(d: date) -> date:
    x = d + timedelta(1)
    while not is_session(x):
        x += timedelta(1)
    return x


def prev_session(d: date) -> date:
    x = d - timedelta(1)
    while not is_session(x):
        x -= timedelta(1)
    return x


def holiday_after(d: date) -> str | None:
    """Name of the market holiday between session d and the next session, if any."""
    if not is_session(d):
        return None
    x, n = d + timedelta(1), next_session(d)
    while x < n:
        if x.weekday() < 5:
            return "MLK Day" if (x.month == 1 and x.day > 7) else HOLNAME.get(x.month, "a market holiday")
        x += timedelta(1)
    return None


def early_close(d: date) -> bool:
    """NYSE 1:00 pm closes: day after Thanksgiving, Dec 24 (Mon-Thu), July 3 when July 4 is Tue-Fri."""
    if not is_session(d):
        return False
    if d.month == 11 and d.weekday() == 4 and prev_session(d) == d - timedelta(2) and \
            (d - timedelta(1)) in _hols(d.year):
        return True
    if d.month == 12 and d.day == 24 and d.weekday() < 4:
        return True
    return d.month == 7 and d.day == 3 and date(d.year, 7, 4).weekday() in (1, 2, 3, 4)


def holiday_today(d: date) -> str | None:
    """'enter' if the pre-holiday hold starts at today's close, 'exit' if it ends at today's close."""
    if not is_session(d):
        return None
    if holiday_after(d):
        return "exit"
    if holiday_after(next_session(d)):
        return "enter"
    return None


def holiday_text(d: date, kind: str) -> str:
    if kind == "enter":
        n = next_session(d)
        e = " (it closes early, at 1:00 pm)" if early_close(n) else ""
        return (f"3x pre-holiday setup: buy {NAME['UPRO']} near today's close (3:55-4:00 pm, or in after-hours right "
                f"after), sell at tomorrow's close{e}, the last session before {holiday_after(n)}. Tested: the S&P rose "
                "on 58% of these days since 2000 (+0.11% average vs +0.04% on a normal day; 1950-99: 69%, +0.28%). "
                "Adding it to the 3x account raised 2013-26 from 19.0% to 20.5% a year (worst drop -34% vs -33%), "
                "but in the simulated 2000-02 crash the worst drop got deeper (-58% vs -48%). " + RISK)
    e = " Today closes early, at 1:00 pm." if early_close(d) else ""
    return f"Sell the pre-holiday UPRO at today's close, the last session before {holiday_after(d)}.{e}"


def holiday_positions(w0: str, w1: str) -> list:
    """Round 53 H1 positions (hold from the close of the session before L to the close of L) with entry in [w0, w1]."""
    import pandas as pd
    out = []
    y0, y1 = int(w0[:4]), int(w1[:4]) + 1
    for y in range(y0, y1 + 1):
        for h in sorted(_hols(y)):
            if h.weekday() >= 5:
                continue
            last = prev_session(h)
            if holiday_after(last) is None:
                continue
            l0 = prev_session(last)
            if w0 <= str(l0) <= w1:
                out.append(("hold", pd.Timestamp(l0), pd.Timestamp(last), "UPRO"))
    return sorted(set(out), key=lambda t: t[1])


def month_sessions(y: int, m: int) -> list:
    d, out = date(y, m, 1), []
    while d.month == m:
        if is_session(d):
            out.append(d)
        d += timedelta(1)
    return out


def bond_today(d: date) -> str | None:
    """'enter' at the close 4 sessions before month end (hold the last 3 sessions), 'exit' on the month's last session."""
    ms = month_sessions(d.year, d.month)
    if len(ms) < 6 or d not in ms:
        return None
    if d == ms[-4]:
        return "enter"
    if d == ms[-1]:
        return "exit"
    return None


def bond_text(d: date, kind: str) -> str:
    ms = month_sessions(d.year, d.month)
    if kind == "enter":
        e = " (that day closes early, at 1:00 pm)" if early_close(ms[-1]) else ""
        return (f"3x bond month-end setup: buy {NAME['TMF']} near today's close (3:55-4:00 pm, or in after-hours right "
                f"after), sell at the month's last close on {ms[-1]:%a %b %d}{e}. Why: bond indexes extend at month end, "
                "so index funds buy long Treasuries in the last days. Tested: TLT rose in 63% of these windows 2002-26 "
                "(+0.35% avg; 81-91% in 1988-2002); TMF windows were up every year 2009-2025 but lost 15% in 2026. "
                "Adding it to the 3x account: 2013-26 25.7% a year, worst drop -29% (vs 20.5%, -34% without). "
                "3x bond funds can drop 5-10% in a few days. Not yet proven live. I'm not a licensed advisor.")
    e = " Today closes early, at 1:00 pm." if early_close(d) else ""
    return f"Sell the month-end TMF at today's close (last session of the month).{e}"


def bond_positions(w0: str, w1: str) -> list:
    import pandas as pd
    out = []
    for y in range(int(w0[:4]), int(w1[:4]) + 1):
        for m in range(1, 13):
            ms = month_sessions(y, m)
            if len(ms) >= 6 and w0 <= str(ms[-4]) <= w1:
                out.append(("hold", pd.Timestamp(ms[-4]), pd.Timestamp(ms[-1]), "TMF"))
    return out


def paper(start: float = 300.0) -> dict:
    """$300 paper account following the tested 3x rules from LIVE_START (cash when nothing is on). Never blocks: returns
    the last value and refreshes in a background thread at most once an hour."""
    import threading
    if _CACHE.get("t", 0) < time.time() - 3600 and not _CACHE.get("busy"):
        _CACHE["busy"] = True

        def work():
            try:
                _compute(start)
            finally:
                _CACHE["busy"] = False
        threading.Thread(target=work, daemon=True).start()
    return _CACHE.get("v", {"balance": start, "start": start, "trades": 0, "wins": 0, "open": [], "log": [], "curve": [], "live_start": LIVE_START, "loading": True})


SETUP = {"night": "overnight bounce", "dip": "dip-buy", "me": "month-end (stocks)", "hol": "pre-holiday", "bond": "bond month-end"}


def _tag(kind, a, b, inst, src):
    if kind == "night":
        return "night"
    if src != "R":
        return src
    if inst == "UPRO":
        ms = month_sessions(a.year, a.month)
        if len(ms) >= 6 and a.date() == ms[-4] and b.date() == ms[-1]:
            return "me"
    return "dip"


def _backtest_curve():
    """Tested 2013-26 curve of the live system (monthly points), cached to disk."""
    import json
    from pathlib import Path
    f = Path(__file__).resolve().parent / "history" / "long" / "lever3x_bt_curve.json"
    if f.exists():
        return json.loads(f.read_text())
    import backtest_round46 as R
    Praw = {s: R.px(s, False) for s in R.LEV}
    P = {s: R.px(s, True) for s in list(R.LEV) + list(R.LEV.values()) + ["TMF"]}
    cal = P["SPY"].index[(P["SPY"].index >= R.W0) & (P["SPY"].index <= R.W1)]
    pos = R.signals(Praw) + holiday_positions(R.W0, R.W1) + bond_positions(R.W0, R.W1)
    cv = R.run(pos, P, cal)
    m = cv.groupby([cv.index.year, cv.index.month]).last()
    out = [[f"{y}-{mo:02d}", round(float(x), 2)] for (y, mo), x in m.items()]
    f.write_text(json.dumps(out))
    return out


def _compute(start: float = 300.0) -> dict:
    v = {"balance": start, "start": start, "trades": 0, "wins": 0, "open": [], "log": [], "curve": [],
         "live_start": LIVE_START, "setups": SETUP}
    try:
        v["tested"] = _backtest_curve()
    except Exception as e:
        v["tested_error"] = str(e)
    try:
        import backtest_round46 as R
        today = str(date.today())
        if today >= LIVE_START:
            Praw = {s: R.px(s, False) for s in R.LEV}
            P = {s: R.px(s, True) for s in list(R.LEV) + list(R.LEV.values()) + ["TMF"]}
            src = ([(p, "R") for p in R.signals(Praw, w0=LIVE_START, w1=today)]
                   + [(p, "hol") for p in holiday_positions(LIVE_START, today)]
                   + [(p, "bond") for p in bond_positions(LIVE_START, today)])
            pos = [p for p, _ in src]
            cal = P["SPY"].index[P["SPY"].index >= LIVE_START]
            if len(cal):
                cv = R.run(pos, P, cal).dropna()
                v["balance"] = float(cv.iloc[-1]) if len(cv) else start
                v["curve"] = [[str(d.date()), round(float(x), 2)] for d, x in cv.items()]
                wins = done = 0
                for (kind, a, b, inst), sname in src:
                    tag = SETUP[_tag(kind, a, b, inst, sname)]
                    x = P[inst]
                    if kind == "night":
                        nxt = x.index[x.index > a]
                        if not len(nxt):
                            v["open"].append({"inst": inst, "setup": tag, "since": str(a.date()), "until": "next open"})
                            continue
                        r, out_d = float(x.Open[nxt[0]] / x.Close[a] - 1), nxt[0]
                    else:
                        if a not in x.index:
                            continue
                        if b not in x.index:
                            v["open"].append({"inst": inst, "setup": tag, "since": str(a.date()), "until": f"close {b.date()}"})
                            continue
                        r, out_d = float(x.Close[b] / x.Close[a] - 1), b
                    done += 1
                    wins += r > 0
                    v["log"].append({"inst": inst, "setup": tag, "in": str(a.date()), "out": str(out_d.date()), "ret_pct": round(100 * r, 2)})
                v["log"].sort(key=lambda t: t["in"], reverse=True)
                v["trades"], v["wins"] = done, wins
    except Exception as e:
        v["error"] = str(e)
    _CACHE.update(t=time.time(), v=v)
    return v
