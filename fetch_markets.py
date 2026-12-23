"""5-minute Dukascopy bars 2015-2026 for markets never used in tests (round 11). -> history/long/{NAME}_5m_all.pkl"""
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import dukascopy_python as d
import pandas as pd
from dukascopy_python import instruments as I

OUT = Path(__file__).resolve().parent / "history" / "long"
SYMS = {"DOW": I.I_USA30_IDX_USD, "RUT": I.I_USSC2000_IDX_USD, "DAX": I.I_DEU_IDX_EUR, "FTSE": I.I_GBR_IDX_GBP,
        "CAC": I.I_FRA_IDX_EUR, "NIKKEI": I.I_JPN_IDX_JPY, "BTC": I.I_BTC_USD}
START, END = datetime(2015, 1, 1, tzinfo=timezone.utc), datetime.now(timezone.utc)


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


for name, inst in SYMS.items():
    path = OUT / f"{name}_5m_all.pkl"
    if path.exists():
        print(name, "cached", flush=True)
        continue
    t = time.time()
    with ThreadPoolExecutor(6) as ex:
        parts = list(ex.map(lambda ab: fetch(inst, *ab), list(chunks())))
    df = pd.concat([p for p in parts if len(p)]).sort_index()
    df = df[~df.index.duplicated()]
    df.index = df.index.tz_convert("UTC")
    df.columns = ["Open", "High", "Low", "Close", "Volume"]
    df.to_pickle(path)
    print(f"{name}: {len(df):,} bars {df.index[0]} -> {df.index[-1]} in {time.time() - t:.0f}s", flush=True)
print("done", flush=True)
