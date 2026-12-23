"""Download SPY 0DTE 5-minute quotes (strikes near the money) for every same-day expiry 2020-2026 via ThetaData."""
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import thetadata as t

SYM = sys.argv[1] if len(sys.argv) > 1 else "SPY"
exps = [e for e in t.expirations(SYM) if "2020-01-01" <= e <= "2026-12-11"]
print(SYM, len(exps), "expirations", flush=True)


def one(e):
    for k in range(3):
        try:
            d = t.quote_day(SYM, e, e, "5m", strike_range=12)
            return e, len(d)
        except Exception as ex:
            time.sleep(3 * (k + 1))
            err = ex
    return e, f"fail {err}"


t0 = time.time()
with ThreadPoolExecutor(2) as ex:
    for i, (e, n) in enumerate(ex.map(one, exps)):
        if i % 50 == 0 or isinstance(n, str):
            print(i, e, n, f"{time.time() - t0:.0f}s", flush=True)
print("done", flush=True)
