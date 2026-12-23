"""Round 44 test B data: overnight-bounce signal nights (live signals.at_close rule, vectorized) and the quotes of the
nearest-expiry options on the signal day and the next morning. -> history/long/overnight_nights_{SYM}.pkl"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import yfinance as yf

import thetadata as t
from backtest_round22 import LONG

SYM = sys.argv[1] if len(sys.argv) > 1 else "SPY"


def rsi2(c):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=0.5, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=0.5, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def nights(sym, start="2018-01-01"):
    """Same logic as signals.at_close, for every day."""
    px = yf.Ticker(sym).history(start=start, auto_adjust=False)
    vx = yf.Ticker("^VIX").history(start=start, auto_adjust=False).Close
    px.index, vx.index = pd.to_datetime(px.index.date), pd.to_datetime(vx.index.date)
    c, h, l = px.Close, px.High, px.Low
    down = (c < c.shift()).astype(int)
    streak = down.groupby((down == 0).cumsum()).cumsum()
    v = vx.reindex(px.index).ffill()
    parts = pd.DataFrame({"H3": streak >= 3, "H4": rsi2(c) < 10, "H6": c / c.shift() - 1 <= -0.02,
                          "H8": v / v.shift() - 1 >= 0.20})
    on = parts.any(axis=1)
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr_prev = tr.rolling(14).mean().shift()
    above200 = c > c.rolling(200).mean()
    calm = (h - l) / atr_prev <= 1.1
    vix_hi = v > 19
    tier = pd.Series(None, index=px.index, dtype=object)
    tier[on] = "BASIC"
    tier[on & above200] = "GOOD"
    tier[on & above200 & (calm | vix_hi)] = "STRONG"
    df = pd.DataFrame({"close": c, "open": px.Open, "tier": tier})
    df["next_day"] = list(df.index[1:]) + [pd.NaT]
    return df


def main():
    df = nights(SYM)
    df = df[(df.index >= "2020-01-02") & (df.index <= "2026-12-10")].copy()
    sig = df[df.tier.notna()].copy()
    rest = df[df.tier.isna()]
    rng = np.random.default_rng(44)
    ctrl = rest.loc[sorted(rng.choice(rest.index, size=min(300, len(rest)), replace=False))].copy()
    ctrl["tier"] = "CONTROL"
    use = pd.concat([sig, ctrl]).sort_index()
    exps = t.expirations(SYM)
    use["exp"] = [next((e for e in exps if e > str(d.date())), None) for d in use.index]
    print(SYM, "signal nights", sig.tier.value_counts().to_dict(), "control", len(ctrl), flush=True)
    jobs = []
    for d, r in use.iterrows():
        if r.exp is None or pd.isna(r.next_day):
            continue
        jobs.append((r.exp, str(d.date())))
        jobs.append((r.exp, str(r.next_day.date())))
    jobs = sorted(set(jobs))

    def one(j):
        for k in range(3):
            try:
                return j, len(t.quote_day(SYM, j[0], j[1], "5m", strike_range=12))
            except Exception as ex:
                err = ex
                time.sleep(3 * (k + 1))
        return j, f"fail {err}"

    t0 = time.time()
    with ThreadPoolExecutor(2) as ex:
        for i, (j, n) in enumerate(ex.map(one, jobs)):
            if i % 100 == 0 or isinstance(n, str):
                print(i, len(jobs), j, n, f"{time.time() - t0:.0f}s", flush=True)
    use.to_pickle(LONG / f"overnight_nights_{SYM}.pkl")
    print("done", flush=True)


if __name__ == "__main__":
    main()
