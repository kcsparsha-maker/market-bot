"""Market pulse for the website's side panels: watchlist, macro, sectors (free Yahoo data, one batched call, cached 90 s)."""
from __future__ import annotations

import math
import threading
import time

import yfinance as yf

WATCH = {"SPY": "S&P 500", "QQQ": "Nasdaq 100", "IWM": "Russell 2000", "DIA": "Dow", "NVDA": "Nvidia", "TSLA": "Tesla",
         "AAPL": "Apple", "MSFT": "Microsoft", "UPRO": "3x S&P", "TQQQ": "3x Nasdaq", "TMF": "3x Treasuries"}
MACRO = {"^VIX": "VIX", "^TNX": "10Y yield", "DX-Y.NYB": "Dollar (DXY)", "ES=F": "S&P futures", "NQ=F": "Nasdaq futures",
         "CL=F": "Crude oil", "GC=F": "Gold", "BTC-USD": "Bitcoin", "EURUSD=X": "EUR/USD", "USDJPY=X": "USD/JPY"}
SECTORS = {"XLK": "Tech", "XLC": "Comms", "XLY": "Discretionary", "XLF": "Financials", "XLI": "Industrials", "XLV": "Health",
           "XLP": "Staples", "XLE": "Energy", "XLU": "Utilities", "XLB": "Materials", "XLRE": "Real estate"}
_C: dict = {}
_LOCK = threading.Lock()


def _f(x):
    try:
        x = float(x)
        return None if math.isnan(x) else x
    except Exception:
        return None


def _build() -> dict:
    allsym = list(WATCH) + list(MACRO) + list(SECTORS)
    d = yf.download(allsym, period="5d", interval="1d", group_by="ticker", progress=False, threads=True, auto_adjust=False)
    m = yf.download(allsym, period="2d", interval="15m", group_by="ticker", progress=False, threads=True, auto_adjust=False,
                    prepost=True)
    out = {}
    for s in allsym:
        try:
            c = d[s]["Close"].dropna()
            sp = m[s]["Close"].dropna() if s in m.columns.get_level_values(0) else c
            last = _f(sp.iloc[-1]) if len(sp) else _f(c.iloc[-1])
            t = sp.index[-1] if len(sp) else c.index[-1]
            day = t.date()
            in_session = hasattr(t, "hour") and (t.hour, t.minute) < (16, 0) and c.index[-1].date() == day
            ref = c[[x.date() < day for x in c.index]] if in_session else c[[x.date() <= day for x in c.index]]
            prev = _f(ref.iloc[-1]) if len(ref) else None                 # live: vs prior close; after hours: vs that day's close
            out[s] = {"last": last, "chg": (last / prev - 1) * 100 if last and prev else None,
                      "spark": [round(float(x), 4) for x in sp.iloc[-52:]]}
        except Exception:
            continue
    pack = lambda names: [{"sym": k, "name": v, **out[k]} for k, v in names.items() if k in out]
    return {"watch": pack(WATCH), "macro": pack(MACRO), "sectors": pack(SECTORS), "asof": time.strftime("%H:%M:%S")}


def get() -> dict:
    hit = _C.get("v")
    if hit and time.time() - hit[0] < 90:
        return hit[1]
    with _LOCK:
        hit = _C.get("v")
        if hit and time.time() - hit[0] < 90:
            return hit[1]
        v = _build()
        _C["v"] = (time.time(), v)
        return v
