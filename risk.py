"""
Risk tools: trade journal, loss-limit circuit breaker, weekly digest.

Adapted from tradermonty/claude-trading-skills:
  * drawdown-circuit-breaker: TRADING_ALLOWED / COOLDOWN / HALTED from realized P&L.
    Defaults: 2% daily loss -> HALTED for the day, 3 losses in a row -> COOLDOWN 24h,
    5% weekly drawdown -> HALTED for the week, 8% monthly -> HALTED for the month.
  * weekly-performance-digest + signal-postmortem: weekly win rate, expectancy in R,
    best/worst trade, and how the bot's own levels behaved that week.
  * position-sizer: done in the browser (shares = account * risk% / (entry - stop)).

The bot never places orders. The journal is what YOU enter after your own trades.
"""
from __future__ import annotations

import json
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ET = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parent
JOURNAL = ROOT / "history" / "journal.json"
SETTINGS = ROOT / "history" / "risk_settings.json"
OUTCOMES = ROOT / "history" / "outcomes.csv"
LOCK = threading.Lock()

DEFAULTS = {"account": 10000.0, "risk_pct": 1.0, "max_daily_loss_pct": 2.0, "losing_streak_n": 3,
            "cooldown_hours": 24.0, "weekly_drawdown_pct": 5.0, "monthly_drawdown_pct": 8.0}


def load_settings() -> dict:
    s = dict(DEFAULTS)
    try:
        s.update({k: float(v) for k, v in json.loads(SETTINGS.read_text()).items() if k in DEFAULTS})
    except Exception:
        pass
    return s


def save_settings(new: dict) -> dict:
    s = load_settings()
    for k, v in new.items():
        if k in DEFAULTS:
            v = float(v)
            if not (0 < v < 1e9):
                raise ValueError(f"{k} must be positive")
            s[k] = v
    with LOCK:
        SETTINGS.write_text(json.dumps(s, indent=1))
    return s


def load_journal() -> list[dict]:
    try:
        return json.loads(JOURNAL.read_text())
    except Exception:
        return []


def _num(x, name, allow_none=False):
    if x in (None, "") and allow_none:
        return None
    v = float(x)
    if v != v or abs(v) > 1e9:
        raise ValueError(f"bad {name}")
    return v


def add_trade(t: dict) -> dict:
    """Fields: symbol, side (long/short), entry, exit, shares, stop (optional), note, when (ISO, optional)."""
    side = str(t.get("side", "long")).lower()
    if side not in ("long", "short"):
        raise ValueError("side must be long or short")
    entry, exit_ = _num(t.get("entry"), "entry"), _num(t.get("exit"), "exit")
    shares = _num(t.get("shares"), "shares")
    stop = _num(t.get("stop"), "stop", allow_none=True)
    sgn = 1 if side == "long" else -1
    pnl = (exit_ - entry) * shares * sgn
    risk_ps = abs(entry - stop) if stop is not None else None
    r = ((exit_ - entry) * sgn / risk_ps) if risk_ps else None
    when = t.get("when") or datetime.now(ET).isoformat(timespec="minutes")
    datetime.fromisoformat(when)
    rec = {"id": int(time.time() * 1000), "when": when, "symbol": str(t.get("symbol", "")).upper()[:12],
           "side": side, "entry": entry, "exit": exit_, "shares": shares, "stop": stop,
           "pnl": round(pnl, 2), "r": round(r, 2) if r is not None else None,
           "note": str(t.get("note", ""))[:300]}
    with LOCK:
        j = load_journal()
        j.append(rec)
        JOURNAL.write_text(json.dumps(j, indent=1))
    return rec


def delete_trade(tid: int) -> None:
    with LOCK:
        j = [x for x in load_journal() if x["id"] != int(tid)]
        JOURNAL.write_text(json.dumps(j, indent=1))


def _dt(x) -> datetime:
    d = datetime.fromisoformat(x["when"])
    return d if d.tzinfo else d.replace(tzinfo=ET)


