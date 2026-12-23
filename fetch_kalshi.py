"""Kalshi public market data (no account, no keys): settled S&P 500 4pm range markets (series KXINX, older INX-* events
included) and their hourly bid/ask candles. Raw JSON cached in history/kalshi/ (data only). Round 51.
Usage: python fetch_kalshi.py [SERIES]   -> lists markets (recent + historical), then fetches candles."""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import requests

API = "https://api.elections.kalshi.com/trade-api/v2"
OUT = Path(__file__).resolve().parent / "history" / "kalshi"
H = {"User-Agent": "research-client/1.0"}


def get(path, **params):
    for k in range(6):
        try:
            r = requests.get(f"{API}/{path}", params=params, headers=H, timeout=60)
        except requests.RequestException:
            time.sleep(3 * (k + 1))
            continue
        if r.status_code == 200:
            return r.json()
        if r.status_code == 404:
            return None
        if r.status_code in (429, 500, 502, 503):
            time.sleep(3 * (k + 1))
            continue
        r.raise_for_status()
    raise RuntimeError(f"failed {path}")


def listing(endpoint, series):
    out, cur = [], None
    while True:
        p = {"series_ticker": series, "limit": 1000}
        if endpoint == "markets":
            p["status"] = "settled"
        if cur:
            p["cursor"] = cur
        d = get(endpoint, **p) or {}
        out += d.get("markets", [])
        cur = d.get("cursor")
        if not cur or not d.get("markets"):
            break
        time.sleep(0.4)
    print(endpoint, len(out), flush=True)
    return out


def candles(series, m):
    f = OUT / "candles" / f"{m['ticker']}.json"
    if f.exists():
        return 0
    ct = datetime.fromisoformat(m["close_time"].replace("Z", "+00:00"))
    ot = datetime.fromisoformat(m["open_time"].replace("Z", "+00:00"))
    q = dict(start_ts=int(ot.timestamp()), end_ts=int(ct.timestamp()), period_interval=60)
    paths = [f"series/{series}/markets/{m['ticker']}/candlesticks", f"historical/markets/{m['ticker']}/candlesticks"]
    if m["close_time"] < "2026-10-13":             # older (archived) markets live under /historical
        paths.reverse()
    d = get(paths[0], **q)
    if d is None:
        d = get(paths[1], **q)
    if d is None:
        raise RuntimeError("not found")
    f.write_text(json.dumps(d.get("candlesticks", [])))
    return 1


def main():
    series = sys.argv[1] if len(sys.argv) > 1 else "KXINX"
    (OUT / "candles").mkdir(parents=True, exist_ok=True)
    f = OUT / f"all_markets_{series}.json"
    if f.exists():
        ms = json.loads(f.read_text())
    else:
        ms = {m["ticker"]: m for m in listing("historical/markets", series) + listing("markets", series)}
        ms = list(ms.values())
        f.write_text(json.dumps(ms))
    todo = [m for m in ms if float(m.get("volume_fp") or m.get("volume") or 0) > 0]
    print("markets", len(ms), "with volume", len(todo), flush=True)
    t0 = time.time()

    def one(m):
        for k in range(3):
            try:
                n = candles(series, m)
                if n:
                    time.sleep(0.2)
                return True
            except Exception:
                time.sleep(5)
        return False

    with ThreadPoolExecutor(3) as ex:
        for i, ok in enumerate(ex.map(one, todo)):
            if i % 1000 == 0 or not ok:
                print("candles", i, len(todo), "ok" if ok else "FAIL", f"{time.time() - t0:.0f}s", flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    main()
