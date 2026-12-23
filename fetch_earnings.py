"""Round 47 data: Yahoo earnings dates for 40 stocks + ThetaData end-of-day quotes (all strikes) of the first expiry
after each report, from 6 sessions before the last pre-report close to that close. -> history/long/earn_events.pkl"""
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import yfinance as yf

import thetadata as T

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "history" / "theta" / "eod_all"
SYMS = ("AAPL MSFT AMZN GOOGL META NVDA TSLA NFLX AMD INTC MU CSCO BAC WFC C JPM F GM T PFE MRNA KO NKE DIS SBUX "
        "PYPL UBER LYFT SNAP ROKU SHOP ZM PLTR SOFI HOOD RIVN DKNG BA CCL AAL").split()


def eod_all(sym, exp, start, end):
    f = CACHE / f"{sym}_{exp}_{start}_{end}.pkl"
    if f.exists():
        return pd.read_pickle(f)
    d = T._get("option/history/eod", symbol=sym, expiration=exp, strike="*", right="both",
               start_date=start, end_date=end)
    if len(d):
        d["date"] = pd.to_datetime(d["created"].str.slice(0, 10))
        d = d[["date", "strike", "right", "bid", "ask", "close", "volume"]]
    f.parent.mkdir(parents=True, exist_ok=True)
    d.to_pickle(f)
    return d


def events():
    spy = yf.Ticker("SPY").history(start="2019-12-01").index
    cal = pd.DatetimeIndex(pd.to_datetime(spy.date))
    rows = []
    for s in SYMS:
        e = None
        for _ in range(3):
            try:
                e = yf.Ticker(s).get_earnings_dates(limit=40)
                break
            except Exception:
                time.sleep(3)
        if e is None or not len(e):
            print("no dates", s, flush=True)
            continue
        e = e[e["Reported EPS"].notna()]
        for ts in e.index:
            day = pd.Timestamp(ts.date())
            if not (pd.Timestamp("2020-03-01") <= day <= pd.Timestamp("2026-12-01")):
                continue
            amc = ts.hour >= 16
            pi = cal.searchsorted(day, side="right") - 1 if amc else cal.searchsorted(day, side="left") - 1
            if pi < 6 or pi >= len(cal):
                continue
            P = cal[pi]
            rows.append({"sym": s, "report": day, "amc": amc, "P": P, "e5": cal[pi - 5], "e3": cal[pi - 3], "e1": cal[pi - 1]})
        time.sleep(1)
    return pd.DataFrame(rows)


def main():
    ev = events()
    print("events", len(ev), "symbols", ev.sym.nunique(), flush=True)
    exps = {}
    for s in ev.sym.unique():
        try:
            exps[s] = T.expirations(s)
        except Exception:
            exps[s] = []
    def pick(r):
        x = [e for e in exps.get(r.sym, []) if (e > str(r.report.date()) if r.amc else e >= str(r.report.date()))]
        return x[0] if x else None
    ev["exp"] = ev.apply(pick, axis=1)
    ev = ev[ev.exp.notna()].reset_index(drop=True)
    ev.to_pickle(ROOT / "history" / "long" / "earn_events.pkl")

    def one(r):
        for k in range(3):
            try:
                return len(eod_all(r.sym, r.exp, r.e5.strftime("%Y%m%d"), r.P.strftime("%Y%m%d")))
            except Exception as ex:
                err = ex
                time.sleep(3 * (k + 1))
        return f"fail {err}"

    t0 = time.time()
    with ThreadPoolExecutor(2) as ex:
        for i, n in enumerate(ex.map(one, [r for _, r in ev.iterrows()])):
            if i % 100 == 0 or isinstance(n, str):
                print(i, len(ev), n, f"{time.time() - t0:.0f}s", flush=True)
    print("phase 1 done", flush=True)
    # ---- phase 2 (Round 48): post-report option, 21-45 DTE, D1 .. D1+10 sessions
    spy = yf.Ticker("SPY").history(start="2019-12-01").index
    cal = pd.DatetimeIndex(pd.to_datetime(spy.date))
    rows = []
    for s, g in ev.groupby("sym"):
        px = yf.Ticker(s).history(start="2019-12-01", auto_adjust=False).Close
        px.index = pd.to_datetime(px.index.date)
        for _, r in g.iterrows():
            i1 = cal.searchsorted(r.P, side="right")
            if i1 + 10 >= len(cal):
                continue
            d1, d10, d5 = cal[i1], cal[i1 + 10], cal[i1 + 5]
            if d1 not in px.index or r.P not in px.index or d10 not in px.index:
                continue
            ret = float(px[d1] / px[r.P] - 1)
            if abs(ret) < 0.05:
                continue
            c = [e for e in exps.get(s, []) if 21 <= (pd.Timestamp(e) - d1).days <= 45]
            mon = [e for e in c if 15 <= pd.Timestamp(e).day <= 21 and pd.Timestamp(e).dayofweek == 4]
            ex2 = (mon or c or [None])[0]
            if ex2 is None:
                continue
            rows.append({"sym": s, "P": r.P, "d1": d1, "d5": d5, "d10": d10, "ret": ret, "exp2": ex2,
                         "drift10": float(px[d10] / px[d1] - 1)})
        time.sleep(0.5)
    pe = pd.DataFrame(rows)
    pe.to_pickle(ROOT / "history" / "long" / "earn_post.pkl")
    print("post events", len(pe), flush=True)

    def two(r):
        for k in range(3):
            try:
                return len(eod_all(r.sym, r.exp2, r.d1.strftime("%Y%m%d"), r.d10.strftime("%Y%m%d")))
            except Exception as ex:
                err = ex
                time.sleep(3 * (k + 1))
        return f"fail {err}"

    with ThreadPoolExecutor(2) as ex:
        for i, n in enumerate(ex.map(two, [r for _, r in pe.iterrows()])):
            if i % 100 == 0 or isinstance(n, str):
                print("p2", i, len(pe), n, f"{time.time() - t0:.0f}s", flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    main()
