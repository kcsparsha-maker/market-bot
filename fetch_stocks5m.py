"""5-minute Dukascopy stock CFD bars (round 19) -> history/long/{SYM}_5m_stock.pkl (UTC index)."""
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import dukascopy_python as d
import pandas as pd
from dukascopy_python import instruments as I

OUT = Path(__file__).resolve().parent / "history" / "long"
SYMS = {"NVDA": I.I_NVDA_US_USD, "TSLA": I.I_TSLA_US_USD, "AAPL": I.I_AAPL_US_USD, "MSFT": I.I_MSFT_US_USD}
START, END = datetime(2017, 1, 1, tzinfo=timezone.utc), datetime.now(timezone.utc)


def chunks():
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
        except Exception:
            time.sleep(3 * (attempt + 1))
    print(f"  failed {a:%Y-%m}", flush=True)
    return pd.DataFrame()


for name in sys.argv[1:] or SYMS:
    path = OUT / f"{name}_5m_stock.pkl"
    if path.exists():
        print(name, "cached", flush=True)
        continue
    t = time.time()
    with ThreadPoolExecutor(6) as ex:
        inst = SYMS.get(name) or getattr(I, f"I_{name}_US_USD")
        parts = list(ex.map(lambda ab: fetch(inst, *ab), list(chunks())))
    df = pd.concat([p for p in parts if len(p)]).sort_index()
    df = df[~df.index.duplicated()]
    df.index = df.index.tz_convert("UTC")
    df.columns = ["Open", "High", "Low", "Close", "Volume"]
    df.to_pickle(path)
    print(f"{name}: {len(df):,} bars {df.index[0]} -> {df.index[-1]} in {time.time() - t:.0f}s", flush=True)
print("done", flush=True)
