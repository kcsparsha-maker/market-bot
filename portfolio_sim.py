"""Descriptive: what the dip-buy rule would have done to an account, 2009-2026, plus a bootstrap for 'next 12 months'.
No new rules: uses the frozen round 18/26/29 trades. Sizing is fixed in advance (not tuned)."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_round27 as R27
import backtest_round29 as R29

ROOT = Path(__file__).resolve().parent
rng = np.random.default_rng(1)


def account(trades, frac, max_open):
    """trades: list of (entry_date, exit_date, ret). Each new trade gets frac of current equity if slots free."""
    eq, cash_curve, open_ = 1.0, {}, []
    events = sorted(trades, key=lambda t: t[0])
    for ent, ex, r in events:
        # settle trades that closed before this entry
        still = []
        for o in open_:
            if o[0] <= ent:
                eq += o[1] * o[2]
            else:
                still.append(o)
        open_ = still
        if len(open_) >= max_open:
            continue
        open_.append((ex, eq * frac, r))
        cash_curve[ent] = eq
    for o in open_:
        eq += o[1] * o[2]
    return eq, pd.Series(cash_curve)


def yearly(trades, frac, max_open):
    out = {}
    for y in range(2009, 2027):
        t = [x for x in trades if x[0].year == y]
        out[y] = round((account(t, frac, max_open)[0] - 1) * 100, 1)
    return out


def boot(trades, frac, max_open, per_year, n=5000):
    rs = np.array([t[2] for t in trades])
    res = []
    for _ in range(n):
        k = rng.poisson(per_year)
        pick = rng.choice(rs, k)
        # assume no more than max_open overlap matters on average: compound sequentially at frac
        eq = 1.0
        for r in pick:
            eq *= 1 + frac * r
        res.append(eq - 1)
    res = np.array(res) * 100
    return {"p5": round(float(np.percentile(res, 5)), 1), "p25": round(float(np.percentile(res, 25)), 1),
            "median": round(float(np.median(res)), 1), "p75": round(float(np.percentile(res, 75)), 1),
            "p95": round(float(np.percentile(res, 95)), 1), "chance_of_loss_pct": round(float((res < 0).mean()) * 100, 1)}


def main():
    out = {}
    # 1) shares, all 34 tickers, 10% of account per trade, up to 10 at once
    spy = R27.get("SPY")
    spy_ok = spy.Close > spy.Close.rolling(200).mean()
    vix = R27.get("^VIX").Close
    sh = []
    for tk in R27.OLD:
        df = R27.get(tk)
        for ent, r, h in R27.sim(df, spy_ok, vix, "V0"):
            if ent >= pd.Timestamp("2009-01-01"):
                ex = df.index[min(df.index.get_loc(ent) + h, len(df) - 1)]
                sh.append((ent, ex, r))
    yrs = 18
    out["shares_34_tickers_10pct_each"] = {"trades": len(sh), "per_year": round(len(sh) / yrs, 1),
                                           "by_year": yearly(sh, 0.10, 10),
                                           "next_12m": boot(sh, 0.10, 10, len(sh) / yrs)}
    # 2) SPY+QQQ call spreads, 5% of account per trade
    cs = []
    for tk, vx in (("SPY", "^VIX"), ("QQQ", "^VXN")):
        c = R29.get(tk)
        v = (R29.get(vx) / 100).reindex(c.index).ffill()
        tr, _ = R29.signals(c, 5)
        for i, j in tr:
            if c.index[i] >= pd.Timestamp("2009-01-01"):
                r = float(R29.structure_ret("D", c.values[i], c.values[j], v.values[i], v.values[j], float(j - i)))
                cs.append((c.index[i], c.index[j], r))
    out["spy_qqq_call_spreads_5pct_each"] = {"trades": len(cs), "per_year": round(len(cs) / yrs, 1),
                                             "by_year": yearly(cs, 0.05, 4),
                                             "next_12m": boot(cs, 0.05, 4, len(cs) / yrs)}
    for k, v in out.items():
        print(k, json.dumps(v))
    (ROOT / "history" / "portfolio_sim.json").write_text(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
