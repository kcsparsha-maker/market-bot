"""
Older 5-minute history (2015-2021) from Dukascopy, same source and settings as fetch_history.py.
Saved to history/long/{name}_5m_old.pkl; the 2022+ files are left untouched.
"""
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

import fetch_history as F   # noqa: E402  (re-uses fetch() and SYMS; its own download loop skips cached files)

OUT = Path(__file__).resolve().parent / "history" / "long"
START, END = datetime(2015, 1, 1, tzinfo=timezone.utc), datetime(2022, 1, 3, tzinfo=timezone.utc)


def chunks():
    cur = START
    while cur < END:
        nxt = datetime(cur.year + (cur.month == 12), cur.month % 12 + 1, 1, tzinfo=timezone.utc)
        yield cur, min(nxt, END)
        cur = nxt


for name, inst in F.SYMS.items():
    path = OUT / f"{name}_5m_old.pkl"
    if path.exists():
        print(name, "cached", flush=True)
        continue
    t = time.time()
    with ThreadPoolExecutor(6) as ex:
        parts = list(ex.map(lambda ab: F.fetch(inst, *ab), list(chunks())))
    df = pd.concat([p for p in parts if len(p)]).sort_index()
    df = df[~df.index.duplicated()]
    df.index = df.index.tz_convert("America/New_York")
    df.columns = ["Open", "High", "Low", "Close", "Volume"]
    df.to_pickle(path)
    print(f"{name}: {len(df):,} bars {df.index[0]} -> {df.index[-1]} in {time.time() - t:.0f}s", flush=True)
print("done", flush=True)