def circuit_breaker(now: datetime | None = None) -> dict:
    now = now or datetime.now(ET)
    s, j = load_settings(), sorted(load_journal(), key=_dt)
    acct = s["account"]
    today = now.date()
    week0 = today - timedelta(days=today.weekday())
    month0 = today.replace(day=1)
    day_pnl = sum(x["pnl"] for x in j if _dt(x).date() == today)
    wk_pnl = sum(x["pnl"] for x in j if _dt(x).date() >= week0)
    mo_pnl = sum(x["pnl"] for x in j if _dt(x).date() >= month0)
    streak, last_loss = 0, None
    for x in reversed(j):
        if x["pnl"] < 0:
            streak += 1
            last_loss = last_loss or _dt(x)
        else:
            break
    rules = []
    if day_pnl <= -acct * s["max_daily_loss_pct"] / 100:
        rules.append(("HALTED", f"You're down ${-day_pnl:,.0f} today, past your {s['max_daily_loss_pct']:g}% daily limit. Done for today."))
    if wk_pnl <= -acct * s["weekly_drawdown_pct"] / 100:
        rules.append(("HALTED", f"Down ${-wk_pnl:,.0f} this week, past your {s['weekly_drawdown_pct']:g}% weekly limit. Sit out until Monday."))
    if mo_pnl <= -acct * s["monthly_drawdown_pct"] / 100:
        rules.append(("HALTED", f"Down ${-mo_pnl:,.0f} this month, past your {s['monthly_drawdown_pct']:g}% monthly limit. Step back and review."))
    if streak >= s["losing_streak_n"] and last_loss and now - last_loss < timedelta(hours=s["cooldown_hours"]):
        left = timedelta(hours=s["cooldown_hours"]) - (now - last_loss)
        rules.append(("COOLDOWN", f"{streak} losses in a row. Take a break for {left.seconds // 3600 + left.days * 24}h before the next trade."))
    rank = {"TRADING_ALLOWED": 0, "COOLDOWN": 1, "HALTED": 2}
    status = max([r[0] for r in rules] or ["TRADING_ALLOWED"], key=rank.get)
    room = acct * s["max_daily_loss_pct"] / 100 + min(day_pnl, 0)
    return {"status": status, "reasons": [r[1] for r in rules], "day_pnl": round(day_pnl, 2),
            "week_pnl": round(wk_pnl, 2), "month_pnl": round(mo_pnl, 2), "streak": streak,
            "room_today": round(max(room, 0), 2), "risk_per_trade": round(acct * s["risk_pct"] / 100, 2),
            "settings": s}


def _stats(tr: list[dict]) -> dict:
    if not tr:
        return {"n": 0}
    wins = [x for x in tr if x["pnl"] > 0]
    rs = [x["r"] for x in tr if x["r"] is not None]
    return {"n": len(tr), "win_rate": round(len(wins) / len(tr) * 100, 1),
            "pnl": round(sum(x["pnl"] for x in tr), 2),
            "avg_r": round(sum(rs) / len(rs), 2) if rs else None,
            "best": max(tr, key=lambda x: x["pnl"]), "worst": min(tr, key=lambda x: x["pnl"])}


def weekly_digest(today: date | None = None) -> dict:
    today = today or datetime.now(ET).date()
    week0 = today - timedelta(days=today.weekday())
    j = load_journal()
    this = [x for x in j if _dt(x).date() >= week0]
    out = {"week_of": str(week0), "you": _stats(this), "you_all_time": _stats(j)}
    lv = {}
    if OUTCOMES.exists():
        try:
            o = pd.read_csv(OUTCOMES)
            o = o[pd.to_datetime(o["session"]).dt.date >= week0]
            b = lambda c: o[c].astype(str).str.lower().eq("true")
            if len(o):
                lv = {"sessions": int(len(o)),
                      "breakout_hit": int(b("bull_hit").sum()), "breakout_held": int((b("bull_hit") & b("bull_held")).sum()),
                      "breakdown_hit": int(b("bear_hit").sum()), "breakdown_held": int((b("bear_hit") & b("bear_held")).sum()),
                      "up_target_hit": int(b("bull_t1_hit").sum()), "down_target_hit": int(b("bear_t1_hit").sum())}
        except Exception:
            pass
    out["levels"] = lv
    tips = []
    y = out["you"]
    if y.get("n", 0) >= 3 and y.get("avg_r") is not None and y["avg_r"] < 0:
        tips.append("Your average trade lost money this week. Check whether you're moving stops or taking trades before a level confirms.")
    if y.get("n", 0) >= 10:
        tips.append("10+ trades in a week. Overtrading is the most common way a fine plan loses money.")
    if lv.get("breakout_hit", 0) + lv.get("breakdown_hit", 0) >= 3:
        held = lv["breakout_held"] + lv["breakdown_held"]
        tot = lv["breakout_hit"] + lv["breakdown_hit"]
        tips.append(f"This week {held} of {tot} level breaks held into the close. "
                    + ("Breaks were following through." if held / tot >= 0.5 else "Most breaks faded: waiting for the 2-candle confirmation mattered."))
    out["tips"] = tips
    return out
