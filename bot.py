#!/usr/bin/env python
"""
Market Levels Bot
=================
Researches a ticker (price structure, options positioning, futures, forex, VIX,
yields, news, economic calendar) and builds a game plan for the next open:
key levels, a scored bias, and if-then break/hold scenarios. In daemon mode it
runs 24/7: overnight macro/news scans, pre-market plans, live level alerts
during the session, and an after-close recap that grades its own calls.

Usage:
  python bot.py plan SPY QQQ     one-shot game plan for the next open
  python bot.py watch SPY        live level alerts (market hours)
  python bot.py run              24/7 daemon (uses config.json)
  python bot.py recap            grade today's plans now
  python bot.py stats            track record of past plans

Not financial advice. The bias score is a rule-based heuristic; check
`python bot.py stats` before trusting it with money.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
import time
import traceback
from dataclasses import dataclass, field
from datetime import date, datetime, time as dtime, timedelta
from pathlib import Path
from urllib.parse import quote_plus
from zoneinfo import ZoneInfo

import feedparser
import numpy as np
import pandas as pd
import requests
import yfinance as yf
from rich.console import Console

import confluences
import gamma
import monthend
import dipbuy
import lever3x
import ict
import bounce_watch
import dayrange
import odte
import openmodel
import openplan
import stocksignals
import regime
import risk
import signals
from rich.markdown import Markdown

ROOT = Path(__file__).resolve().parent
REPORTS = ROOT / "reports"
HISTORY = ROOT / "history"
LOGS = ROOT / "logs"
for _d in (REPORTS, HISTORY, LOGS):
    _d.mkdir(exist_ok=True)

ET = ZoneInfo("America/New_York")
console = Console()

DEFAULT_CFG = {
    "tickers": ["SPY"],
    "plan_times_et": ["08:00", "09:25"],
    "recap_time_et": "16:10",
    "sunday_plan_time_et": "18:30",
    "watch_interval_sec": 60,
    "overnight_scan_min": 30,
    "confirm_bars": 2,
    "break_buffer_atr": 0.03,
    "futures_alert_pct": 0.5,
    "vix_alert_pct": 8,
    "news_lookback_hours": 36,
    "alerts": {"sound": True, "ntfy_topic": "", "discord_webhook": ""},
}


def load_cfg() -> dict:
    cfg = json.loads(json.dumps(DEFAULT_CFG))
    p = ROOT / "config.json"
    if p.exists():
        user = json.loads(p.read_text(encoding="utf-8"))
        alerts = {**cfg["alerts"], **user.get("alerts", {})}
        cfg.update(user)
        cfg["alerts"] = alerts
    return cfg


CFG = load_cfg()

# NYSE full-day closures
HOLIDAYS = {
    date(2026, 1, 1), date(2026, 1, 19), date(2026, 2, 16), date(2026, 4, 3),
    date(2026, 5, 25), date(2026, 6, 19), date(2026, 7, 3), date(2026, 9, 7),
    date(2026, 11, 26), date(2026, 12, 25),
    date(2027, 1, 1), date(2027, 1, 18), date(2027, 2, 15), date(2027, 3, 26),
    date(2027, 5, 31), date(2027, 6, 18), date(2027, 7, 5), date(2027, 9, 6),
    date(2027, 11, 25), date(2027, 12, 24),
}

INDEX_ETFS = {
    "SPY": "S&P 500 stock market", "QQQ": "Nasdaq stock market",
    "IWM": "Russell 2000 small caps", "DIA": "Dow Jones stock market",
}

MACRO = {
    "ES=F": "S&P 500 futures", "NQ=F": "Nasdaq futures", "YM=F": "Dow futures",
    "RTY=F": "Russell futures", "^VIX": "VIX", "DX-Y.NYB": "Dollar index (DXY)",
    "^TNX": "10Y yield", "EURUSD=X": "EUR/USD", "USDJPY=X": "USD/JPY",
    "GBPUSD=X": "GBP/USD", "CL=F": "Crude oil", "GC=F": "Gold", "BTC-USD": "Bitcoin",
}

BULL_WORDS = [
    "beat", "beats", "surge", "surges", "soar", "soars", "rally", "rallies", "record high",
    "upgrade", "upgrades", "raises", "raised guidance", "strong", "growth", "gain", "gains",
    "jump", "jumps", "rebound", "rate cut", "rate cuts", "cooling inflation", "cools",
    "approval", "approved", "buyback", "outperform", "bullish", "higher", "rises", "climbs",
    "optimism", "deal", "eases", "easing", "dovish", "soft landing", "boost",
]
BEAR_WORDS = [
    "miss", "misses", "plunge", "plunges", "slump", "slumps", "fall", "falls", "drop", "drops",
    "downgrade", "downgrades", "cuts guidance", "weak", "weaker", "recession", "layoffs",
    "tariff", "tariffs", "sell-off", "selloff", "hot inflation", "hawkish", "probe", "lawsuit",
    "warning", "warns", "crash", "fears", "slows", "slowdown", "bearish", "lower", "tumbles",
    "sinks", "slides", "war", "default", "shutdown", "rate hike", "sticky inflation", "worst",
]
MOVER_WORDS = [
    "fed", "powell", "fomc", "cpi", "inflation", "jobs", "payrolls", "tariff", "war", "rate",
    "treasury", "yields", "recession", "gdp", "earnings", "guidance", "sanction", "opec",
]


# --------------------------------------------------------------------------- utils
def now_et() -> datetime:
    return datetime.now(ET)


def is_trading_day(d: date) -> bool:
    return d.weekday() < 5 and d not in HOLIDAYS


def in_rth(n: datetime) -> bool:
    return is_trading_day(n.date()) and dtime(9, 30) <= n.time() < dtime(16, 0)


def xsp_hours(n: datetime) -> bool:
    """Cboe XSP options: regular 9:30-4:15, plus the overnight session 8:15 pm-9:25 am that leads into a trading day."""
    t, d = n.time(), n.date()
    if is_trading_day(d) and dtime(9, 30) <= t < dtime(16, 15):
        return True
    if t >= dtime(20, 15):
        return is_trading_day(d + timedelta(days=1))
    return t < dtime(9, 25) and is_trading_day(d)


def session_start(n: datetime, sym: str) -> datetime:
    """Where today's bars start: 9:30 for stocks; for XSP outside regular hours, last night's 8:15 pm open."""
    if sym == "XSP" and not in_rth(n):
        d = n.date() if n.time() >= dtime(20, 15) else n.date() - timedelta(days=1)
        return datetime.combine(d, dtime(20, 15), tzinfo=ET)
    return datetime.combine(n.date(), dtime(9, 30), tzinfo=ET)


def next_session(n: datetime) -> date:
    d = n.date()
    if is_trading_day(d) and n.time() < dtime(16, 0):
        return d
    d += timedelta(days=1)
    while not is_trading_day(d):
        d += timedelta(days=1)
    return d


def clamp(x: float, lo: float = -1.0, hi: float = 1.0) -> float:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return 0.0
    return max(lo, min(hi, x))


def fmt(x: float | None, nd: int = 2) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{x:,.{nd}f}"


def pct(x: float | None) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{x * 100:+.2f}%"


def rate(x: float | None) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{x * 100:.0f}%"


def hist(sym: str, period: str, interval: str, prepost: bool = False) -> pd.DataFrame:
    if sym == "XSP":
        return _xsp(period, interval)
    for _ in range(3 if time.time() > _STALE_UNTIL[0] else 0):
        try:
            df = yf.Ticker(sym).history(period=period, interval=interval,
                                        prepost=prepost, auto_adjust=False)
            if df is not None and not df.empty:
                if df.index.tz is None:
                    df.index = df.index.tz_localize("UTC")
                df.index = df.index.tz_convert(ET)
                return df[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
        except Exception:
            pass
        time.sleep(2)
    out = _hist_fresh(sym, period, interval, prepost)
    if not out.empty and time.time() > _STALE_UNTIL[0]:
        _STALE_UNTIL[0] = time.time() + 600     # in-process session is stale but a fresh one works: skip the slow retries for 10 min
    return out


_STALE_UNTIL = [0.0]


_FRESH_SRC = (
    "import sys,yfinance as yf\n"
    "s,p,i,pp=sys.argv[1:5]\n"
    "d=yf.Ticker(s).history(period=p,interval=i,prepost=pp=='1',auto_adjust=False)\n"
    "sys.stdout.write(d.to_json(orient='split',date_format='iso',date_unit='s'))\n"
)


def _hist_fresh(sym: str, period: str, interval: str, prepost: bool) -> pd.DataFrame:
    """The long-running process's Yahoo session sometimes goes stale; a fresh process still works."""
    import subprocess, tempfile, io
    try:
        out = subprocess.run([sys.executable, "-c", _FRESH_SRC, sym, period, interval, "1" if prepost else "0"],
                             capture_output=True, text=True, timeout=60, cwd=tempfile.gettempdir()).stdout
        df = pd.read_json(io.StringIO(out), orient="split")
        if df.empty:
            return pd.DataFrame()
        df.index = pd.to_datetime(df.index, utc=True).tz_convert(ET)
        return df[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
    except Exception:
        return pd.DataFrame()


def overnight_hours(n: datetime) -> bool:
    """Overnight stock session (Blue Ocean / Robinhood 24 Hour Market): 8 pm-4 am ET into a trading day."""
    t = n.time()
    return (t >= dtime(20, 0) and is_trading_day(n.date() + timedelta(days=1))) or (t < dtime(4, 0) and is_trading_day(n.date()))


def _alpaca_keys() -> tuple[str, str] | None:
    """The user's own Alpaca keys from their Windows user environment (never logged or sent anywhere but Alpaca)."""
    import os
    kid, sec = os.environ.get("APCA_API_KEY_ID"), os.environ.get("APCA_API_SECRET_KEY")
    if not (kid and sec) and sys.platform == "win32":    # set after the bot started: read them fresh
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                kid, sec = winreg.QueryValueEx(k, "APCA_API_KEY_ID")[0], winreg.QueryValueEx(k, "APCA_API_SECRET_KEY")[0]
        except OSError:
            return None
    return (kid, sec) if kid and sec else None


def overnight_quote(sym: str) -> dict:
    """Alpaca's free overnight feed: live indicative bid/ask for the 8 pm-4 am session."""
    if not overnight_hours(now_et()):
        return {"error": "closed"}
    keys = _alpaca_keys()
    if not keys:
        return {"error": "nokeys"}
    try:
        r = requests.get("https://data.alpaca.markets/v2/stocks/quotes/latest", params={"symbols": sym, "feed": "overnight"},
                         headers={"APCA-API-KEY-ID": keys[0], "APCA-API-SECRET-KEY": keys[1]}, timeout=8)
        if r.status_code in (401, 403):
            return {"error": "badkeys"}
        qt = (r.json().get("quotes") or {}).get(sym) or {}
        bid, ask = qt.get("bp") or 0, qt.get("ap") or 0
        if not (bid and ask):
            return {"error": "noquote"}
        return {"symbol": sym, "price": round((bid + ask) / 2, 4), "bid": bid, "ask": ask, "t": qt.get("t")}
    except Exception as e:
        return {"error": f"fetch: {type(e).__name__}"}


_XSP_BASIS: dict = {}


def _xsp(period: str, interval: str) -> pd.DataFrame:
    """XSP = S&P 500 / 10. The index has no overnight prices, so use S&P futures (ES, ~23 h a day)
    minus the futures-vs-index gap at the last cash-market bar, divided by 10."""
    es = hist("ES=F", period, interval)
    if es.empty:
        return es
    key = now_et().strftime("%Y-%m-%d %H")            # gap recomputed hourly (moves a little each day, jumps at the quarterly roll)
    if key not in _XSP_BASIS:
        s5, e5 = hist("^GSPC", "5d", "5m"), hist("ES=F", "5d", "5m")
        gap = (e5["Close"] - s5["Close"]).dropna()           # both on the same 5-min stamps, regular hours only
        gap = gap[gap.index.date == gap.index[-1].date()] if len(gap) else gap
        basis = float(gap.median()) if len(gap) else 0.0    # median: single bars swing ~10 points
        _XSP_BASIS.clear(); _XSP_BASIS[key] = basis
    out = es.copy()
    for c in ("Open", "High", "Low", "Close"):
        out[c] = (es[c] - _XSP_BASIS[key]) / 10
    if interval == "1d":                               # finished days: the real index (what XSP settles on); futures only for today's session
        spx = hist("^GSPC", period, "1d")
        out.index = out.index.normalize(); spx.index = spx.index.normalize()
        both = out.index.intersection(spx.index)
        out.loc[both, ["Open", "High", "Low", "Close"]] = spx.loc[both, ["Open", "High", "Low", "Close"]].values / 10
        out = pd.concat([out, spx.loc[spx.index.difference(out.index), ["Open", "High", "Low", "Close", "Volume"]].assign(
            **{c: spx.loc[spx.index.difference(out.index), c] / 10 for c in ("Open", "High", "Low", "Close")})]).sort_index()
        out = out[[is_trading_day(d.date()) for d in out.index]]   # Yahoo dates the Sunday-night futures session as Sunday
    return out


def log_line(name: str, text: str) -> None:
    with open(LOGS / name, "a", encoding="utf-8") as f:
        f.write(f"{now_et():%Y-%m-%d %H:%M:%S} ET | {text}\n")


ALERTS_JSON = LOGS / "alerts.json"


def read_alerts(limit: int = 60) -> list[dict]:
    try:
        return json.loads(ALERTS_JSON.read_text(encoding="utf-8"))[-limit:][::-1]
    except Exception:
        return []


def alert(title: str, msg: str, level: str = "info", sym: str | None = None) -> None:
    color = {"bull": "green", "bear": "red", "warn": "yellow"}.get(level, "cyan")
    console.print(f"[bold {color}]>> {title}[/] {msg}")
    log_line("alerts.log", f"{title} | {msg}")
    try:
        items = json.loads(ALERTS_JSON.read_text(encoding="utf-8")) if ALERTS_JSON.exists() else []
    except Exception:
        items = []
    items.append({"t": now_et().isoformat(), "title": title, "msg": msg, "level": level, "symbol": sym})
    ALERTS_JSON.write_text(json.dumps(items[-300:]), encoding="utf-8")
    a = CFG["alerts"]
    if a.get("sound") and sys.platform == "win32" and title.endswith(")") and " news (" in title:   # only bullish/bearish news rings
        try:
            import winsound
            winsound.Beep(1200 if level == "bull" else 600 if level == "bear" else 900, 250)
        except Exception:
            pass
    if level in ("bull", "bear") and sym:
        try:
            cb = risk.circuit_breaker()
            if cb["status"] != "TRADING_ALLOWED":
                msg += f" NOTE: your loss limit says {cb['status'].replace('_', ' ').lower()}: no new trades."
        except Exception:
            pass
    text = f"{title}\n{msg}"
    if a.get("ntfy_topic"):
        try:
            requests.post(f"https://ntfy.sh/{a['ntfy_topic']}", data=text.encode("utf-8"),
                          headers={"Title": title[:200]}, timeout=10)
        except Exception:
            pass
    if a.get("discord_webhook"):
        try:
            requests.post(a["discord_webhook"], json={"content": f"**{title}**\n{msg}"[:1900]}, timeout=10)
        except Exception:
            pass


# --------------------------------------------------------------------------- research
_cache: dict[str, tuple[float, object]] = {}


def cached(key: str, ttl: float, fn):
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    val = fn()
    if val:
        _cache[key] = (time.time(), val)
    return val


def macro_snapshot() -> dict:
    def _get():
        out = {}
        for sym, name in MACRO.items():
            d = hist(sym, "10d", "1d")
            if len(d) < 2:
                continue
            last, prev = float(d["Close"].iloc[-1]), float(d["Close"].iloc[-2])
            out[sym] = {"name": name, "last": last, "chg": last / prev - 1}
        return out
    return cached("macro", 300, _get)


def econ_calendar() -> list[dict]:
    """ForexFactory weekly calendar (forex / macro events)."""
    def _get():
        raw = []
        for wk in ("thisweek", "nextweek"):
            try:
                r = requests.get(f"https://nfs.faireconomy.media/ff_calendar_{wk}.json",
                                 timeout=15, headers={"User-Agent": "Mozilla/5.0"})
                if r.ok:
                    raw += r.json()
            except Exception:
                pass
        seen, out = set(), []
        for e in raw:
            try:
                t = datetime.fromisoformat(e["date"]).astimezone(ET)
            except Exception:
                continue
            k = (t, e.get("title"), e.get("country"))
            if k in seen:
                continue
            seen.add(k)
            out.append({"time": t, "title": e.get("title", ""), "country": e.get("country", ""),
                        "impact": e.get("impact", ""), "forecast": e.get("forecast", ""),
                        "previous": e.get("previous", "")})
        return sorted(out, key=lambda x: x["time"])
    return cached("ffcal", 3600, _get) or []


def headline_sentiment(title: str) -> float:
    t = f" {title.lower()} "
    pos = sum(1 for w in BULL_WORDS if f" {w}" in t)
    neg = sum(1 for w in BEAR_WORDS if f" {w}" in t)
    return 0.0 if pos + neg == 0 else (pos - neg) / (pos + neg)


def gnews(query: str, hours: int) -> list[dict]:
    url = (f"https://news.google.com/rss/search?q={quote_plus(query)}+when:{max(1, hours // 24)}d"
           f"&hl=en-US&gl=US&ceid=US:en")
    out = []
    try:
        feed = feedparser.parse(requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"}).content)
        for e in feed.entries[:25]:
            try:
                t = datetime(*e.published_parsed[:6], tzinfo=ZoneInfo("UTC")).astimezone(ET)
            except Exception:
                t = None
            src = getattr(getattr(e, "source", None), "title", "") if hasattr(e, "source") else ""
            out.append({"title": e.title, "time": t, "source": src, "link": e.link})
    except Exception:
        pass
    return out


def yf_news(sym: str) -> list[dict]:
    out = []
    try:
        for item in yf.Ticker(sym).news or []:
            c = item.get("content", item)
            title = c.get("title")
            if not title:
                continue
            ts = c.get("pubDate") or c.get("providerPublishTime")
            try:
                t = (datetime.fromtimestamp(ts, ET) if isinstance(ts, (int, float))
                     else datetime.fromisoformat(str(ts).replace("Z", "+00:00")).astimezone(ET))
            except Exception:
                t = None
            prov = c.get("provider", {})
            src = prov.get("displayName", "") if isinstance(prov, dict) else c.get("publisher", "")
            link = (c.get("canonicalUrl") or {}).get("url", "") if isinstance(c.get("canonicalUrl"), dict) else c.get("link", "")
            out.append({"title": title, "time": t, "source": src, "link": link})
    except Exception:
        pass
    return out


def news_for(sym: str) -> list[dict]:
    hours = CFG["news_lookback_hours"]

    def _get():
        items = [] if sym in INDEX_ETFS else yf_news(sym)
        q = INDEX_ETFS.get(sym, f"{sym} stock")
        items += gnews(q, hours)
        items += gnews("Federal Reserve OR inflation OR tariffs markets", hours)
        items += gnews("forex dollar yen euro", hours)
        cutoff = now_et() - timedelta(hours=hours)
        seen, out = set(), []
        for it in items:
            key = it["title"][:70].lower()
            if key in seen or (it["time"] and it["time"] < cutoff):
                continue
            seen.add(key)
            it["sent"] = headline_sentiment(it["title"])
            it["mover"] = any(w in it["title"].lower() for w in MOVER_WORDS)
            out.append(it)
        out.sort(key=lambda x: x["time"] or cutoff, reverse=True)
        return out
    return cached(f"news:{sym}", 900, _get) or []


def options_data(sym: str, price: float, session: date) -> dict | None:
    try:
        tk = yf.Ticker(sym)
        exps = [e for e in tk.options if date.fromisoformat(e) >= session]
    except Exception:
        return None
    if not exps:
        return None
    chains = []
    for e in exps[:3]:
        try:
            ch = tk.option_chain(e)
            chains.append((e, ch.calls.fillna(0), ch.puts.fillna(0)))
        except Exception:
            continue
    if not chains:
        return None
    e0, c0, p0 = chains[0]

    def mid(df, k):
        r = df[df.strike == k]
        if r.empty:
            return np.nan
        r = r.iloc[0]
        return (r.bid + r.ask) / 2 if r.bid > 0 and r.ask > 0 else r.lastPrice

    k_atm = float(c0.strike.iloc[(c0.strike - price).abs().argmin()])
    straddle = mid(c0, k_atm) + mid(p0, k_atm)
    days = max(1, int(np.busday_count(session, date.fromisoformat(e0))) + 1)
    em_1d = straddle / math.sqrt(days) if straddle and not math.isnan(straddle) else np.nan

    lo, hi = price * 0.94, price * 1.06
    calls = pd.concat([c for _, c, _ in chains]).groupby("strike")["openInterest"].sum()
    puts = pd.concat([p for _, _, p in chains]).groupby("strike")["openInterest"].sum()
    ca = calls[(calls.index > price) & (calls.index <= hi)]
    pb = puts[(puts.index < price) & (puts.index >= lo)]
    call_wall = float(ca.idxmax()) if not ca.empty and ca.max() > 0 else None
    put_wall = float(pb.idxmax()) if not pb.empty and pb.max() > 0 else None

    strikes = sorted(set(c0.strike) | set(p0.strike))
    strikes = [s for s in strikes if price * 0.9 <= s <= price * 1.1]
    pain = {s: float((c0.openInterest * (s - c0.strike).clip(lower=0)).sum()
                     + (p0.openInterest * (p0.strike - s).clip(lower=0)).sum()) for s in strikes}
    max_pain = min(pain, key=pain.get) if pain and max(pain.values()) > 0 else None
    pcr = float(puts.sum() / calls.sum()) if calls.sum() > 0 else np.nan
    return {"expiry": e0, "atm": k_atm, "straddle": straddle, "em_1d": em_1d,
            "call_wall": call_wall, "put_wall": put_wall, "max_pain": max_pain, "pcr": pcr,
            "call_wall_oi": int(ca.max()) if call_wall else 0, "put_wall_oi": int(pb.max()) if put_wall else 0}


# --------------------------------------------------------------------------- levels
@dataclass
class Zone:
    price: float
    labels: list[str] = field(default_factory=list)
    strength: float = 0.0

    def name(self) -> str:
        return f"{self.price:,.2f} ({' + '.join(self.labels)})"


LABELS = {
    "PDH": "yesterday's high", "PDL": "yesterday's low", "PDC": "yesterday's close",
    "pVWAP": "yesterday's average price", "ON-High": "overnight high", "ON-Low": "overnight low",
    "OB+": "ICT bullish order block", "OB-": "ICT bearish order block", "EQH": "ICT equal highs (buy-side liquidity)",
    "EQL": "ICT equal lows (sell-side liquidity)", "EQ": "ICT equilibrium (50%)", "OTE62": "ICT OTE 62%", "OTE70.5": "ICT OTE 70.5%",
    "OTE79": "ICT OTE 79%", "NWOG": "ICT new-week opening gap", "NWOG-CE": "ICT NWOG midpoint", "NDOG": "ICT new-day opening gap",
    "NDOG-CE": "ICT NDOG midpoint", "830-Open": "ICT 8:30 open", "iFVG+": "ICT 15m bullish FVG", "iFVG-": "ICT 15m bearish FVG",
    "pPOC": "yesterday's most-traded price", "pVAH": "top of yesterday's busy zone", "pVAL": "bottom of yesterday's busy zone",
    "wVWAP": "this week's average price (anchored VWAP)", "VWAP": "today's average price (VWAP)", "Open": "today's open",
    "PWH": "last week's high", "PWL": "last week's low", "PMH": "last month's high", "PML": "last month's low",
    "52wH": "52-week high", "52wL": "52-week low", "FVG+": "unfilled daily gap (support)", "FVG-": "unfilled daily gap (resistance)",
    "5d-POC": "most-traded price this week", "VAH": "top of this week's busy zone",
    "VAL": "bottom of this week's busy zone", "Pivot": "pivot point", "R1": "resistance 1",
    "R2": "resistance 2", "S1": "support 1", "S2": "support 2", "Cam-H3": "intraday reversal level",
    "Cam-L3": "intraday reversal level", "Cam-H4": "intraday breakout level",
    "Cam-L4": "intraday breakdown level", "5d-High": "5-day high", "5d-Low": "5-day low",
    "SMA20": "20-day average", "SMA50": "50-day average", "SMA200": "200-day average",
    "Round": "round number", "CallWall": "big options ceiling", "PutWall": "big options floor",
    "MaxPain": "options magnet price", "EM-High": "top of expected range",
    "EM-Low": "bottom of expected range", "HOD": "today's high", "LOD": "today's low",
    "OR-High": "first-15-min high", "OR-Low": "first-15-min low", "ext": "extension",
    "Asia-High": "ICT Asian-session high", "Asia-Low": "ICT Asian-session low",
    "London-High": "ICT London-session high", "London-Low": "ICT London-session low",
    "Midnight-Open": "ICT midnight open", "FVG": "ICT fair value gap",
    "Prev-Week-High": "last week's high", "Prev-Week-Low": "last week's low",
    "GammaFlip": "options gamma flip", "GammaWall+": "options gamma magnet",
    "GammaWall-": "options gamma accelerator",
}


def money(x: float | None) -> str:
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"${x:,.2f}"


def plain(z: "Zone", n: int = 3) -> str:
    out: list[str] = []
    for l in z.labels:
        name = LABELS.get(l, l)
        if name not in out:
            out.append(name)
    return ", ".join(out[:n])


def jclean(o):
    """Make data JSON-safe (no NaN, numpy types, dates)."""
    if isinstance(o, dict):
        return {k: jclean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jclean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if math.isnan(float(o)) else round(float(o), 4)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (datetime, date)):
        return o.isoformat()
    return o


def mood_of(score: float) -> tuple[str, str]:
    """score = (calibrated chance of an up close - 50%) x 200."""
    if score >= 40:
        return "up", "Strongly leaning UP"
    if score >= 24:
        return "up", "Leaning UP"
    if score >= 12:
        return "up", "Slight lean UP"
    if score <= -40:
        return "down", "Strongly leaning DOWN"
    if score <= -24:
        return "down", "Leaning DOWN"
    if score <= -12:
        return "down", "Slight lean DOWN"
    return "neutral", "Unsure today: levels only"


def fvg_edges(dd: pd.DataFrame, ref: float, atr: float, lookback: int = 40) -> list[tuple[float, str, float]]:
    """Unfilled daily fair value gaps (3-candle gaps) within 2 ATR of price: their edges as levels."""
    out = []
    x = dd.iloc[-lookback:]
    h, l = x["High"].to_numpy(), x["Low"].to_numpy()
    for i in range(2, len(x)):
        for top, bot, lab in ((l[i], h[i - 2], "FVG+"), (l[i - 2], h[i], "FVG-")):
            if top > bot:
                after = x.iloc[i + 1:]
                filled = (after["Low"] <= bot).any() if lab == "FVG+" else (after["High"] >= top).any()
                if not filled and min(abs(top - ref), abs(bot - ref)) <= 2 * atr:
                    out += [(float(top), lab, 1), (float(bot), lab, 1)]
    return out[-8:]


def profile_bins(rth: pd.DataFrame, n: int = 48) -> dict | None:
    """Volume-at-price histogram (5 sessions) for the website's profile panel."""
    if rth.empty or rth["Volume"].sum() == 0:
        return None
    lo, hi = float(rth["Low"].min()), float(rth["High"].max())
    if hi <= lo:
        return None
    edges = np.linspace(lo, hi, n + 1)
    vol = np.zeros(n)
    for (_, r) in rth[["High", "Low", "Volume"]].iterrows():            # spread each bar's volume over its range
        a = np.clip(np.searchsorted(edges, r["Low"], "right") - 1, 0, n - 1)
        b = np.clip(np.searchsorted(edges, r["High"], "right") - 1, 0, n - 1)
        vol[a:b + 1] += r["Volume"] / (b - a + 1)
    i = int(vol.argmax()); lo_i = hi_i = i; acc = vol[i]
    while acc < 0.7 * vol.sum() and (lo_i > 0 or hi_i < n - 1):
        up = vol[hi_i + 1] if hi_i < n - 1 else -1
        dn = vol[lo_i - 1] if lo_i > 0 else -1
        if up >= dn:
            hi_i += 1; acc += up
        else:
            lo_i -= 1; acc += dn
    mids = (edges[:-1] + edges[1:]) / 2
    return {"price": [round(float(x), 2) for x in mids], "vol": [round(float(v)) for v in vol],
            "poc": round(float(mids[i]), 2), "vah": round(float(edges[hi_i + 1]), 2), "val": round(float(edges[lo_i]), 2),
            "days": int(len(set(rth.index.date)))}


def volume_profile(rth: pd.DataFrame, bin_size: float):
    if rth.empty or rth["Volume"].sum() == 0:
        return None
    tp = (rth["High"] + rth["Low"] + rth["Close"]) / 3
    bins = np.floor(tp / bin_size) * bin_size
    vp = rth["Volume"].groupby(bins).sum().sort_index()
    idx = list(vp.index)
    i = int(np.argmax(vp.values))
    lo = hi = i
    acc, target = vp.iloc[i], 0.7 * vp.sum()
    while acc < target and (lo > 0 or hi < len(idx) - 1):
        up = vp.iloc[hi + 1] if hi < len(idx) - 1 else -1
        dn = vp.iloc[lo - 1] if lo > 0 else -1
        if up >= dn:
            hi += 1
            acc += up
        else:
            lo -= 1
            acc += dn
    return idx[i] + bin_size / 2, idx[hi] + bin_size, idx[lo]


def rsi(close: pd.Series, n: int = 14) -> float:
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = up / dn.replace(0, np.nan)
    return float(100 - 100 / (1 + rs.iloc[-1]))


def cluster(levels: list[tuple[float, str, float]], tol: float) -> list[Zone]:
    levels = sorted((l for l in levels if l[0] and not math.isnan(l[0])), key=lambda x: x[0])
    zones: list[Zone] = []
    group: list[tuple[float, str, float]] = []
    for lv in levels:
        if group and lv[0] - group[0][0] > tol:
            zones.append(_mk_zone(group))
            group = []
        group.append(lv)
    if group:
        zones.append(_mk_zone(group))
    return zones


def _mk_zone(g):
    w = sum(x[2] for x in g)
    return Zone(price=sum(x[0] * x[2] for x in g) / w, labels=[x[1] for x in g], strength=w)


LEVEL_WEIGHTS = HISTORY / "level_weights.json"
SUITE_ALIAS = {"Prev-Week-High": "PW-High", "Prev-Week-Low": "PW-Low", "OR-High": "OR15-High", "OR-Low": "OR15-Low"}


SUITE = HISTORY / "suite_results.json"


CHOPPY = HISTORY / "choppy_results.json"


def day_type(prev_range_x: float, vix: float) -> dict:
    """Breakout-friendly vs choppy, from backtest_suite.py: after a wide day (>1.2x ATR) and/or with
    VIX > 20, level breaks failed more often on S&P and Nasdaq, in both the train and the unseen years."""
    k = int(prev_range_x > 1.2) + int(vix > 20)
    try:
        res = json.loads(CHOPPY.read_text())
        cells = [res[s][sp][str(k)] for s in ("SPX", "NDX") for sp in ("train", "test")]
        calm = [res[s][sp]["0"] for s in ("SPX", "NDX") for sp in ("train", "test")]
        f = sum(c["failed"] * c["n"] for c in cells) / sum(c["n"] for c in cells)
        f0 = sum(c["failed"] * c["n"] for c in calm) / sum(c["n"] for c in calm)
    except Exception:
        f = f0 = None
    why = []
    if prev_range_x > 1.2:
        why.append(f"yesterday's range was wide ({prev_range_x:.1f}x normal)")
    if vix > 20:
        why.append(f"VIX is {vix:.0f}")
    if k == 0:
        label, text = "Breakout-friendly", "Normal conditions: yesterday was an ordinary-size day and VIX is under 20."
    elif k == 1:
        label, text = "Mixed", f"One choppy sign: {why[0]}. Level breaks failed a bit more often in conditions like this."
    else:
        label, text = "Choppy", f"Choppy conditions: {' and '.join(why)}. Level breaks often failed on days like this. Wait for a retest or treat breaks with suspicion."
    if f is not None and k:
        text += f" (Tested: breaks got stopped out {f:.0f}% of the time vs {f0:.0f}% on normal days.)"
    elif f is not None:
        text += f" (Tested: breaks got stopped out about {f0:.0f}% of the time on days like this, the lowest of any condition.)"
    return {"level": k, "label": label, "text": text, "failed": f, "failed_calm": f0}


def gap_note(gap_pts: float, atr: float) -> str | None:
    """Same-day gap-fill odds for a gap this size (SPY daily since 1994, from backtest_suite.py)."""
    try:
        gaps = json.loads(SUITE.read_text())["daily"]["gaps"]
    except Exception:
        return None
    gx = gap_pts / atr if atr else 0
    for g in gaps:
        lo, hi = (float(x) for x in g["gap_atr"].split(" to "))
        if lo <= gx < hi and "test" in g and "train" in g:
            n = g["test"]["n"] + g["train"]["n"]
            fill = (g["test"]["fill"] * g["test"]["n"] + g["train"]["fill"] * g["train"]["n"]) / n
            if abs(gx) < 0.2:
                return (f"Today opens about flat vs yesterday's close ({gx:+.1f}x a normal day's range). Over 30 years, "
                        f"SPY traded back through yesterday's close on {fill:.0f}% of days like this.")
            return (f"Today's gap is {'up' if gx > 0 else 'down'} {abs(gx):.1f}x a normal day's range. Over 30 years "
                    f"({n:,} similar SPY days), a gap this size filled back to yesterday's close the same day {fill:.0f}% of the time.")
    return None


def tested_weights(levels: list[tuple[float, str, float]]) -> list[tuple[float, str, float]]:
    """Replace hand-picked level weights with ones earned in backtest_suite.py (bounce rate vs random
    levels on 1000 days of S&P and Nasdaq). Level types the suite didn't test keep their weight."""
    try:
        w = json.loads(LEVEL_WEIGHTS.read_text())
    except Exception:
        return levels
    out = []
    for p, name, wt in levels:
        t = w.get(SUITE_ALIAS.get(name, name))
        out.append((p, name, t["weight"] if t else wt))
    return out


def break_stats(d: pd.DataFrame) -> dict:
    """1y history: how often a break of the prior day's high/low held into the close."""
    d = d.copy()
    d["pH"], d["pL"], d["pC"] = d["High"].shift(), d["Low"].shift(), d["Close"].shift()
    d = d.dropna()
    brk_dn = d[d["Low"] < d["pL"]]
    brk_up = d[d["High"] > d["pH"]]
    gap_up = d[d["Open"] > d["pC"] * 1.003]
    gap_dn = d[d["Open"] < d["pC"] * 0.997]
    r = lambda s, n: (s / n if n else np.nan)
    return {
        "pdl_break_n": len(brk_dn), "pdl_hold": r((brk_dn["Close"] < brk_dn["pL"]).sum(), len(brk_dn)),
        "pdh_break_n": len(brk_up), "pdh_hold": r((brk_up["Close"] > brk_up["pH"]).sum(), len(brk_up)),
        "gapup_n": len(gap_up), "gapup_fill": r((gap_up["Low"] <= gap_up["pC"]).sum(), len(gap_up)),
        "gapdn_n": len(gap_dn), "gapdn_fill": r((gap_dn["High"] >= gap_dn["pC"]).sum(), len(gap_dn)),
        "days": len(d),
    }


# --------------------------------------------------------------------------- plan
def build_plan(sym: str, quiet: bool = False) -> dict:
    n = now_et()
    session = next_session(n)
    daily = hist(sym, "1y", "1d")
    if daily.empty:
        raise RuntimeError(f"No price data for {sym}")
    intra = hist(sym, "5d", "5m", prepost=True)
    dd = daily[daily.index.date < session]
    prior = dd.iloc[-1]
    prior_date = dd.index[-1].date()
    pdh, pdl, pdc = float(prior["High"]), float(prior["Low"]), float(prior["Close"])

    tr = pd.concat([dd["High"] - dd["Low"], (dd["High"] - dd["Close"].shift()).abs(),
                    (dd["Low"] - dd["Close"].shift()).abs()], axis=1).max(axis=1)
    atr = float(tr.rolling(14).mean().iloc[-1])
    atr_before = float(tr.rolling(14).mean().iloc[-2])           # as the suite measured it
    prev_range_x = (pdh - pdl) / atr_before if atr_before else 1.0
    ref = float(intra["Close"].iloc[-1]) if not intra.empty else pdc
    live = in_rth(n)

    levels: list[tuple[float, str, float]] = [
        (pdh, "PDH", 3), (pdl, "PDL", 3), (pdc, "PDC", 2),
    ]
    vwap = None
    if not intra.empty:
        t = intra.index.time
        rth_mask = (t >= dtime(9, 30)) & (t < dtime(16, 0))
        rth = intra[rth_mask]
        prth = rth[rth.index.date == prior_date]
        if not prth.empty and prth["Volume"].sum() > 0:
            vwap = float(((prth["High"] + prth["Low"] + prth["Close"]) / 3 * prth["Volume"]).sum() / prth["Volume"].sum())
            levels.append((vwap, "pVWAP", 2))
        eth_start = datetime.combine(prior_date, dtime(16, 0), ET)
        eth_end = datetime.combine(session, dtime(9, 30), ET)
        eth = intra[(intra.index >= eth_start) & (intra.index < eth_end)]
        if not eth.empty:
            levels += [(float(eth["High"].max()), "ON-High", 2), (float(eth["Low"].min()), "ON-Low", 2)]
        if live:
            today = rth[rth.index.date == session]
            if not today.empty:
                levels += [(float(today["High"].max()), "HOD", 2), (float(today["Low"].min()), "LOD", 2)]
                orng = today[today.index.time < dtime(9, 45)]
                if len(orng) >= 3:
                    levels += [(float(orng["High"].max()), "OR-High", 3), (float(orng["Low"].min()), "OR-Low", 3)]
        vp = volume_profile(rth[rth.index.date < session], max(0.01, round(atr / 25, 2)))
        if vp:
            levels += [(vp[0], "5d-POC", 3), (vp[1], "VAH", 2), (vp[2], "VAL", 2)]
        if not prth.empty and prth["Volume"].sum() > 0:                      # yesterday's own profile
            pv = volume_profile(prth, max(0.01, round(atr / 40, 2)))
            if pv:
                levels += [(pv[0], "pPOC", 2), (pv[1], "pVAH", 1), (pv[2], "pVAL", 1)]
        wk = rth[(rth.index.date >= (session - timedelta(days=session.weekday()))) & (rth.index.date <= session)]
        if not wk.empty and wk["Volume"].sum() > 0:                          # VWAP anchored at this week's open
            levels.append((float(((wk["High"] + wk["Low"] + wk["Close"]) / 3 * wk["Volume"]).sum() / wk["Volume"].sum()), "wVWAP", 2))
        if live:
            td = rth[rth.index.date == session]
            if not td.empty:
                levels.append((float(td["Open"].iloc[0]), "Open", 1))
                if td["Volume"].sum() > 0:
                    levels.append((float(((td["High"] + td["Low"] + td["Close"]) / 3 * td["Volume"]).sum() / td["Volume"].sum()), "VWAP", 3))

    P = (pdh + pdl + pdc) / 3
    rng = pdh - pdl
    levels += [(P, "Pivot", 2), (2 * P - pdl, "R1", 1), (2 * P - pdh, "S1", 1),
               (P + rng, "R2", 1), (P - rng, "S2", 1),
               (pdc + rng * 1.1 / 4, "Cam-H3", 1), (pdc - rng * 1.1 / 4, "Cam-L3", 1),
               (pdc + rng * 1.1 / 2, "Cam-H4", 2), (pdc - rng * 1.1 / 2, "Cam-L4", 2)]
    last5 = dd.iloc[-5:]
    levels += [(float(last5["High"].max()), "5d-High", 2), (float(last5["Low"].min()), "5d-Low", 2)]
    wkd = dd.groupby(dd.index.to_period("W-FRI"))                         # prior full week / month
    if len(wkd) >= 2:
        pw = list(wkd)[-2][1] if dd.index[-1].to_period("W-FRI") == pd.Timestamp(session).to_period("W-FRI") else list(wkd)[-1][1]
        levels += [(float(pw["High"].max()), "PWH", 2), (float(pw["Low"].min()), "PWL", 2)]
    mo = dd.groupby(dd.index.to_period("M"))
    if len(mo) >= 2:
        pm = list(mo)[-2][1] if dd.index[-1].to_period("M") == pd.Timestamp(session).to_period("M") else list(mo)[-1][1]
        levels += [(float(pm["High"].max()), "PMH", 2), (float(pm["Low"].min()), "PML", 2)]
    y_hi, y_lo = float(dd["High"].max()), float(dd["Low"].min())
    if abs(y_hi - ref) <= 3 * atr:
        levels.append((y_hi, "52wH", 3))
    if abs(y_lo - ref) <= 3 * atr:
        levels.append((y_lo, "52wL", 3))
    for g in fvg_edges(dd, ref, atr):
        levels.append(g)
    sma = {k: float(dd["Close"].rolling(k).mean().iloc[-1]) for k in (20, 50, 200) if len(dd) >= k}
    for k, v in sma.items():
        levels.append((v, f"SMA{k}", 2 if k != 20 else 1))
    step = 10 if ref > 500 else 5 if ref > 100 else 1 if ref > 20 else 0.5
    base = math.floor(ref / step) * step
    for m in (-1, 0, 1, 2):
        levels.append((base + m * step, "Round", 1))

    opt = options_data(sym, ref, session)
    if opt:
        if opt["call_wall"]:
            levels.append((opt["call_wall"], "CallWall", 3))
        if opt["put_wall"]:
            levels.append((opt["put_wall"], "PutWall", 3))
        if opt["max_pain"]:
            levels.append((opt["max_pain"], "MaxPain", 1))
    gex = None
    try:
        gex = cached(f"gex_{sym}", 600, lambda: gamma.compute(yf.Ticker(sym), ref, session))
    except Exception:
        gex = None
    if gex:
        if gex["flip"] and abs(gex["flip"] - ref) <= 2.5 * atr:
            levels.append((gex["flip"], "GammaFlip", 2))
        if gex["pos_wall"]:
            levels.append((gex["pos_wall"], "GammaWall+", 2))
        if gex["neg_wall"]:
            levels.append((gex["neg_wall"], "GammaWall-", 2))
        log_gex(session, sym, ref, atr, gex)
    try:
        reg = cached("regime", 3600, lambda: regime.snapshot(lambda s: hist(s, "2y", "1d")))
    except Exception:
        reg = None
    em = opt["em_1d"] if opt and opt.get("em_1d") and not math.isnan(opt["em_1d"]) else atr * 0.8
    anchor = pdc if not live else ref
    levels += [(anchor + em, "EM-High", 2), (anchor - em, "EM-Low", 2)]

    # ---- research context
    macro = macro_snapshot()
    cal = econ_calendar()
    horizon_end = datetime.combine(session, dtime(16, 0), ET)
    events = [e for e in cal if n - timedelta(hours=1) <= e["time"] <= horizon_end
              and (e["impact"] == "High" or (e["impact"] == "Medium" and e["country"] == "USD"))]
    news = news_for(sym)
    stats = break_stats(dd)

    # ---- confluences (same engine the backtest validated) + learned weights
    fut = "NQ=F" if sym in ("QQQ", "TQQQ", "SQQQ") else "RTY=F" if sym == "IWM" else "ES=F"
    fchg = macro.get(fut, {}).get("chg", 0)
    vchg = macro.get("^VIX", {}).get("chg", 0)
    vlvl = macro.get("^VIX", {}).get("last", 18)
    mac = {"fchg": fchg, "vix_chg": vchg, "vix_lvl": vlvl, "dxy": macro.get("DX-Y.NYB", {}).get("chg", 0),
           "tnx": macro.get("^TNX", {}).get("chg", 0), "jpy": macro.get("USDJPY=X", {}).get("chg", 0)}
    es_h = hist("ES=F", "10d", "1h")
    nq_h = hist("NQ=F", "10d", "1h")
    conf_out = confluences.compute(sym, session, dd, ref, es_h, nq_h, mac)
    feats = conf_out["feats"]
    for p_, name_, w_ in conf_out["levels"]:
        if p_ and abs(p_ - ref) <= 2.5 * atr:
            levels.append((p_, name_, w_))
    ict_out = _safe(lambda: ict.compute(intra, dd, ref, atr, session, n)) or {"levels": [], "killzone": None}
    for d_ in ict_out["levels"]:
        if abs(d_["price"] - ref) <= 2.5 * atr:
            levels.append((d_["price"], d_["code"], d_["weight"]))
    levels = tested_weights(levels)
    zones = [z for z in cluster(levels, tol=0.08 * atr) if abs(z.price - ref) <= 2.5 * atr]

    model = load_learner()
    p_up = calibrate(model.prob_up(feats))
    # Levels-only mode: the 1000-day test found no reliable direction edge, so the bot
    # never makes a direction call. The model still runs and learns in the background.
    score = 0.0
    recent = [x for x in news if x["sent"] != 0][:30]
    ns = float(np.mean([x["sent"] for x in recent])) if recent else 0.0
    comps: dict[str, tuple[float, float, str]] = {
        confluences.NAMES[k]: (feats[k], model.w.get(k, 0.0), conf_out["why"][k][1]) for k in feats}
    comps["News sentiment (shown, not scored)"] = (clamp(ns * 2), 0.0, f"{len(recent)} headlines, avg {ns:+.2f}")
    if opt and opt.get("max_pain"):
        comps["Options magnet (shown, not scored)"] = (clamp((opt["max_pain"] - ref) / atr), 0.0,
                                                      f"max pain {fmt(opt['max_pain'])}, P/C OI {fmt(opt['pcr'])}")
    conf = int(round(max(p_up, 1 - p_up) * 100))
    c = float(dd["Close"].iloc[-1])
    gap = ref / pdc - 1
    warnings = []
    hi_evt = [e for e in events if e["impact"] == "High" and e["country"] == "USD"
              and e["time"].date() == session]
    if hi_evt:
        warnings.append("High-impact USD data on session day: " + "; ".join(
            f"{e['time']:%H:%M} {e['title']}" for e in hi_evt) + ". Levels can get run on the release.")
        if any(k in e["title"] for e in hi_evt for k in ("FOMC", "Federal Funds", "Fed Chair")):
            warnings.append("Fed day: expect chop until 2:00 PM ET, then a real move.")
    if vlvl > 25:
        warnings.append(f"VIX {vlvl:.1f}: wide ranges, levels get overshot. Widen stops/size down.")
    bias = ("STRONG BULLISH" if score >= 40 else "BULLISH LEAN" if score >= 12 else
            "STRONG BEARISH" if score <= -40 else "BEARISH LEAN" if score <= -12 else "NEUTRAL / TWO-WAY")
    save_features(session, sym, feats)

    # ---- scenarios
    near = 0.05 * atr
    above = sorted([z for z in zones if z.price > ref + near], key=lambda z: z.price)
    below = sorted([z for z in zones if z.price < ref - near], key=lambda z: -z.price)
    at = [z for z in zones if abs(z.price - ref) <= near]

    def pick(lst):
        for z in lst[:4]:
            if z.strength >= 4:
                return z
        return lst[0] if lst else None

    bull = pick(above) or Zone(ref + em, ["EM-High"], 2)
    bear = pick(below) or Zone(ref - em, ["EM-Low"], 2)
    bull_t = [z for z in above if z.price > bull.price + near][:2] or [Zone(bull.price + em / 2, ["ext"], 1)]
    bear_t = [z for z in below if z.price < bear.price - near][:2] or [Zone(bear.price - em / 2, ["ext"], 1)]
    inside = [z for z in zones if bear.price < z.price < bull.price]
    pivot = (max(inside, key=lambda z: (z.strength, -abs(z.price - ref))) if inside
             else min([bull, bear], key=lambda z: abs(z.price - ref)))
    cb = CFG["confirm_bars"]
    buf = CFG["break_buffer_atr"] * atr

    lines_bull = (f"**Above {bull.name()}** - break + {cb}x 5-min closes above (> {fmt(bull.price + buf)}) "
                  f"-> targets {', '.join(fmt(z.price) for z in bull_t)}. "
                  f"If it pops above then closes back under {fmt(bull.price)} = failed breakout, look back to {fmt(bear.price)}.")
    lines_bear = (f"**Below {bear.name()}** - break + {cb}x 5-min closes below (< {fmt(bear.price - buf)}) "
                  f"= should stay down -> targets {', '.join(fmt(z.price) for z in bear_t)}. "
                  f"If it reclaims {fmt(bear.price)} within ~15 min = bear trap, squeeze to {fmt(bull.price)}.")
    lines_mid = (f"**Between {fmt(bear.price)} and {fmt(bull.price)}** - chop zone. "
                 f"Magnet/line in the sand: {pivot.name()}. No edge until one side breaks and holds.")
    if score >= 12:
        setup = (f"Data favors upside. Cleaner long idea: hold/reclaim of {fmt(pivot.price)} or a dip into "
                 f"{fmt(bear.price)} that holds, aiming {fmt(bull.price)} then {fmt(bull_t[0].price)}. "
                 f"Invalid on {cb}x 5-min closes below {fmt(bear.price - buf)}.")
    elif score <= -12:
        setup = (f"Data favors downside. Cleaner short idea: rejection at {fmt(pivot.price)} / {fmt(bull.price)} "
                 f"or break-and-hold below {fmt(bear.price)}, aiming {fmt(bear_t[0].price)}. "
                 f"Invalid on {cb}x 5-min closes above {fmt(bull.price + buf)}.")
    else:
        setup = (f"No directional edge. Only trade the break-and-hold of {fmt(bull.price)} (long) or "
                 f"{fmt(bear.price)} (short); fade the edges while price stays inside.")

    plan = {
        "symbol": sym, "built": n, "session": session, "ref": ref, "pdc": pdc, "atr": atr, "em": em,
        "score": score, "bias": bias, "confidence": conf, "bull": bull, "bear": bear, "pivot": pivot,
        "bull_targets": bull_t, "bear_targets": bear_t, "zones": zones, "options": opt,
        "cal_end": cal[-1]["time"] if cal else None,
    }
    md = render_md(plan, comps, macro, events, news, stats, warnings,
                   [lines_bull, lines_mid, lines_bear], setup, vwap)
    plan["md"] = md

    # ---- plain-English view for the website / phone
    mins = cb * 5
    mood, mood_label = mood_of(score)
    t1, t2 = bull_t[0], bull_t[1] if len(bull_t) > 1 else None
    d1, d2 = bear_t[0], bear_t[1] if len(bear_t) > 1 else None
    scenarios = [
        {"kind": "up", "title": f"If {sym} goes above {money(bull.price)}",
         "body": f"and stays there for {mins}+ minutes, the next levels up are {money(t1.price)}"
                 + (f", then {money(t2.price)}" if t2 else "") + ". (Tested: about 1 in 3 confirmed breaks reached the next level.)",
         "why": f"{money(bull.price)} = {plain(bull)}.",
         "fakeout": f"Fake-out warning: if it pops above but drops back under {money(bull.price)}, "
                    f"watch for a pullback toward {money(bear.price)}."},
        {"kind": "mid", "title": f"If it stays between {money(bear.price)} and {money(bull.price)}",
         "body": f"expect choppy, sideways action. {money(pivot.price)} is the line in the sand: "
                 f"above it is slightly better for buyers, below it for sellers. Best move is to wait for a clear break.",
         "why": f"{money(pivot.price)} = {plain(pivot)}.", "fakeout": ""},
        {"kind": "down", "title": f"If {sym} drops below {money(bear.price)}",
         "body": f"and stays there for {mins}+ minutes, the next levels down are {money(d1.price)}"
                 + (f", then {money(d2.price)}" if d2 else "") + ". (Tested: about 1 in 3 confirmed breaks reached the next level.)",
         "why": f"{money(bear.price)} = {plain(bear)}.",
         "fakeout": f"Fake-out warning: if it drops below but climbs back above {money(bear.price)} "
                    f"within about 15 minutes, expect a bounce toward {money(bull.price)}."},
    ]
    if score >= 12:
        summary = (f"The data leans bullish. Dips that hold above {money(bear.price)} look like buying chances; "
                   f"a push above {money(bull.price)} opens the way to {money(t1.price)}.")
    elif score <= -12:
        summary = (f"The data leans bearish. Bounces that stall under {money(bull.price)} look like selling chances; "
                   f"a drop below {money(bear.price)} opens the way to {money(d1.price)}.")
    else:
        summary = (f"No direction call (tested: calls were right only ~51%). Key levels today: "
                   f"{money(bull.price)} above and {money(bear.price)} below. Watch how price reacts there.")

    # most influential confluences first (value x learned weight)
    order = sorted(feats, key=lambda k: -abs(feats[k] * model.w.get(k, 0.0)))
    reasons = []
    for k in order:
        tone, text = conf_out["why"][k]
        tag = "ICT: " if confluences.GROUP[k] == "ict" else ""
        reasons.append((tone, tag + text))
    reasons.append(("good" if ns > 0.1 else "bad" if ns < -0.1 else "meh",
                    ("News headlines lean positive." if ns > 0.1 else
                     "News headlines lean negative." if ns < -0.1 else "News headlines are mixed.")
                    + " (Shown for context; the backtest can't score news.)"))

    pw = []
    try:
        econ_res = json.loads((HISTORY / "econ_results.json").read_text())["groups"]
    except Exception:
        econ_res = {}
    for e in hi_evt:
        t = e["title"]
        grp = ("jobs" if any(k in t for k in ("Employment", "Non-Farm", "Unemployment", "Claims", "Earnings"))
               else "inflation" if any(k in t for k in ("CPI", "PPI", "PCE"))
               else "growth" if any(k in t for k in ("Retail", "GDP", "Durable", "Empire", "Philly")) else None)
        extra = ""
        if any(k in t for k in ("FOMC", "Federal Funds", "Interest Rate Decision")):
            extra = (" Tested (round 7): on Fed days the S&P rose from the prior close to 1:55 pm 62% of the time vs 53% "
                     "normally (2022-2026), but the 2:00 statement often erases it; close-to-close had no edge after 2015.")
        elif grp in econ_res:
            extra = (f" Tested 2022-2026: days with {grp} reports moved {econ_res[grp]['range_x_all']:.1f}x a normal day's range, "
                     f"and a beat or miss did NOT predict the direction after 9:30.")
        pw.append(f"Big economic news {e['time']:%a %I:%M %p} ET: {t}. Prices can jump suddenly "
                  f"and blow through levels.{extra}")
    if any(k in e["title"] for e in hi_evt for k in ("FOMC", "Federal Funds", "Fed Chair")):
        pw.append("Fed day: usually choppy until 2:00 PM ET, then a big move.")
    if vlvl > 25:
        pw.append(f"The market is jumpy (VIX {vlvl:.0f}). Expect bigger swings than usual.")
    dtype = day_type(prev_range_x, vlvl)
    if dtype["level"] == 2:
        pw.insert(0, dtype["text"])
    if gex and gex["regime"] == "negative":
        pw.append("Options dealers are set up to push moves further today (negative gamma). Use wider stops or smaller size.")

    tags = {round(bull.price, 2): "Breakout level", round(bear.price, 2): "Breakdown level",
            round(pivot.price, 2): "Line in the sand"}
    for z in bull_t:
        tags.setdefault(round(z.price, 2), "Upside target")
    for z in bear_t:
        tags.setdefault(round(z.price, 2), "Downside target")
    ofc = open_forecast(sym, session, prior_date, atr, pdc, pdh, pdl, n)
    open_tags = None
    if ofc and n < datetime.combine(session, dtime(10, 0), ET):
        exp_open = pdc + ofc["gap_atr"] * atr
        open_tags = _safe(lambda: openplan.tag_odds([{"price": z.price, "label": plain(z, 2)} for z in zones],
                                                    exp_open, atr, ofc["first30_atr"]))
    rest = None
    if ofc and session == n.date() and dtime(10, 0) <= n.time() < dtime(16, 0):
        def _rest():
            intra = hist(sym, "5d", "5m").tz_convert(ET)
            return openplan.rest_of_day(intra, session, atr, (pdh - pdl) / atr, ofc["on_range_atr"],
                                        [{"price": z.price, "label": plain(z, 2)} for z in zones])
        rest = _safe(_rest)
    odte_read = None
    if rest and sym in openplan.INDEX_LIKE:
        odte_read = _safe(lambda: odte_now(sym, session, atr, (pdh - pdl) / atr, ofc["on_range_atr"]))
    view = {
        "symbol": sym, "session_label": f"{session:%a %b} {session.day}", "built_iso": n.isoformat(),
        "price": ref, "prev_close": pdc, "change_pct": gap * 100, "mood": mood, "mood_label": mood_label,
        "score": score, "confidence": conf, "p_up": p_up * 100, "summary": summary, "warnings": pw,
        "track": track_record(),
        "scenarios": scenarios, "key_level": {"price": pivot.price, "label": plain(pivot)},
        "expected_range": [anchor - em, anchor + em], "minutes": mins,
        "levels": [{"price": z.price, "label": plain(z, 4), "strength": int(min(5, max(1, round(z.strength / 2)))),
                    "tag": tags.get(round(z.price, 2), "")} for z in sorted(zones, key=lambda z: -z.price)],
        "zones": [{"price": round(z.price, 2), "dist_pct": round(100 * (z.price / ref - 1), 2), "score": round(z.strength, 1),
                   "factors": list(dict.fromkeys(LABELS.get(l, l) for l in z.labels)), "codes": list(dict.fromkeys(z.labels))}
                  for z in sorted(zones, key=lambda z: (-z.strength, abs(z.price - ref)))[:10]],
        "atr": atr, "ict": ict_out,
        "day_range": _safe(lambda: dayrange.predict(daily, rth[rth.index.date == session] if not intra.empty else None, ref, session)),
        "vprofile": _safe(lambda: profile_bins(rth[rth.index.date >= sorted(set(rth.index.date))[-5]])) if not intra.empty else None,
        "reasons": [{"tone": t, "text": x} for t, x in reasons],
        "history": (f"Over the past year, when {sym} broke below yesterday's low it finished the day below it "
                    f"{rate(stats['pdl_hold'])} of the time. When it broke above yesterday's high it finished above it "
                    f"{rate(stats['pdh_hold'])} of the time."),
        "events": [{"when": f"{e['time']:%a %I:%M %p}", "title": e["title"], "impact": e["impact"],
                    "country": e["country"]} for e in events],
        "calendar_pending": bool(plan["cal_end"] and plan["cal_end"].date() < session),
        "news": [{"title": x["title"], "source": x["source"], "link": x["link"],
                  "when": f"{x['time']:%a %I:%M %p}" if x["time"] else "",
                  "tone": "good" if x["sent"] > 0 else "bad" if x["sent"] < 0 else "meh"} for x in news[:15]],
        "options": opt,
        "gamma": {k: v for k, v in gex.items()} if gex else None,
        "regime": reg,
        "gap_note": gap_note(ref - pdc, atr),
        "day_type": dtype,
        "setup": setup_view(),
        "gex_track": gex_track(),
        "atr": atr,
        "open_forecast": ofc,
        "open_tags": open_tags,
        "rest_of_day": rest,
        "odte": odte_read,
        "morning": _safe(lambda: strong_morning(sym, n)),
        "open_probation": _safe(openmodel.status),
        "stock_setup": _safe(lambda: stock_setup_view(sym)),
        "scorecard": _safe(scorecard_view),
        "dipbuy": _safe(lambda: {**dipbuy.status(), **json.loads(dipbuy.RES.read_text())[sym]}
                        if sym in dipbuy.FUNDS else None),
    }
    plan["view"] = jclean(view)
    plan["mood_label"] = mood_label
    plan["day_type"] = dtype
    (REPORTS / f"latest_{sym.replace('^', '_')}.json").write_text(json.dumps(plan["view"]), encoding="utf-8")

    path = REPORTS / f"{session}_{sym}.md"
    path.write_text(md, encoding="utf-8")
    plan["report"] = path
    record_plan(plan)
    if not quiet:
        console.print(Markdown(md))
        console.print(f"[dim]Saved {path}[/]")
    return plan


def render_md(p, comps, macro, events, news, stats, warnings, scen, setup, vwap) -> str:
    s = p["symbol"]
    o = p["options"]
    L = [f"# {s} game plan for {p['session']:%a %b %d} open",
         f"_Built {p['built']:%a %H:%M} ET. Ref price **{fmt(p['ref'])}** "
         f"({pct(p['ref'] / p['pdc'] - 1)} vs last close {fmt(p['pdc'])}). "
         f"ATR(14) {fmt(p['atr'])}, expected move ±{fmt(p['em'])}._", "",
         f"## Bias: {p['bias']}  (score {p['score']:+.0f}/100, confidence {p['confidence']}%)", "",
         f"**Line in the sand:** {p['pivot'].name()}", "",
         f"**Setup the data favors:** {setup}", ""]
    for w in warnings:
        L.append(f"> WARNING: {w}")
    L += ["", "## If-then scenarios", ""] + [f"- {x}" for x in scen]
    L += ["", f"Last {stats['days']} sessions: price broke the prior-day low {stats['pdl_break_n']}x and "
          f"**closed below it {rate(stats['pdl_hold'])}** of the time; broke the prior-day high "
          f"{stats['pdh_break_n']}x and **closed above it {rate(stats['pdh_hold'])}**. "
          f"Gaps up >0.3% filled {rate(stats['gapup_fill'])}, gaps down filled {rate(stats['gapdn_fill'])}.", ""]
    L += ["## Key zones (stronger = more levels stacked)", "", "| Price | Dist | Strength | Sources |", "|---:|---:|:--|:--|"]
    for z in sorted(p["zones"], key=lambda z: -z.price):
        mark = " <- price" if abs(z.price - p["ref"]) <= 0.05 * p["atr"] else ""
        L.append(f"| {fmt(z.price)} | {z.price - p['ref']:+.2f} | {'#' * min(10, int(z.strength))} | {', '.join(z.labels)}{mark} |")
    if o:
        L += ["", f"**Options ({o['expiry']}):** call wall {fmt(o['call_wall'])} (OI {o['call_wall_oi']:,}), "
              f"put wall {fmt(o['put_wall'])} (OI {o['put_wall_oi']:,}), max pain {fmt(o['max_pain'])}, "
              f"put/call OI {fmt(o['pcr'])}, ATM straddle {fmt(o['straddle'])}."]
    L += ["", "## Why: score breakdown", "", "| Factor | Signal | Weight | Detail |", "|:--|--:|--:|:--|"]
    for k, (v, w, d) in comps.items():
        L.append(f"| {k} | {v:+.2f} | {w:+.2f} | {d} |")
    L += ["", "## Macro / forex", "", "| Market | Last | Change |", "|:--|--:|--:|"]
    for sym, m in macro.items():
        L.append(f"| {m['name']} | {fmt(m['last'], 4 if 'X' in sym and '=' in sym else 2)} | {pct(m['chg'])} |")
    L += ["", "## Economic calendar (through session close)", ""]
    if events:
        for e in events:
            L.append(f"- {e['time']:%a %H:%M} ET [{e['impact']}] {e['country']} {e['title']}"
                     f" (fcst {e['forecast'] or '-'}, prev {e['previous'] or '-'})")
    elif p.get("cal_end") and p["cal_end"].date() < p["session"]:
        L.append("- Calendar for that week isn't published yet (ForexFactory rolls over Sunday). "
                 "The daemon's Sunday-evening and pre-market plans will include it.")
    else:
        L.append("- Nothing high-impact scheduled.")
    L += ["", "## Headlines", ""]
    for it in news[:12]:
        tag = "+" if it["sent"] > 0 else "-" if it["sent"] < 0 else "·"
        when = f"{it['time']:%a %H:%M}" if it["time"] else ""
        L.append(f"- [{tag}] {when} {it['title']}" + (f" _({it['source']})_" if it["source"] else ""))
    L += ["", "_Rule-based levels and heuristics, not financial advice. Check `python bot.py stats` for the bot's real hit rate._"]
    return "\n".join(L)


# --------------------------------------------------------------------------- learning
LEARNED = HISTORY / "learned_weights.json"
FEATS_DIR = HISTORY / "features"
FEATS_DIR.mkdir(exist_ok=True)


def load_learner() -> confluences.Learner:
    try:
        return confluences.Learner.from_json(json.loads(LEARNED.read_text(encoding="utf-8")))
    except Exception:
        return confluences.Learner(list(confluences.WEIGHTS))


def save_features(session: date, sym: str, feats: dict) -> None:
    """Keep the latest pre-open snapshot of the confluences so the recap can learn from it."""
    n = now_et()
    p = FEATS_DIR / f"{session}_{sym}.json"
    if n.date() == session and n.time() >= dtime(9, 30) and p.exists():
        return  # never overwrite the pre-open snapshot with an intraday one
    p.write_text(json.dumps(jclean(feats)), encoding="utf-8")


def learn_from(session: date, sym: str, went_up: bool) -> None:
    p = FEATS_DIR / f"{session}_{sym}.json"
    if not p.exists():
        return
    m = load_learner()
    m.update(json.loads(p.read_text(encoding="utf-8")), went_up)
    m.save(LEARNED)
    p.rename(p.with_suffix(".learned"))


def calibrate(p_raw: float) -> float:
    """Turn the model's raw probability into what it actually delivered in the backtest."""
    try:
        cal = json.loads((HISTORY / "backtest_results.json").read_text(encoding="utf-8"))["calibration"]
        return float(min(0.95, max(0.05, cal["intercept"] + cal["slope"] * p_raw)))
    except Exception:
        return 0.5 + (p_raw - 0.5) * 0.2   # no backtest yet: assume very little edge


def track_record() -> dict | None:
    try:
        R = json.loads((HISTORY / "backtest_long_results.json").read_text(encoding="utf-8"))
        m = R["models"]["LE"]
        a, r = R["all_ideas"]["both_sides_every_day"], R["all_ideas"]["random_levels"]
        return {"sessions": R["sessions"], "dir_acc": m["acc"] * 100, "always_up": R["always_up"] * 100,
                "lvl_days": R["sessions"], "lvl_win": a["win"] * 100, "lvl_fake": a["fake"] * 100,
                "lvl_random": r["win"] * 100, "learned_n": load_learner().n}
    except Exception:
        pass
    try:
        R = json.loads((HISTORY / "backtest_results.json").read_text(encoding="utf-8"))
    except Exception:
        return None
    v = R["variants"]["L_all_learning"]["close"]
    lv = R["levels"]
    return {"sessions": R["sessions"], "dir_acc": v["every_acc"] * 100, "always_up": R["always_long"] * 100,
            "lvl_days": lv["without_ict"]["days"], "lvl_win": lv["without_ict"]["win_rate"] * 100,
            "lvl_fake": lv["without_ict"]["fake_rate"] * 100, "lvl_random": lv["random_control"]["win_rate"] * 100,
            "learned_n": load_learner().n}


# --------------------------------------------------------------------------- track record
PLANS_CSV = HISTORY / "plans.csv"
OUT_CSV = HISTORY / "outcomes.csv"
GEX_CSV = HISTORY / "gex_log.csv"


def log_gex(session: date, sym: str, ref: float, atr: float, g: dict) -> None:
    """Pre-open gamma reading, graded at recap (gamma can't be backtested: no free OI history)."""
    n = now_et()
    if n.date() == session and n.time() >= dtime(9, 30):
        return
    row = {"session": str(session), "symbol": sym, "built": n.isoformat(timespec="minutes"), "ref": round(ref, 2),
           "atr": round(atr, 3), "total_bn": g["total_bn"], "regime": g["regime"], "flip": g["flip"],
           "range_atr": "", "close_vs_flip": ""}
    df = pd.read_csv(GEX_CSV) if GEX_CSV.exists() else pd.DataFrame(columns=list(row))
    df = df[~((df["session"].astype(str) == row["session"]) & (df["symbol"] == sym))]
    pd.concat([df, pd.DataFrame([row])]).to_csv(GEX_CSV, index=False)


def grade_gex(day: date, sym: str, H: float, Lo: float, C: float) -> None:
    if not GEX_CSV.exists():
        return
    df = pd.read_csv(GEX_CSV)
    m = (df["session"].astype(str) == str(day)) & (df["symbol"] == sym)
    if not m.any():
        return
    r = df[m].iloc[-1]
    df.loc[m, "range_atr"] = round((H - Lo) / r["atr"], 3) if r["atr"] else ""
    if pd.notna(r["flip"]) and r["flip"] != "":
        df.loc[m, "close_vs_flip"] = "above" if C > float(r["flip"]) else "below"
    df.to_csv(GEX_CSV, index=False)


def gex_track() -> dict | None:
    """How positive- vs negative-gamma days have actually behaved so far."""
    if not GEX_CSV.exists():
        return None
    df = pd.read_csv(GEX_CSV)
    df = df[pd.to_numeric(df["range_atr"], errors="coerce").notna()]
    if df.empty:
        return None
    df["range_atr"] = df["range_atr"].astype(float)
    return {k: {"n": int(len(g)), "range_atr": round(g["range_atr"].mean(), 2)} for k, g in df.groupby("regime")}


def record_plan(p: dict) -> None:
    new = not PLANS_CSV.exists()
    with open(PLANS_CSV, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["built", "session", "symbol", "ref", "score", "bias", "confidence",
                        "pivot", "bull", "bear", "bull_t1", "bear_t1"])
        w.writerow([p["built"].isoformat(timespec="minutes"), p["session"], p["symbol"], round(p["ref"], 2),
                    round(p["score"], 1), p["bias"], p["confidence"], round(p["pivot"].price, 2),
                    round(p["bull"].price, 2), round(p["bear"].price, 2),
                    round(p["bull_targets"][0].price, 2), round(p["bear_targets"][0].price, 2)])


def recap(day: date | None = None) -> None:
    day = day or now_et().date()
    if not PLANS_CSV.exists():
        console.print("No plans recorded yet.")
        return
    plans = pd.read_csv(PLANS_CSV)
    plans = plans[plans["session"] == str(day)]
    plans = plans[pd.to_datetime(plans["built"]).dt.time < dtime(9, 30)].groupby("symbol").tail(1) \
        if not plans.empty else plans
    if plans.empty:
        console.print(f"No pre-open plans for {day}.")
        return
    rows = []
    for _, p in plans.iterrows():
        d = hist(p["symbol"], "5d", "1d")
        d = d[d.index.date == day]
        if d.empty:
            continue
        O, H, Lo, C = (float(d[k].iloc[0]) for k in ("Open", "High", "Low", "Close"))
        dirn = "BULL" if "BULL" in p["bias"] else "BEAR" if "BEAR" in p["bias"] else "NEUTRAL"
        correct = (C > O) if dirn == "BULL" else (C < O) if dirn == "BEAR" else None
        row = {"session": day, "symbol": p["symbol"], "bias": p["bias"], "score": p["score"],
               "confidence": p["confidence"], "open": O, "high": H, "low": Lo, "close": C,
               "bias_correct": correct, "bull_hit": H >= p["bull"], "bull_held": C > p["bull"],
               "bear_hit": Lo <= p["bear"], "bear_held": C < p["bear"],
               "bull_t1_hit": H >= p["bull_t1"], "bear_t1_hit": Lo <= p["bear_t1"]}
        rows.append(row)
        try:
            grade_gex(day, p["symbol"], H, Lo, C)
        except Exception:
            pass
        learn_from(day, p["symbol"], C > O)   # the model only learns once the day is over
        verdict =("no call made" if correct is None else "the bot was RIGHT" if correct else "the bot was WRONG")
        up = (f"went above {money(p['bull'])}" + (" and stayed there" if row["bull_held"] else " but fell back")
              if row["bull_hit"] else f"never reached {money(p['bull'])}")
        dn = (f"dropped below {money(p['bear'])}" + (" and stayed there" if row["bear_held"] else " but bounced back")
              if row["bear_hit"] else f"never dropped to {money(p['bear'])}")
        alert(f"{p['symbol']} day recap: {verdict}",
              f"Opened {money(O)}, closed {money(C)}. It {up}, and {dn}.",
              "bull" if correct else "bear" if correct is False else "info", sym=p["symbol"])
    if rows:
        df = pd.DataFrame(rows)
        if OUT_CSV.exists():
            old = pd.read_csv(OUT_CSV)
            old = old[~((old["session"] == str(day)) & old["symbol"].isin(df["symbol"]))]
            df = pd.concat([old, df])
        df.to_csv(OUT_CSV, index=False)


def setup_view() -> dict | None:
    try:
        st = signals.status()
        if not st:
            return None
        last = st.get("last") or {}
        fired = last.get("on") == "True" or last.get("on_model") == "True"
        if fired and last.get("up", "") == "":
            spy = hist("SPY", "5y", "1d")
            vix = hist("^VIX", "5y", "1d")["Close"]
            spy = spy[spy.index.date <= date.fromisoformat(last["date"])]
            vix = vix[vix.index.date <= date.fromisoformat(last["date"])]
            st["active_text"] = signals.describe(signals.at_close(spy, vix), st)
        elif fired:
            st["last_result"] = (f"Last signal ({last['date']} close): SPY opened "
                                 f"{'higher' if last['up'] == 'True' else 'lower'} the next morning.")
        st["monthend"] = monthend_view()
        return st
    except Exception as e:
        log_line("errors.log", f"setup_view: {e}")
        return None


def open_forecast(sym, session, prior_date, atr, pdc, pdh, pdl, n) -> dict | None:
    """Round 8: expected size of the first 30 minutes + gap-fill odds (openplan.py). Cached 5 min."""
    def run():
        raw = openplan.compute(hist, sym, session, prior_date, atr, pdc, n)
        if not raw:
            return None
        fc = openplan.finish(raw, (pdh - pdl) / atr, atr, sym, session)
        if sym not in openplan.INDEX_LIKE:
            try:
                pre = hist(sym, "5d", "5m", prepost=True).tz_convert(ET)
                fc = openplan.stock_adjust(fc, pre, session, atr, pdc, (pdh - pdl) / atr, sym)
            except Exception as e:
                log_line("errors.log", f"stock_adjust {sym}: {e}")
        return fc
    try:
        return cached(f"openfc_{sym}_{session}", 300, run)
    except Exception as e:
        log_line("errors.log", f"open_forecast {sym}: {e}")
        return None


def _safe(fn):
    try:
        return fn()
    except Exception as e:
        log_line("errors.log", f"_safe: {e}")
        return None


STRONG_Z = 0.60         # round 11 (R11-C): |price at 10:00 - yesterday's close| >= 0.6 ATR
INDEX_FUNDS = ("SPY", "QQQ", "DIA", "IWM")


def vol_open(sym: str, session) -> float | None:
    """Today's VIX (or VXN for Nasdaq funds) at the 9:30 open."""
    v = hist(odte.VOLX(sym), "5d", "5m")
    if not v.empty:
        v = v.tz_convert(ET)
        t = v[(v.index.date == session) & (v.index.time >= dtime(9, 30))]
        if len(t):
            return float(t.Open.iloc[0])
    d = hist(odte.VOLX(sym), "5d", "1d")
    return float(d.Open.iloc[-1]) if not d.empty else None


def odte_now(sym: str, session, atr: float, prev_range_atr: float, on_range_atr: float) -> dict | None:
    intra = hist(sym, "5d", "5m").tz_convert(ET)
    day = intra[intra.index.date == session]
    return odte.group(day, session, atr, prev_range_atr, on_range_atr, vol_open(sym, session), sym)


def strong_morning(sym: str, n: datetime | None = None) -> dict | None:
    """At/after 10:00 ET: is the first 30 minutes 'strong' (round 10 found, round 11 confirmed on 6 new markets)?"""
    n = n or now_et()
    if sym not in INDEX_FUNDS or not is_trading_day(n.date()) or not (dtime(10, 0) <= n.time() < dtime(11, 0)):
        return None
    intra = hist(sym, "5d", "5m")
    daily = hist(sym, "3mo", "1d")
    if intra.empty or daily.empty:
        return None
    intra = intra.tz_convert(ET)
    today = intra[intra.index.date == n.date()]
    bar = today[(today.index.hour == 9) & (today.index.minute == 55)]
    if bar.empty:
        return None
    p10 = float(bar["Close"].iloc[0])
    dd = daily[daily.index.date < n.date()]
    tr = pd.concat([dd["High"] - dd["Low"], (dd["High"] - dd["Close"].shift()).abs(),
                    (dd["Low"] - dd["Close"].shift()).abs()], axis=1).max(axis=1)
    atr = float(tr.rolling(14).mean().iloc[-1])
    pdc = float(dd["Close"].iloc[-1])
    z = (p10 - pdc) / atr
    if abs(z) < STRONG_Z:
        return {"strong": False, "z": round(z, 2)}
    up = z > 0
    text = (f"Strong morning: at 10:00 {sym} was {abs(z):.1f} ATR ({money(abs(p10 - pdc))}) {'above' if up else 'below'} "
            f"yesterday's close. Tested on 8 markets (2015-2026): after mornings this strong, the next hour kept going "
            f"{'up' if up else 'down'} slightly more often (52-55% vs 50%; on S&P/Nasdaq 2021-2026 about 55-62%). "
            f"A lean for 10:00-11:00, not a call; the edge is small.")
    return {"strong": True, "z": round(z, 2), "side": "up" if up else "down", "price_10": p10, "text": text}


MORNING_LOG = ROOT / "history" / "forward_morning.csv"


def morning_log(day, sym: str, sm: dict) -> None:
    """Record a strong-morning lean at 10:00 (graded at 11:00 by morning_grade)."""
    df = pd.read_csv(MORNING_LOG, dtype=str).fillna("") if MORNING_LOG.exists() else \
        pd.DataFrame(columns=["date", "sym", "side", "z", "p10", "p11", "right"])
    if ((df.date == str(day)) & (df.sym == sym)).any():
        return
    df = pd.concat([df, pd.DataFrame([{"date": str(day), "sym": sym, "side": sm["side"], "z": str(sm["z"]),
                                       "p10": f"{sm['price_10']:.4f}", "p11": "", "right": ""}])])
    df.to_csv(MORNING_LOG, index=False)


def morning_grade() -> None:
    if not MORNING_LOG.exists():
        return
    df = pd.read_csv(MORNING_LOG, dtype=str).fillna("")
    for i, r in df[df.right == ""].iterrows():
        intra = hist(r["sym"], "5d", "5m")
        if intra.empty:
            continue
        intra = intra.tz_convert(ET)
        b = intra[(intra.index.date == pd.Timestamp(r["date"]).date()) & (intra.index.hour == 10) & (intra.index.minute == 55)]
        if b.empty:
            continue
        p11 = float(b["Close"].iloc[0])
        df.loc[i, ["p11", "right"]] = [f"{p11:.4f}", str((p11 > float(r["p10"])) == (r["side"] == "up"))]
    df.to_csv(MORNING_LOG, index=False)


def morning_record() -> dict:
    if not MORNING_LOG.exists():
        return {"calls": 0, "right": 0}
    g = pd.read_csv(MORNING_LOG, dtype=str).fillna("")
    g = g[g.right != ""]
    return {"calls": len(g), "right": int((g.right == "True").sum())}


def scorecard_view() -> list[dict]:
    """Every tested idea: what the backtest said, and its live record since it went live."""
    rows = []
    try:
        st = signals.status()
        for name, c in st["candidates"].items():
            rows.append({"idea": "SPY selloff bounce (overnight)" if name == "selloff" else "SPY up-model (overnight)",
                         "tested": "63-70% vs 55.5% (by tier)" if name == "selloff" else "61% when it fired",
                         "live": f"{c.get('live_right', 0)}/{c.get('live_fires', 0)}" if c.get("live_fires") else "none yet",
                         "state": c.get("state", "CANDIDATE")})
    except Exception as e:
        log_line("errors.log", f"scorecard signals: {e}")
    s = stocksignals.status()
    rows.append({"idea": "Stock overnight bounce (NVDA etc.)", "tested": "NVDA 64-68% vs 57%",
                 "live": f"{s['live_right']}/{s['live_calls']}" if s["live_calls"] else "none yet", "state": "CANDIDATE"})
    d = dipbuy.status()
    rows.append({"idea": "Dip-buy, multi-day (34 tickers)", "tested": "~70% wins vs ~55% (passed on 30 unseen); STRONG (RSI-2<2) ~+0.7%/trade",
                 "live": f"{d['wins']}/{d['closed']}" if d["closed"] else "none yet", "state": "CANDIDATE (replicated)"})
    z = odte.status()
    rows.append({"idea": "0DTE quiet/loud read at 10:00 (SPY/QQQ)", "tested": "edge vanished vs real 0DTE vol (VIX1D 2023-26)",
                 "live": (f"quiet {z['quiet']['n']} days, seller avg {z['quiet']['seller_avg_pct']}% | loud {z['loud']['n']} days, "
                          f"seller avg {z['loud']['seller_avg_pct']}%") if z["days"] else "none yet", "state": "RETIRED as an edge (size note only)"})
    cz = odte.condor_status()
    rows.append({"idea": "SPY/QQQ midday 0DTE iron condor (12:00, strikes +/-0.5x straddle, $5 wings)", "tested": "held to the 4pm settlement: ~65% won, +3.5% of risk/trade (round 41). But Robinhood closes expiring positions from 3:30 pm: with a 3:25 buy-back on days a short strike is near (9 days in 10) it lost ~1%/trade (round 55)",
                 "live": f"{cz['wins']}/{cz['days']} won, ${cz['total_usd']} per condor total" if cz["days"] else "none yet",
                 "state": "RETIRED (fails at Robinhood)"})
    pa = odte.paper_account()
    rows.append({"idea": "$300 PAPER account (fake money) taking each SPY midday condor, held to settlement (not possible at Robinhood, see above)", "tested": "starts $300; $5-wide condor when its max loss fits, else the $2-wide version (~$150 risk)",
                 "live": f"${pa['balance']:.0f} after {pa['trades']} trades ({pa['wins']} won, {pa['skipped_too_big']} skipped)" if pa["trades"] else "starts Monday",
                 "state": "PAPER"})
    try:
        lp = lever3x.paper()
        rows.append({"idea": "$300 PAPER account (fake money): 3x ETFs on the tested timing setups (overnight bounce, dip-buy, month-end, pre-holiday, bond month-end)",
                     "tested": "2013-26 real prices: $300 -> $7,308 (25.7%/yr), worst drop -29%; 2002-12 simulated: 26.8%/yr, worst -41% (rounds 45-46, 53, 61)",
                     "live": f"${lp['balance']:,.0f} after {lp['trades']} trades ({lp['wins']} up)" if lp["trades"] else "starts Monday 12/14",
                     "state": "PAPER"})
    except Exception as e:
        log_line("errors.log", f"3x paper: {e}")
    m = morning_record()
    rows.append({"idea": "Strong morning keeps going 10-11am", "tested": "52-55% vs 50% (small)",
                 "live": f"{m['right']}/{m['calls']}" if m["calls"] else "none yet", "state": "CANDIDATE"})
    o = openmodel.status()
    rows.append({"idea": "Open direction 9:30-10:00 (model)", "tested": "only worked 2025-26",
                 "live": f"{o['right']}/{o['calls']}" if o["calls"] else "none yet",
                 "state": "EARNED" if o["earned"] else "PROBATION (hidden)"})
    return rows


_ME_CACHE: dict = {}


def monthend_view() -> dict | None:
    """Month-end rebalancing flow state (monthend.py), cached for an hour."""
    if _ME_CACHE.get("t", 0) > time.time() - 3600:
        return _ME_CACHE.get("v")
    v = None
    try:
        spy = yf.Ticker("SPY").history(period="3mo", auto_adjust=True)["Close"]
        tlt = yf.Ticker("TLT").history(period="3mo", auto_adjust=True)["Close"]
        st = monthend.state(spy.index[-1].date(), spy, tlt)
        if st:
            v = {**{k: (float(x) if isinstance(x, (np.floating,)) else x) for k, x in st.items()}, "text": monthend.text(st)}
    except Exception as e:
        log_line("errors.log", f"monthend_view: {e}")
    _ME_CACHE.update(t=time.time(), v=v)
    return v


def stock_setup_view(sym: str) -> dict | None:
    """Round 15 single-stock overnight setup as of the latest close (cached 1h)."""
    if sym not in stocksignals.stocks():
        return None

    def run():
        spy = hist("SPY", "5y", "1d")
        vix = hist("^VIX", "5y", "1d")["Close"]
        spy_tier = signals.at_close(spy, vix).get("tier")
        d = hist(sym, "5y", "1d")
        calls = stocksignals.check(sym, d, vix, spy, spy_tier)
        idle = stocksignals.idle_text(sym, d.index[-1].date())
        st = stocksignals.status()
        return {"calls": calls, "idle_text": idle, "live_calls": st["live_calls"], "live_right": st["live_right"]}
    return cached(f"stocksetup_{sym}", 3600, run)


def pre3x() -> None:
    """15:50 heads-up (12:50 on 1:00 pm early-close days): pre-holiday 3x hold, overnight-bounce tiers on SPY/QQQ with
    the live price, dip-buy actions (official check after the close)."""
    try:
        today = now_et().date()
        hk = lever3x.holiday_today(today)
        if hk:
            alert("Heads-up: 3x pre-holiday setup " + ("starts at this close: buy UPRO" if hk == "enter"
                                                      else "ends at this close: sell UPRO") + " (candidate)",
                  lever3x.holiday_text(today, hk), "bull" if hk == "enter" else "info", sym="SPY")
    except Exception as e:
        log_line("errors.log", f"pre3x holiday: {e}")
    try:                                   # round 61: TMF over the last 3 sessions of every month
        today = now_et().date()
        bk = lever3x.bond_today(today)
        if bk:
            alert("Heads-up: 3x bond month-end setup " + ("starts at this close: buy TMF" if bk == "enter"
                                                         else "ends at this close: sell TMF") + " (candidate)",
                  lever3x.bond_text(today, bk), "bull" if bk == "enter" else "info", sym="TLT")
    except Exception as e:
        log_line("errors.log", f"pre3x bond: {e}")
    vix = hist("^VIX", "5y", "1d")["Close"]
    on3 = {}
    for f in ("SPY", "QQQ"):
        s = signals.at_close(hist(f, "5y", "1d"), vix)
        if s.get("date") == str(now_et().date()) and s.get("tier") in ("STRONG", "GOOD"):
            on3[f] = s["tier"]
    if on3:
        alert("Heads-up: 3x overnight setup likely ON at the close: " + " + ".join(lever3x.LEV[f] for f in on3),
              "Based on prices at 3:50; it counts only if it still holds at 4:00 (I re-check at 4:10). "
              + lever3x.night_text(on3), "bull", sym="SPY" if "SPY" in on3 else "QQQ")
    acts = []
    for f in lever3x.LEV:
        try:
            daily = hist(f, "5y", "1d")
            if str(daily.index[-1].date()) != str(now_et().date()):
                continue
            a = dipbuy.preview(f, daily)
        except Exception:
            a = None
        if a:
            acts.append(f"{'buy' if a == 'enter' else 'sell'} {lever3x.NAME[lever3x.LEV[f]]} ({f} dip-buy "
                        f"{'starting' if a == 'enter' else 'ending'})")
    if acts:
        alert("Heads-up: 3x dip-buy action likely at the close", "Based on prices at 3:50 (official check at 4:10): "
              + "; ".join(acts) + ". Tested 2013-26: +1.5% per trade on average, 76% wins, worst trade -18%. "
              + lever3x.RISK, "info", sym="SPY")


def close_setup() -> dict:
    """At the close: grade last night's setup, record tonight's, alert if it's on."""
    spy = hist("SPY", "5y", "1d")          # 5y: the model needs a 200-day average
    vix = hist("^VIX", "5y", "1d")["Close"]
    signals.grade(spy)
    sig = signals.at_close(spy, vix)
    signals.record(sig)
    st = signals.status()
    text = signals.describe(sig, st)
    if text:
        conf = any(c["state"] == "CONFIDENT" for c in st["candidates"].values())
        alert("Tested setup on tonight" + (": I'm CONFIDENT" if conf else " (candidate)"), text, "bull", sym="SPY")
    # 3x-ETF version of the overnight bounce (round 45 E1: SPY->UPRO, QQQ->TQQQ on STRONG or GOOD nights)
    try:
        on3 = {}
        if sig.get("tier") in ("STRONG", "GOOD"):
            on3["SPY"] = sig["tier"]
        sq = signals.at_close(hist("QQQ", "5y", "1d"), vix)
        if sq.get("tier") in ("STRONG", "GOOD"):
            on3["QQQ"] = sq["tier"]
        if on3:
            alert("3x overnight setup ON tonight: " + " + ".join(lever3x.LEV[f] for f in on3) + " (candidate)",
                  lever3x.night_text(on3), "bull", sym="SPY" if "SPY" in on3 else "QQQ")
    except Exception as e:
        log_line("errors.log", f"3x night alert: {e}")
    try:                                   # round 53 H1: pre-holiday session in UPRO
        if lever3x.holiday_today(now_et().date()) == "enter":
            alert("3x pre-holiday setup ON tonight: UPRO (candidate)", lever3x.holiday_text(now_et().date(), "enter"),
                  "bull", sym="SPY")
    except Exception as e:
        log_line("errors.log", f"3x holiday alert: {e}")
    try:                                   # round 61: bond month-end in TMF
        if lever3x.bond_today(now_et().date()) == "enter":
            alert("3x bond month-end setup ON tonight: TMF (candidate)", lever3x.bond_text(now_et().date(), "enter"),
                  "bull", sym="TLT")
    except Exception as e:
        log_line("errors.log", f"3x bond alert: {e}")
    # month-end rebalancing flow: alert at the close that starts the last-3-sessions window
    try:
        _ME_CACHE.clear()
        me = monthend_view()
        if me and me.get("is_entry_day") and me["side"] in ("buy", "sell"):
            alert("Month-end flow window starts now: " + ("stocks likely bought (tested)" if me["side"] == "buy"
                                                          else "stocks likely sold (tested)"),
                  me["text"] + (lever3x.month_line() if me["side"] == "buy" else ""), "bull" if me["side"] == "buy" else "bear", sym="SPY")
    except Exception as e:
        log_line("errors.log", f"monthend alert: {e}")
    # QQQ / IWM: STRONG tier AND the walk-forward model's odds >= 60% (round 6; 2013-2026: QQQ 69%, IWM 69%)
    rates = {"QQQ": (68.6, 56.2), "IWM": (69.3, 54.9)}
    try:
        import ml_walkforward
        odds = ml_walkforward.live_odds()
    except Exception as e:
        log_line("errors.log", f"ml odds failed: {e}")
        odds = {}
    for t in ("QQQ", "IWM"):
        try:
            s = signals.at_close(hist(t, "5y", "1d"), vix)
        except Exception:
            continue
        p = (odds.get(t) or {}).get("p_on")
        if s.get("tier") == "STRONG" and p is not None and p >= 0.60:
            up, normal = rates[t]
            alert(f"Tested setup on tonight: {t} STRONG selloff bounce + model agrees (candidate)",
                  f"{t} had a selloff in an uptrend ({', '.join(s['why'])}) and the model gives {p * 100:.0f}% odds of a "
                  f"higher open. Since 2013, when both lined up, {t} opened higher the next morning {up}% of the time vs "
                  f"{normal}% normally. Edge is overnight only (4:00 close to 9:30 open). Not yet proven live; "
                  f"2022 (a bear market) was a losing year for dip-buying setups.", "bull", sym=t)
    # published multi-day dip rule (round 18 near-miss, round 26 replicated on 30 unseen tickers): all 34 tested tickers
    for t in list(dict.fromkeys([x for x in CFG["tickers"] if x in dipbuy.FUNDS] + list(dipbuy.FUNDS))):
        try:
            for kind, txt in dipbuy.update(t, spy if t == "SPY" else hist(t, "5y", "1d")):
                alert(f"{t} dip-buy setup {('ON (STRONG, candidate)' if '(STRONG)' in txt else 'ON (candidate)') if kind == 'enter' else 'ended'}", txt + lever3x.dip_line(t, kind),
                      "bull" if kind == "enter" else "info", sym=t)
        except Exception as e:
            log_line("errors.log", f"dipbuy {t}: {e}")
    # single stocks (round 15): own selloff (GOOD/STRONG) or SPY's tier firing
    try:
        stocksignals.grade(hist)
        calls = []
        for t in [x for x in CFG["tickers"] if x in stocksignals.stocks()]:
            calls += stocksignals.check(t, hist(t, "5y", "1d"), vix, spy, sig.get("tier"))
        stocksignals.record(calls)
        for t in {c["sym"] for c in calls}:
            mine = [c for c in calls if c["sym"] == t]
            best = max(mine, key=lambda c: c["up"])
            alert(f"Tested setup on tonight: {t} leans to a higher open ({best['up']:.0f}% vs {best['base']:.0f}% normally)",
                  " ".join(c["text"] for c in mine) + " Edge is overnight only (4:00 close to 9:30 open); earnings nights "
                  "can swamp it. Not yet proven live.", "bull", sym=t)
    except Exception as e:
        log_line("errors.log", f"stocksignals: {e}\n{traceback.format_exc()}")
    return sig


def research_week() -> None:
    """Saturday: refresh the data and re-run the fixed test list on it. The idea list never changes
    here, so new data can confirm or weaken a result but can't be mined for new ones."""
    import subprocess
    # backtest_round3.py is deliberately NOT re-run: the model-up candidate must stay frozen
    # (weights from 2026-12-12) for its live test to mean anything.
    jobs = ["fetch_econ.py", "backtest_round2.py", "backtest_econ.py", "backtest_regime.py"]
    # the ML filter was tested with a once-a-year retrain: refit it on the first Saturday of a new year
    try:
        import pickle
        fit = pickle.loads((HISTORY / "ml_model.pkl").read_bytes())["fit_through"]
        if int(fit[:4]) < date.today().year:
            jobs.append("ml_walkforward.py --live")
    except Exception:
        pass
    done = []
    for j in jobs:
        try:
            script, *args = j.split()
            r = subprocess.run([sys.executable, str(ROOT / script), *args], cwd=ROOT, capture_output=True, text=True,
                               timeout=4 * 3600)
            done.append(f"{j}: {'ok' if r.returncode == 0 else 'failed'}")
            if r.returncode:
                log_line("errors.log", f"research {j}: {r.stderr[-2000:]}")
        except Exception as e:
            done.append(f"{j}: {e}")
    st = signals.status()
    msg = "; ".join(done)
    if st:
        for c in st["candidates"].values():
            msg += (f". {c['name']}: {c['state'].lower()}, live {c['live_right']}/{c['live_fires']}"
                    f" ({c['need']} more live signals before it can be called confident)")
    alert("Weekly re-test done", msg, "info")


def stats() -> None:
    if not OUT_CSV.exists():
        console.print("No graded sessions yet. The daemon grades each day at the recap time.")
        return
    df = pd.read_csv(OUT_CSV)
    dirn = df[df["bias_correct"].notna() & (df["bias_correct"].astype(str) != "")]
    L = ["# Track record", "", f"Sessions graded: **{len(df)}**", ""]
    if len(dirn):
        acc = dirn["bias_correct"].astype(str).str.lower().eq("true").mean()
        L.append(f"- Directional bias correct (close vs open): **{acc:.0%}** of {len(dirn)} calls")
        strong = dirn[dirn["bias"].str.contains("STRONG")]
        if len(strong):
            L.append(f"- Strong calls only: **{strong['bias_correct'].astype(str).str.lower().eq('true').mean():.0%}** of {len(strong)}")
    b = lambda c: df[c].astype(str).str.lower().eq("true")
    if b("bear_hit").sum():
        L.append(f"- Bear trigger broke {b('bear_hit').sum()}x, closed below it **{(b('bear_held') & b('bear_hit')).sum() / b('bear_hit').sum():.0%}**")
    if b("bull_hit").sum():
        L.append(f"- Bull trigger broke {b('bull_hit').sum()}x, closed above it **{(b('bull_held') & b('bull_hit')).sum() / b('bull_hit').sum():.0%}**")
    L.append("")
    L.append("_Under ~30 sessions this is noise. Tune weights in build_plan() once you have a sample._")
    console.print(Markdown("\n".join(L)))


# --------------------------------------------------------------------------- live watch
class Watcher:
    def __init__(self, plan: dict):
        self.p = plan
        self.sym = plan["symbol"]
        self.buf = CFG["break_buffer_atr"] * plan["atr"]
        self.zones = sorted({z.price: z for z in [plan["bull"], plan["bear"], plan["pivot"],
                                                  *plan["bull_targets"], *plan["bear_targets"]]}.values(),
                            key=lambda z: z.price)
        self.state: dict[float, dict] = {}
        self.last_bar = None
        self.touched: set[float] = set()
        self.or_done = False
        self.brk = None
        try:
            import breakscore
            dly = hist(self.sym, "2y", "1d")
            dly = dly[dly.index.date < now_et().date()]
            vx = hist("^VIX", "5d", "1d")
            self.brk = breakscore.BreakTracker(breakscore.daily_ctx(dly, float(vx["Open"].iloc[-1])))
        except Exception as e:
            log_line("errors.log", f"breakscore init {self.sym}: {e}")

    def _next(self, z: Zone, direction: int) -> str:
        pool = {round(x.price, 2): x for x in self.p["zones"] + self.zones}.values()
        nxt = [x for x in pool if (x.price - z.price) * direction > max(self.buf, 0.1 * self.p["atr"])]
        nxt = sorted(nxt, key=lambda x: abs(x.price - z.price))[:2]
        return ", then ".join(money(x.price) for x in nxt) or "new highs/lows for the day"

    def tick(self) -> None:
        n = now_et()
        m1 = hist(self.sym, "1d", "1m")
        if m1.empty:
            return
        m1 = m1[m1.index >= session_start(n, self.sym)]
        if m1.empty:
            return
        b5 = m1.resample("5min", label="left", closed="left").agg(
            {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
        b5 = b5[b5.index + timedelta(minutes=5) <= n]
        last = float(m1["Close"].iloc[-1])
        if self.brk is not None and in_rth(n):
            try:
                for s in self.brk.check(b5):
                    up = s["side"] > 0
                    what = ("yesterday's high" if s["type"] == "PD" else "the 9:30-10:00 range high") if up else \
                           ("yesterday's low" if s["type"] == "PD" else "the 9:30-10:00 range low")
                    alert(f"STRONG break: {self.sym} {'above' if up else 'below'} {money(s['level'])}, watch for {money(s['target'])}",
                          f"{self.sym} held {'above' if up else 'below'} {what} ({money(s['level'])}) for 10 minutes, and this break "
                          f"looks like the strongest 1 in 10. In testing on unseen years (2022-2026, S&P and Nasdaq), breaks "
                          f"like this pushed on to {money(s['target'])} about 6 times in 10 (vs about 2.5 in 10 for a normal "
                          f"break) before slipping back {'under' if up else 'over'} the level. If it closes a 5-min bar back "
                          f"{'under' if up else 'over'} {money(s['level'])}, the idea is off. Candidate (below my 65% confidence bar). "
                          f"Context, not a trade: tested as a trade (0DTE options and 3x ETFs, rounds 44 and 49) it did not "
                          f"make money after costs, because the misses lose more than the pushes gain.",
                          "bull" if up else "bear", sym=self.sym)
            except Exception as e:
                log_line("errors.log", f"breakscore {self.sym}: {e}")

        if not self.or_done and in_rth(n) and n.time() >= dtime(9, 45):
            orb = m1[m1.index.time < dtime(9, 45)]
            if len(orb):
                self.or_done = True
                oh, ol = float(orb["High"].max()), float(orb["Low"].min())
                self.zones += [Zone(oh, ["OR-High"], 3), Zone(ol, ["OR-Low"], 3)]
                self.zones.sort(key=lambda z: z.price)
                alert(f"{self.sym} first 15 minutes: {money(ol)} to {money(oh)}",
                      "Going above or below this range and staying there often decides the day's direction.",
                      sym=self.sym)

        for z in self.zones:
            if z.price in self.touched:
                continue
            if m1["Low"].iloc[-1] <= z.price <= m1["High"].iloc[-1] and z not in (self.p["bull"], self.p["bear"]):
                self.touched.add(z.price)
                alert(f"{self.sym} reached {money(z.price)}", f"That's the {plain(z)}. Price now {money(last)}.",
                      "warn", sym=self.sym)

        if b5.empty or (self.last_bar is not None and b5.index[-1] <= self.last_bar):
            return
        new_bars = b5 if self.last_bar is None else b5[b5.index > self.last_bar]
        self.last_bar = b5.index[-1]
        cb = CFG["confirm_bars"]
        for ts, bar in new_bars.iterrows():
            close = float(bar["Close"])
            for z in self.zones:
                st = self.state.setdefault(z.price, {"side": "above" if close >= z.price else "below",
                                                     "streak": cb, "broke_at": None, "flips": [],
                                                     "muted_until": None, "warm": self.last_bar is None})
                flip_dn = close < z.price - self.buf and st["side"] == "above"
                flip_up = close > z.price + self.buf and st["side"] == "below"
                if not (flip_dn or flip_up):
                    on_side = (close < z.price - self.buf) if st["side"] == "below" else (close > z.price + self.buf)
                    if on_side:
                        st["streak"] += 1
                        muted = st["muted_until"] and ts < st["muted_until"]
                        if st["streak"] == cb and not st["warm"] and not muted:
                            d = -1 if st["side"] == "below" else 1
                            dt = self.p.get("day_type") or {}
                            note = (" Choppy day: breaks failed often in conditions like this, so be careful."
                                    if dt.get("level") == 2 else "")
                            alert(f"Confirmed: {self.sym} is staying {'below' if d < 0 else 'above'} {money(z.price)}",
                                  f"It held for {cb * 5} minutes ({money(close)}). Next level "
                                  f"{'down' if d < 0 else 'up'}: {self._next(z, d)}. In testing, confirmed breaks "
                                  f"reached the next level about 1 time in 3.{note}",
                                  "bear" if d < 0 else "bull", sym=self.sym)
                    continue
                trap = st["broke_at"] is not None and ts - st["broke_at"] <= timedelta(minutes=20)
                st["flips"] = [f for f in st["flips"] if ts - f <= timedelta(minutes=30)] + [ts]
                st.update(side="below" if flip_dn else "above", streak=1, broke_at=ts)
                if st["warm"] or (st["muted_until"] and ts < st["muted_until"]):
                    continue
                lbl = plain(z)
                mins = cb * 5
                if len(st["flips"]) >= 3:
                    st["muted_until"] = ts + timedelta(minutes=30)
                    alert(f"{self.sym} is going back and forth around {money(z.price)}",
                          f"No clear direction at the {lbl}. Ignoring this level for 30 minutes.", "warn", sym=self.sym)
                elif trap and flip_up:
                    alert(f"Fake-out: {self.sym} bounced back above {money(z.price)}",
                          f"The drop below the {lbl} didn't stick. Watch for a bounce toward {self._next(z, 1)}.",
                          "bull", sym=self.sym)
                elif trap and flip_dn:
                    alert(f"Fake-out: {self.sym} fell back under {money(z.price)}",
                          f"The breakout above the {lbl} didn't stick. Watch for a drop toward {self._next(z, -1)}.",
                          "bear", sym=self.sym)
                elif flip_dn:
                    alert(f"{self.sym} dropped below {money(z.price)}",
                          f"That's the {lbl}. Wait {mins} minutes: if it stays below, the break is confirmed. "
                          f"Many breaks snap back, so don't chase the first candle.",
                          "bear", sym=self.sym)
                else:
                    alert(f"{self.sym} broke above {money(z.price)}",
                          f"That's the {lbl}. Wait {mins} minutes: if it stays above, the break is confirmed. "
                          f"Many breaks snap back, so don't chase the first candle.",
                          "bull", sym=self.sym)
            for st in self.state.values():
                st["warm"] = False

def watch(symbols: list[str]) -> None:
    plans = {s: build_plan(s, quiet=True) for s in symbols}
    ws = {s: Watcher(p) for s, p in plans.items()}
    console.print(f"[bold]Watching {', '.join(symbols)}[/] (Ctrl+C to stop)")
    for p in plans.values():
        console.print(f"  {p['symbol']}: bull {p['bull'].name()} | bear {p['bear'].name()} | pivot {fmt(p['pivot'].price)}")
    while True:
        if in_rth(now_et()):
            for w in ws.values():
                try:
                    w.tick()
                except Exception as e:
                    log_line("errors.log", f"watch {w.sym}: {e}")
        time.sleep(CFG["watch_interval_sec"])


# --------------------------------------------------------------------------- daemon
class Daemon:
    def __init__(self):
        self.done: set[str] = set()
        self.watchers: dict[str, Watcher] = {}
        self.last_scan = 0.0
        self.es_base = None
        self.seen_news: set[str] = set()
        self.events_alerted: set[str] = set()

    def plans(self, reason: str):
        tickers = CFG["tickers"]
        console.rule(f"[bold]{reason}: building plans for {', '.join(tickers)}")
        summary = []
        for s in tickers:
            try:
                with PLAN_LOCK:
                    p = build_plan(s)
                self.watchers[s] = Watcher(p)
                line = (f"{s}: {p['mood_label']}. Above {money(p['bull'].price)}, next level up "
                        f"{money(p['bull_targets'][0].price)}. Below {money(p['bear'].price)}, next level down "
                        f"{money(p['bear_targets'][0].price)} (about 1 in 3 confirmed breaks reached the next level).")
                ofc = (p.get("view") or {}).get("open_forecast")
                if ofc and "pre-market" in reason:
                    line += f" Open: {ofc['label']}, first 30 min about {money(ofc['first30_usd'])} high to low"
                    if ofc.get("gap_fill_60") is not None:
                        line += f"; gap back to yesterday's close {ofc['gap_fill_60']:.0f}% likely in the first hour"
                    line += "."
                summary.append(line)
            except Exception as e:
                log_line("errors.log", f"plan {s}: {e}\n{traceback.format_exc()}")
                console.print(f"[red]plan {s} failed: {e}")
        if summary:
            alert("New game plan", "\n".join(summary))

    def scan(self):
        """Overnight / off-hours: futures, VIX, big headlines, upcoming events."""
        _cache.pop("macro", None)
        m = macro_snapshot()
        es = m.get("ES=F")
        if es:
            if self.es_base is None:
                self.es_base = es["last"]
            mv = es["last"] / self.es_base - 1
            if abs(mv) * 100 >= CFG["futures_alert_pct"]:
                alert(f"S&P futures {'jumping' if mv > 0 else 'sliding'} {abs(mv) * 100:.1f}%",
                      f"Now {es['last']:,.2f} ({pct(es['chg'])} on the day). Expect the open to move "
                      f"{'higher' if mv > 0 else 'lower'}.", "bull" if mv > 0 else "bear")
                self.es_base = es["last"]
        vix = m.get("^VIX")
        k = f"vix:{now_et().date()}"
        if vix and vix["chg"] * 100 >= CFG["vix_alert_pct"] and k not in self.done:
            self.done.add(k)
            alert("Fear gauge spiking", f"VIX is up {vix['chg'] * 100:.0f}% to {vix['last']:.1f}. Traders are nervous, "
                  "so stocks often drop and swing harder.", "bear")
        for s in CFG["tickers"]:
            _cache.pop(f"news:{s}", None)
            for it in news_for(s)[:15]:
                key = it["title"][:70].lower()
                if key in self.seen_news:
                    continue
                self.seen_news.add(key)
                if self.last_scan and it["mover"] and abs(it["sent"]) >= 0.5:
                    alert(f"{'BULLISH' if it['sent'] > 0 else 'BEARISH'} news ({s})", it["title"], "bull" if it["sent"] > 0 else "bear", sym=s)
        n = now_et()
        for e in econ_calendar():
            if e["impact"] != "High" or e["country"] != "USD":
                continue
            mins = (e["time"] - n).total_seconds() / 60
            key = f"{e['time']}{e['title']}"
            if 0 < mins <= 35 and key not in self.events_alerted:
                self.events_alerted.add(key)
                alert(f"{e['title']} at {e['time']:%I:%M %p} ET", f"Big economic news in {int(mins)} minutes "
                      f"(expected {e['forecast'] or '?'}, last {e['previous'] or '?'}). Prices can jump suddenly.", "warn")
        self.last_scan = time.time()

    def loop(self):
        console.print(Markdown(f"# Market bot running 24/7\nTickers: {', '.join(CFG['tickers'])}. Ctrl+C to stop. Alerts log: `{LOGS / 'alerts.log'}`"))
        start_web()
        threading.Thread(target=bounce_watch.run, args=(hist, alert, log_line), daemon=True).start()
        n = now_et()
        if is_trading_day(n.date()) and n.time() < dtime(16, 0):
            for t in CFG["plan_times_et"]:
                if n.strftime("%H:%M") >= t:
                    self.done.add(f"plan:{n.date()}:{t}")
            self.plans("startup")
        else:
            self.plans("startup (next session)")
        while True:
            try:
                n = now_et()
                d, hm = n.date(), n.strftime("%H:%M")
                if is_trading_day(d):
                    for t in CFG["plan_times_et"]:
                        k = f"plan:{d}:{t}"
                        if hm >= t and k not in self.done and n.time() < dtime(16, 0):
                            self.done.add(k)
                            self.plans(f"{t} ET pre-market" if t < "09:30" else f"{t} ET")
                    # open-direction model on live probation: record BEFORE the open, grade after 10:00
                    if dtime(9, 26) <= n.time() < dtime(9, 30) and f"openrec:{d}" not in self.done:
                        self.done.add(f"openrec:{d}")
                        try:
                            prior = [x for x in (d - timedelta(days=k) for k in range(1, 6)) if is_trading_day(x)][0]
                            openmodel.record(hist, d, prior, n)
                        except Exception as e:
                            log_line("errors.log", f"openmodel record: {e}\n{traceback.format_exc()}")
                    if dtime(10, 2) <= n.time() < dtime(16, 0) and f"opengrade:{d}" not in self.done:
                        self.done.add(f"opengrade:{d}")
                        try:
                            openmodel.grade(hist)
                        except Exception as e:
                            log_line("errors.log", f"openmodel grade: {e}")
                    if dtime(10, 3) <= n.time() < dtime(10, 30) and f"odterec:{d}" not in self.done:
                        self.done.add(f"odterec:{d}")
                        for s in ("SPY", "QQQ"):
                            try:
                                v = load_views().get(s) or build_plan(s, quiet=True)["view"]
                                if not (v.get("odte") and v["built_iso"][:10] == str(d)):
                                    v = build_plan(s, quiet=True)["view"]
                                if v.get("odte"):
                                    odte.record(s, d, v["odte"])
                            except Exception as e:
                                log_line("errors.log", f"odte record {s}: {e}")

                    if dtime(12, 1) <= n.time() < dtime(12, 30) and f"condor:{d}" not in self.done:
                        self.done.add(f"condor:{d}")
                        for s in ("SPY", "QQQ"):
                            try:
                                cs = odte.condor_setup(s, d)
                                if cs:
                                    odte.condor_record(s, d, cs)       # still logged; no alert (round 55: fails at Robinhood)
                            except Exception as e:
                                log_line("errors.log", f"condor setup {s}: {e}")
                    if n.time() >= dtime(16, 10) and f"odtegrade:{d}" not in self.done:
                        self.done.add(f"odtegrade:{d}")
                        def _close_of(sym, ds):
                            h = hist(sym, "1mo", "1d")
                            m = [i for i in h.index if str(i.date()) == ds]
                            return float(h.loc[m[0], "Close"]) if m else None
                        try:
                            odte.grade(_close_of)
                            odte.condor_grade(_close_of)
                        except Exception as e:
                            log_line("errors.log", f"odte grade: {e}")
                    if dtime(11, 2) <= n.time() < dtime(16, 0) and f"morninggrade:{d}" not in self.done:
                        self.done.add(f"morninggrade:{d}")
                        try:
                            morning_grade()
                        except Exception as e:
                            log_line("errors.log", f"morning_grade: {e}")
                    if dtime(10, 1) <= n.time() < dtime(10, 30) and f"morning:{d}" not in self.done:
                        self.done.add(f"morning:{d}")
                        for s in [t for t in CFG["tickers"] if t in INDEX_FUNDS]:
                            try:
                                sm = strong_morning(s, n)
                                if sm and sm["strong"]:
                                    morning_log(d, s, sm)
                                    alert(f"Strong morning on {s}: leans {sm['side']} for the next hour (small tested edge)",
                                          sm["text"], "bull" if sm["side"] == "up" else "bear", sym=s)
                            except Exception as e:
                                log_line("errors.log", f"strong_morning {s}: {e}")
                    k = f"pre3x:{d}"
                    try:
                        early = lever3x.early_close(n.date())
                    except Exception:
                        early = False
                    if (("12:50" <= hm < "13:00") if early else ("15:50" <= hm < "16:00")) and k not in self.done:
                        self.done.add(k)
                        try:
                            pre3x()
                        except Exception as e:
                            log_line("errors.log", f"pre3x: {e}")
                    k = f"recap:{d}"
                    if hm >= CFG["recap_time_et"] and k not in self.done:
                        self.done.add(k)
                        recap(d)
                        try:
                            close_setup()
                        except Exception as e:
                            log_line("errors.log", f"close_setup: {e}")
                        self.plans("after close, next session")
                for w in list(self.watchers.values()):
                    if in_rth(n) or (w.sym == "XSP" and xsp_hours(n)):
                        try:
                            w.tick()
                        except Exception as e:
                            log_line("errors.log", f"tick {w.sym}: {e}")
                if "XSP" in CFG["tickers"] and xsp_hours(n) and hm >= "20:15" and f"xspnight:{d}" not in self.done:
                    self.done.add(f"xspnight:{d}")
                    self.plans("XSP overnight session open")
                if n.weekday() == 5 and hm >= "10:00" and f"research:{d}" not in self.done:
                    self.done.add(f"research:{d}")
                    threading.Thread(target=research_week, daemon=True).start()
                if n.weekday() == 6 and hm >= CFG["sunday_plan_time_et"] and f"sun:{d}" not in self.done:
                    self.done.add(f"sun:{d}")
                    self.plans("Sunday futures open")
                if not in_rth(n) and time.time() - self.last_scan >= CFG["overnight_scan_min"] * 60:
                    self.scan()
                elif in_rth(n) and time.time() - self.last_scan >= 15 * 60:
                    self.scan()
            except KeyboardInterrupt:
                raise
            except Exception as e:
                log_line("errors.log", f"loop: {e}\n{traceback.format_exc()}")
                console.print(f"[red]loop error: {e} (continuing)")
            time.sleep(CFG["watch_interval_sec"])


# --------------------------------------------------------------------------- website
import re
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

WEB = ROOT / "web"
PLAN_LOCK = threading.Lock()


def load_views() -> dict:
    out = {}
    for p in REPORTS.glob("latest_*.json"):
        try:
            v = json.loads(p.read_text(encoding="utf-8"))
            out[v["symbol"]] = v
        except Exception:
            pass
    return out


def market_status() -> str:
    n = now_et()
    if in_rth(n):
        return "Market open"
    if is_trading_day(n.date()) and dtime(4, 0) <= n.time() < dtime(9, 30):
        return "Pre-market"
    if is_trading_day(n.date()) and dtime(16, 0) <= n.time() < dtime(20, 0):
        return "After hours"
    return "Market closed"


def lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


THETA_DIR = Path.home() / "ThetaData"


def _private_client(ip: str) -> bool:
    """Only this PC or Tailscale devices (100.64.0.0/10) may use the ThetaData setup page."""
    import ipaddress
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return a.is_loopback or a in ipaddress.ip_network("100.64.0.0/10")


def theta_status() -> dict:
    import thetadata
    env = THETA_DIR / ".env"
    has_key = env.exists() and re.search(r'THETADATA_API_KEY="td1_[A-Za-z0-9_]+"', env.read_text())
    return {"key_saved": bool(has_key), "terminal_up": thetadata.up()}


def theta_start() -> None:
    import subprocess
    java = next(THETA_DIR.glob("java/*/bin/java.exe"))
    log = open(THETA_DIR / "theta.log", "a")
    subprocess.Popen([str(java), "-jar", "ThetaTerminalv3.jar"], cwd=str(THETA_DIR), stdout=log, stderr=log,
                     creationflags=0x08000000 | 0x00000008)   # no window, detached


THETA_PAGE = """<!doctype html><meta name=viewport content="width=device-width,initial-scale=1">
<title>ThetaData setup</title><body style="font-family:sans-serif;background:#0b0f14;color:#e6edf3;padding:18px;max-width:520px">
<h2>ThetaData setup</h2><p>Paste your ThetaData API key (from thetadata.net/portal/api_key). It is saved only to
ThetaData\\.env in your user folder on this PC and never shown again.</p>
<input id=k type=password autocomplete=off placeholder="td1_..." style="width:100%;padding:10px;font-size:16px">
<p><button onclick="go()" style="padding:10px 16px;font-size:16px">Save key &amp; start ThetaData</button></p>
<p id=s>Checking...</p>
<script>
async function st(){const r=await fetch('/api/theta/status').then(r=>r.json());
document.getElementById('s').textContent='Key saved: '+(r.key_saved?'yes':'no')+' | ThetaData running: '+(r.terminal_up?'YES - tell Claude "ready"':'not yet');}
async function go(){const k=document.getElementById('k').value.trim();
const r=await fetch('/api/theta/key',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key:k})}).then(r=>r.json());
document.getElementById('k').value='';document.getElementById('s').textContent=r.msg||r.error;setTimeout(st,20000);}
st();setInterval(st,15000);
</script></body>"""


class WebHandler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code: int, body, ctype: str = "application/json"):
        b = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", f"{ctype}; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        try:
            if u.path in ("/", "/index.html"):
                return self._send(200, (WEB / "index.html").read_bytes(), "text/html")
            if u.path == "/manifest.json":
                return self._send(200, json.dumps({
                    "name": "Market Levels", "short_name": "Levels", "start_url": "/",
                    "display": "standalone", "background_color": "#0b0f14", "theme_color": "#0b0f14",
                    "icons": [{"src": "/icon.svg", "sizes": "any", "type": "image/svg+xml"}]}),
                    "application/manifest+json")
            if u.path == "/icon.svg":
                return self._send(200, (WEB / "icon.svg").read_bytes(), "image/svg+xml")
            if u.path == "/api/state":
                return self._send(200, json.dumps(jclean({
                    "tickers": CFG["tickers"], "plans": load_views(), "alerts": read_alerts(80),
                    "market": market_status(), "xsp_open": xsp_hours(now_et()), "overnight": overnight_hours(now_et()), "now": now_et()})))
            if u.path == "/api/plan":
                sym = q.get("symbol", [""])[0].upper().strip()
                if not re.fullmatch(r"[A-Z0-9.\-^=]{1,12}", sym):
                    return self._send(400, json.dumps({"error": "That doesn't look like a ticker."}))
                v = load_views().get(sym)
                stale = not v or (now_et() - datetime.fromisoformat(v["built_iso"])).total_seconds() > 600
                if stale or q.get("refresh"):
                    try:
                        with PLAN_LOCK:
                            v = build_plan(sym, quiet=True)["view"]
                    except Exception as e:
                        return self._send(500, json.dumps({"error": f"Couldn't load {sym}: {e}"}))
                return self._send(200, json.dumps(v))
            if u.path == "/api/overnight":
                sym = q.get("symbol", [""])[0].upper().strip()
                if not re.fullmatch(r"[A-Z.]{1,8}", sym):
                    return self._send(400, json.dumps({"error": "bad symbol"}))
                return self._send(200, json.dumps(cached(f"on_{sym}", 5, lambda: overnight_quote(sym)) or {"error": "noquote"}))
            if u.path == "/api/candles":
                sym = q.get("symbol", [""])[0].upper().strip()
                tf = q.get("tf", ["5m"])[0]
                if not re.fullmatch(r"[A-Z0-9.\-^=]{1,12}", sym) or tf not in ("1m", "5m", "15m", "1h", "1d"):
                    return self._send(400, json.dumps({"error": "Bad symbol or timeframe."}))
                per = {"1m": "2d", "5m": "5d", "15m": "1mo", "1h": "3mo", "1d": "2y"}[tf]
                box = cached(f"candles_{sym}_{tf}", 5 if tf in ("1m", "5m") else 60 if tf != "1d" else 900, lambda: {"df": hist(sym, per, tf, prepost=tf in ("1m", "5m", "15m"))})
                df = box["df"] if box else None
                if df is None or df.empty:
                    return self._send(404, json.dumps({"error": f"No candles for {sym}."}))
                df = df.copy()
                body_hi, body_lo = df[["Open", "Close"]].max(axis=1), df[["Open", "Close"]].min(axis=1)
                rng = (df["High"] - df["Low"]).rolling(50, min_periods=5).median().bfill().fillna(0)
                bad_hi = (df["Volume"] <= 0) | ((df["High"] - body_hi) > 6 * rng + 1e-9)     # bad prints: zero-volume or huge wicks
                bad_lo = (df["Volume"] <= 0) | ((body_lo - df["Low"]) > 6 * rng + 1e-9)
                df.loc[bad_hi, "High"] = body_hi[bad_hi]
                df.loc[bad_lo, "Low"] = body_lo[bad_lo]
                off = lambda t: int(t.timestamp()) + int(t.utcoffset().total_seconds()) if tf != "1d" else int(pd.Timestamp(t.date()).timestamp())
                rows = [[off(t), round(float(r.Open), 4), round(float(r.High), 4), round(float(r.Low), 4), round(float(r.Close), 4), float(r.Volume)]
                        for t, r in df.iterrows()]
                return self._send(200, json.dumps({"symbol": sym, "tf": tf, "bars": rows}))
            if u.path == "/api/pulse":
                import pulse
                return self._send(200, json.dumps(jclean(pulse.get())))
            if u.path == "/api/3x":
                return self._send(200, json.dumps(jclean(lever3x.paper())))
            if u.path == "/api/options":
                sym = q.get("symbol", [""])[0].upper().strip()
                exp = q.get("exp", [""])[0].strip() or None
                if not re.fullmatch(r"[A-Z0-9.\-]{1,12}", sym) or (exp and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", exp)):
                    return self._send(400, json.dumps({"error": "Bad symbol or date."}))
                try:
                    import options_view
                    return self._send(200, json.dumps(jclean(options_view.chain(sym, exp))))
                except Exception as e:
                    return self._send(500, json.dumps({"error": f"Couldn't load options for {sym}: {e}"}))
            if u.path == "/api/risk":
                return self._send(200, json.dumps(jclean(risk_state())))
            if u.path in ("/theta", "/api/theta/status"):
                if not _private_client(self.client_address[0]):
                    return self._send(403, json.dumps({"error": "only from this PC or your Tailscale devices"}))
                if u.path == "/theta":
                    return self._send(200, THETA_PAGE, "text/html")
                return self._send(200, json.dumps(theta_status()))
            self._send(404, json.dumps({"error": "not found"}))
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_POST(self):
        u = urlparse(self.path)
        try:
            # Block cross-site posts: the browser's Origin must match this server.
            origin = self.headers.get("Origin")
            if origin and urlparse(origin).netloc != self.headers.get("Host"):
                return self._send(403, json.dumps({"error": "cross-site request blocked"}))
            n = int(self.headers.get("Content-Length") or 0)
            if n > 20000:
                return self._send(413, json.dumps({"error": "too big"}))
            body = json.loads(self.rfile.read(n) or b"{}")
            if u.path == "/api/theta/key":
                if not _private_client(self.client_address[0]):
                    return self._send(403, json.dumps({"error": "only from this PC or your Tailscale devices"}))
                k = str(body.get("key", "")).strip()
                if not re.fullmatch(r"td1_[A-Za-z0-9_]{10,120}", k):
                    return self._send(400, json.dumps({"error": "That doesn't look like a ThetaData key (td1_...)."}))
                (THETA_DIR / ".env").write_text(f'THETADATA_API_KEY="{k}"\n')
                try:
                    if not theta_status()["terminal_up"]:
                        theta_start()
                    msg = "Key saved. Starting ThetaData... this page will update in ~20 seconds."
                except Exception as e:
                    msg = f"Key saved, but starting ThetaData failed: {e}"
                return self._send(200, json.dumps({"msg": msg}))
            if u.path == "/api/journal":
                risk.add_trade(body)
            elif u.path == "/api/journal/delete":
                risk.delete_trade(body["id"])
            elif u.path == "/api/risk/settings":
                risk.save_settings(body)
            else:
                return self._send(404, json.dumps({"error": "not found"}))
            return self._send(200, json.dumps(jclean(risk_state())))
        except (BrokenPipeError, ConnectionResetError):
            pass
        except (ValueError, KeyError, TypeError) as e:
            return self._send(400, json.dumps({"error": str(e) or "bad input"}))


def risk_state() -> dict:
    return {"breaker": risk.circuit_breaker(now_et()), "digest": risk.weekly_digest(now_et().date()),
            "journal": sorted(risk.load_journal(), key=lambda x: x["when"], reverse=True)[:50]}


def start_web() -> None:
    port = int(CFG.get("web_port", 8765))
    try:
        srv = ThreadingHTTPServer(("0.0.0.0", port), WebHandler)
    except OSError as e:
        console.print(f"[red]Website couldn't start on port {port}: {e}")
        return
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    console.print(f"[bold green]Website:[/] http://localhost:{port}  |  on your phone (same Wi-Fi): "
                  f"[bold]http://{lan_ip()}:{port}[/]")
    ts = tailscale_name()
    if ts:
        console.print(f"[bold green]From anywhere (Tailscale):[/] [bold]http://{ts}:{port}[/]")


def tailscale_name() -> str | None:
    import subprocess
    try:
        out = subprocess.run(["tailscale", "status", "--json"], capture_output=True, text=True, timeout=10)
        j = json.loads(out.stdout)
        if j.get("BackendState") == "Running":
            return (j.get("Self", {}).get("DNSName") or "").rstrip(".") or (j.get("TailscaleIPs") or [None])[0]
    except Exception:
        pass
    return None


# --------------------------------------------------------------------------- cli
def main():
    ap = argparse.ArgumentParser(description="Market levels bot")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("plan")
    sp.add_argument("symbols", nargs="*")
    sw = sub.add_parser("watch")
    sw.add_argument("symbols", nargs="*")
    sub.add_parser("run")
    sr = sub.add_parser("recap")
    sr.add_argument("--date")
    sub.add_parser("stats")
    sub.add_parser("web")
    a = ap.parse_args()
    syms = [s.upper() for s in getattr(a, "symbols", []) or []] or CFG["tickers"]
    try:
        if a.cmd == "plan":
            for s in syms:
                build_plan(s)
        elif a.cmd == "watch":
            watch(syms)
        elif a.cmd == "run":
            Daemon().loop()
        elif a.cmd == "recap":
            recap(date.fromisoformat(a.date) if a.date else None)
        elif a.cmd == "stats":
            stats()
        elif a.cmd == "web":
            start_web()
            while True:
                time.sleep(3600)
    except KeyboardInterrupt:
        console.print("\nStopped.")


if __name__ == "__main__":
    main()
