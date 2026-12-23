"""Round 58 data: BTC-USD hourly candles from Coinbase's public market-data API (no account, no keys).
Raw JSON pages cached in history/crypto/ (data only). Usage: python fetch_btc.py"""
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

OUT = Path(__file__).resolve().parent / "history" / "crypto"
URL = "https://api.exchange.coinbase.com/products/BTC-USD/candles"
H = {"User-Agent": "research-client/1.0"}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    t = datetime(2017, 7, 1, tzinfo=timezone.utc)
    end = datetime(2026, 12, 12, tzinfo=timezone.utc)
    n = 0
    while t < end:
        t2 = min(t + timedelta(hours=300), end)
        f = OUT / f"btc_1h_{t:%Y%m%d%H}.json"
        if not f.exists():
            for k in range(6):
                try:
                    r = requests.get(URL, params={"granularity": 3600, "start": t.isoformat(), "end": t2.isoformat()},
                                     headers=H, timeout=30)
                    if r.status_code == 200:
                        f.write_text(r.text)
                        break
                    time.sleep(2 * (k + 1))
                except requests.RequestException:
                    time.sleep(2 * (k + 1))
            time.sleep(0.25)
            n += 1
            if n % 50 == 0:
                print(n, t.date(), flush=True)
        t = t2
    print("done", flush=True)


if __name__ == "__main__":
    main()
