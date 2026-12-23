"""Minimal client for the local ThetaData Terminal v3 REST API (http://127.0.0.1:25503/v3).
The Terminal must be running (%USERPROFILE%\\ThetaData\\start_theta.bat). No credentials are handled here.
Downloads are cached under history/theta/."""
from __future__ import annotations

import io
import time
from pathlib import Path

import pandas as pd
import requests

BASE = "http://127.0.0.1:25503/v3"
CACHE = Path(__file__).resolve().parent / "history" / "theta"


def up() -> bool:
    try:
        return requests.get(f"{BASE}/option/list/expirations", params={"symbol": "SPY", "format": "csv"}, timeout=5).ok
    except requests.RequestException:
        return False


def _get(path: str, **params) -> pd.DataFrame:
    params.setdefault("format", "csv")
    for attempt in range(4):
        r = requests.get(f"{BASE}/{path}", params=params, timeout=120)
        if r.status_code == 200:
            return pd.read_csv(io.StringIO(r.text)) if r.text.strip() else pd.DataFrame()
        if r.status_code in (429, 503):
            time.sleep(2 * (attempt + 1))
            continue
        if r.status_code in (404, 472):          # no data for that request
            return pd.DataFrame()
        r.raise_for_status()
    return pd.DataFrame()


def expirations(symbol: str) -> list[str]:
    d = _get("option/list/expirations", symbol=symbol)
    return sorted(d["expiration"].astype(str)) if len(d) else []


def ohlc_day(symbol: str, expiration: str, date: str, interval: str = "1m", strike_range: int = 15) -> pd.DataFrame:
    """1-minute OHLC for strikes around the money, both calls and puts, one day. Cached."""
    f = CACHE / symbol / f"{expiration}_{date}_{interval}.pkl"
    if f.exists():
        return pd.read_pickle(f)
    d = _get("option/history/ohlc", symbol=symbol, expiration=expiration, date=date, interval=interval,
             right="both", strike="*", strike_range=strike_range)
    f.parent.mkdir(parents=True, exist_ok=True)
    d.to_pickle(f)
    return d


def quote_day(symbol: str, expiration: str, date: str, interval: str = "1m", strike_range: int = 15) -> pd.DataFrame:
    """1-minute bid/ask (for realistic fills). Cached."""
    f = CACHE / symbol / f"q_{expiration}_{date}_{interval}.pkl"
    if f.exists():
        return pd.read_pickle(f)
    d = _get("option/history/quote", symbol=symbol, expiration=expiration, date=date, interval=interval,
             right="both", strike="*", strike_range=strike_range)
    f.parent.mkdir(parents=True, exist_ok=True)
    d.to_pickle(f)
    return d
