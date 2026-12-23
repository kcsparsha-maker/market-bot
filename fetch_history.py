"""
Downloads long intraday history from Dukascopy (free, no account) for the 1000-day backtest.
5-minute bars, converted to New York time. Saved to history/long/*.pkl.
"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import dukascopy_python as d
import pandas as pd
from dukascopy_python import instruments as I

OUT = Path(__file__).resolve().parent / "history" / "long"
OUT.mkdir(parents=True, exist_ok=True)
SYMS = {"SPX": I.I_USA500_IDX_USD, "NDX": I.I_USATECH_IDX_USD,
        "EURUSD": I.I_EUR_USD, "USDJPY": I.I_USD_JPY}
START = datetime(2022, 1, 1, tzinfo=timezone.utc)
END = datetime.now(timezone.utc)


def month_chunks():
    cur = START
    while cur < END:
        nxt = datetime(cur.year + (cur.month == 12), cur.month % 12 + 1, 1, tzinfo=timezone.utc)
        yield cur, min(nxt, END)
        cur = nxt


def fetch(inst, a, b):
    for attempt in range(4):
        try:
            df = d.to_dataframe(d.fetch_candles(inst, 5, d.TimeUnit.MINUTE, d.OfferSide.BID, a, b))
            return df[["open", "high", "low", "close", "volume"]]
        except Exception as e:
            time.sleep(3 * (attempt + 1))
    print(f"  failed {a:%Y-%m}", flush=True)
    return pd.DataFrame()


for name, inst in SYMS.items():
    path = OUT / f"{name}_5m.pkl"
    if path.exists() and "--fresh" not in sys.argv:
        print(name, "cached")
        continue
    t = time.time()
    chunks = list(month_chunks())
    with ThreadPoolExecutor(6) as ex:
        parts = list(ex.map(lambda ab: fetch(inst, *ab), chunks))
    df = pd.concat([p for p in parts if len(p)]).sort_index()
    df = df[~df.index.duplicated()]
    df.index = df.index.tz_convert("America/New_York")
    df.columns = ["Open", "High", "Low", "Close", "Volume"]
    df.to_pickle(path)
    print(f"{name}: {len(df):,} bars {df.index[0]} -> {df.index[-1]} in {time.time() - t:.0f}s", flush=True)
print("done")
