"""Round 43: same-day-expiry open interest at the open for SPY/QQQ 2022-2026 -> history/theta/oi_{SYM}.pkl"""
import sys
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
import thetadata as T
SYM = sys.argv[1]
exps = [e for e in T.expirations(SYM) if "2022-01-01" <= e <= "2026-12-11"]
def one(e):
    ds = e.replace("-", "")
    try:
        d = T._get("option/history/open_interest", symbol=SYM, expiration=ds, start_date=ds, end_date=ds, strike="*", right="both")
        return d[["expiration", "strike", "right", "open_interest"]] if len(d) else None
    except Exception as x:
        print("err", e, x, flush=True)
with ThreadPoolExecutor(2) as ex:
    out = [r for r in ex.map(one, exps) if r is not None]
pd.concat(out).to_pickle(T.ROOT / "history" / "theta" / f"oi_{SYM}.pkl") if hasattr(T, "ROOT") else pd.concat(out).to_pickle(f"history/theta/oi_{SYM}.pkl")
print(SYM, "days", len(out), flush=True)
