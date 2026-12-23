"""Round 21 (history/preregistered_round21.md): stock calls on earnings nights."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

from backtest_round15 import daily, tiers, LO, HI

ROOT = Path(__file__).resolve().parent
RATES = json.loads((ROOT / "history" / "stock_rates.json").read_text())


def earnings_nights(sym, idx):
    e = yf.Ticker(sym).get_earnings_dates(limit=60)
    if e is None or e.empty:
        return set()
    out = set()
    days = list(idx)
    for ts in e.index.tz_convert("America/New_York"):
        d = pd.Timestamp(ts.date())
        if ts.hour >= 16:
            if d in idx:
                out.add(d)
        elif ts.hour < 10:
            prev = [x for x in days if x < d]
            if prev:
                out.add(prev[-1])
    return out


def main():
    spy = daily("SPY")
    vix = yf.Ticker("^VIX").history(start="2011-01-01", end=HI).Close
    vix.index = pd.to_datetime(vix.index.date)
    sd = spy.Close.pct_change().rolling(20).std()
    st = tiers(spy, vix)
    spy_on = st.GOOD | st.STRONG
    E = {"k": 0, "n": 0, "base": 0.0}
    O = {"k": 0, "n": 0, "base": 0.0}
    mv_e, mv_o, per = [], [], {}
    for s, R in RATES.items():
        df = daily(s)
        nxt = df.Open.shift(-1)
        up = nxt > df.Close
        mv = (nxt / df.Close - 1).abs()
        m = (df.index >= LO) & nxt.notna()
        base = float(up[m].mean())
        on = spy_on.reindex(df.index).fillna(False)
        if R["own_ok"]:
            t = tiers(df, vix, sd)
            on = on | t.GOOD | t.STRONG
        en = earnings_nights(s, df.index)
        is_e = df.index.isin(list(en))
        ce, co = m & on & is_e, m & on & ~is_e
        per[s] = {"earn_calls": int(ce.sum()), "earn_up": round(float(up[ce].mean()) * 100, 1) if ce.sum() else None,
                  "other_up": round(float(up[co].mean()) * 100, 1), "base": round(base * 100, 1), "earn_nights_found": len(en)}
        E["k"] += int(up[ce].sum()); E["n"] += int(ce.sum()); E["base"] += base * ce.sum()
        O["k"] += int(up[co].sum()); O["n"] += int(co.sum()); O["base"] += base * co.sum()
        mv_e += list(mv[m & is_e].values); mv_o += list(mv[m & ~is_e].values)
        print(s, per[s], flush=True)

    def pv(D):
        p0 = D["base"] / D["n"]
        z = (D["k"] - D["n"] * p0) / math.sqrt(D["n"] * p0 * (1 - p0))
        return round(D["k"] / D["n"] * 100, 1), round(p0 * 100, 1), round(0.5 * math.erfc(z / math.sqrt(2)), 4)

    e_rate, e_base, e_p = pv(E)
    o_rate, o_base, o_p = pv(O)
    res = {"per_stock": per,
           "earnings_calls": {"n": E["n"], "up": e_rate, "normal": e_base, "p": e_p},
           "other_calls": {"n": O["n"], "up": o_rate, "normal": o_base, "p": o_p},
           "avg_abs_move_pct": {"earnings_nights": round(float(np.mean(mv_e)) * 100, 2), "other_nights": round(float(np.mean(mv_o)) * 100, 2)},
           "skip_earnings_nights": bool(e_p >= 0.10 and o_p < 0.05)}
    (ROOT / "history" / "round21_results.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k != "per_stock"}, indent=1))


if __name__ == "__main__":
    main()
