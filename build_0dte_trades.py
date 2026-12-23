"""Round 37 trade set: 14 candidate SPY 0DTE long trades per day (7 entry times x call/put) with entry features
and real-quote outcomes. -> history/long/odte_trades.pkl"""
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

import backtest_round22 as R22
import backtest_round35_0dte as B35
from openplan import is_fomc

ROOT = Path(__file__).resolve().parent
SYM = os.environ.get("ODTE_SYM", "SPY")
INDEX = {"SPY": "SPX", "QQQ": "NDX"}[SYM]
TIMES = ["10:00", "10:30", "11:00", "11:30", "12:00", "13:00", "14:00"]


def spot_strike(snapq):
    c, p = snapq[snapq.right == "CALL"].set_index("strike"), snapq[snapq.right == "PUT"].set_index("strike")
    b = c.index.intersection(p.index)
    if len(b) < 5:
        return None, None
    m = (c.loc[b, "bid"] + c.loc[b, "ask"]) / 2 - (p.loc[b, "bid"] + p.loc[b, "ask"]) / 2
    S = float(np.median((pd.Series(b, index=b) + m).values))
    return S, float(min(b, key=lambda k: abs(k - S)))


def outcomes(path, entry):
    bids = path.bid.values.astype(float)
    hms = list(path.hm.values)
    if len(bids) < 2:
        return None
    r = bids[1:] / entry - 1
    x3 = float(bids[-1] / entry - 1)
    x1 = x3
    for v in r:
        if v <= -0.20:
            x1 = float(v)
            break
    x2 = x3
    for v in r:
        if v <= -0.20:
            x2 = float(v)
            break
        if v >= 1.0:
            x2 = float(v)
            break
    h0 = int(hms[0][:2]) * 60 + int(hms[0][3:])
    x4 = x3
    for v, hm in zip(r, hms[1:]):
        if v <= -0.20 or v >= 0.50 or int(hm[:2]) * 60 + int(hm[3:]) >= h0 + 120:
            x4 = float(v)
            break
    return {"X1": x1, "X2": x2, "X3": x3, "X4": x4, "mfe": float(r.max()), "mae": float(r.min())}


def main():
    spx = R22.load(INDEX).tz_convert("America/New_York").tz_localize(None)
    spx = spx[(spx.index.time >= pd.Timestamp("09:30").time()) & (spx.index.time < pd.Timestamp("16:00").time())]
    spx["d"] = spx.index.normalize()
    days = R22.days_table(INDEX)
    fed_rows = []
    vix = yf.Ticker("^VIX").history(start="2019-12-01").Open
    vix.index = pd.to_datetime(vix.index.date)
    rows = []
    files = sorted(B35.QDIR.glob("q_*_5m.pkl"))
    for n, f in enumerate(files):
        day = pd.Timestamp(f.name.split("_")[1])
        if day not in days.index:
            continue
        dd = days.loc[day]
        bars = spx[spx.d == day]
        if len(bars) < 70:
            continue
        q = pd.read_pickle(f)
        if not len(q):
            continue
        q["right"] = q["right"].str.upper()
        q["hm"] = q.timestamp.str.slice(11, 16)
        q = q[(q.bid > 0) | (q.hm > "10:00")]
        atr, pdc = float(dd.atr), float(dd.prev_close)
        if is_fomc(day.date()):
            sq = q[(q.hm == "13:55") & (q.bid > 0) & (q.ask > 0)]
            _, Kf = spot_strike(sq)
            if Kf is not None:
                leg = lambda rt, hm: q[(q.right == rt) & (q.strike == Kf) & (q.hm == hm)]
                a = [leg(rt, "13:55") for rt in ("CALL", "PUT")]
                b = {hm: [leg(rt, hm) for rt in ("CALL", "PUT")] for hm in ("14:05", "14:15", "14:30", "15:00", "15:55")}
                if all(len(x) for x in a) and all(len(x) for v in b.values() for x in v):
                    cost = float(a[0].ask.iloc[0] + a[1].ask.iloc[0])
                    fed_rows.append({"day": day, "sym": SYM, "cost": cost,
                                     **{f"r_{hm}": float(v[0].bid.iloc[0] + v[1].bid.iloc[0]) / cost - 1 for hm, v in b.items()}})
        orb = bars[bars.index.time < pd.Timestamp("10:00").time()]
        ohi, olo, o930 = float(orb.High.max()), float(orb.Low.min()), float(bars.Open.iloc[0])
        for t in TIMES:
            sq = q[(q.hm == t) & (q.bid > 0) & (q.ask > 0)]
            S_opt, K = spot_strike(sq)
            if K is None:
                continue
            so_far = bars[bars.index < day + pd.Timedelta(hours=int(t[:2]), minutes=int(t[3:]))]
            if len(so_far) < 6:
                continue
            px = float(so_far.Close.iloc[-1])
            hi, lo = float(so_far.High.max()), float(so_far.Low.min())
            twap = float(so_far.Close.mean())
            mins_left = (16 * 60) - (int(t[:2]) * 60 + int(t[3:]))
            for side, right in ((1, "CALL"), (-1, "PUT")):
                leg = q[(q.right == right) & (q.strike == K) & (q.hm >= t) & (q.hm <= "15:55")].sort_values("hm")
                if len(leg) < 3 or leg.ask.iloc[0] <= 0:
                    continue
                entry = float(leg.ask.iloc[0])
                o = outcomes(leg, entry)
                if o is None:
                    continue
                mid = (float(leg.bid.iloc[0]) + entry) / 2
                broke = (1 if hi > ohi and t != "10:00" else 0) - (1 if lo < olo and t != "10:00" else 0)
                rows.append({
                    "day": day, "t": t, "side": side, **o, "entry": entry,
                    "f_hour": int(t[:2]) + int(t[3:]) / 60,
                    "f_z": side * (px - pdc) / atr,
                    "f_move_open": side * (px - o930) / atr,
                    "f_pos": (px - lo) / (hi - lo) if hi > lo else 0.5,
                    "f_rng": (hi - lo) / atr,
                    "f_vwap": side * (px - twap) / atr,
                    "f_orb": side * broke,
                    "f_gap": side * float(dd.gap_atr),
                    "f_prev_ret": side * float(dd.prev_ret) / float(dd.atr_pct),
                    "f_prev_rng": float(dd.prev_range_atr),
                    "f_atr_pct": float(dd.atr_pct),
                    "f_vix": float(vix.get(day, np.nan)),
                    "f_price_vs_move": mid / (atr * S_opt / pdc * math.sqrt(mins_left / 390) + 1e-9),
                    "f_spread": (entry - float(leg.bid.iloc[0])) / mid if mid > 0 else np.nan,
                    "f_fed": float(is_fomc(day.date())), "f_mon": float(day.dayofweek == 0), "f_fri": float(day.dayofweek == 4)})
                # side-adjust position: for puts, being near the low is "with the move"
                if side == -1:
                    rows[-1]["f_pos"] = 1 - rows[-1]["f_pos"]
        if n % 200 == 0:
            print(n, day.date(), len(rows), flush=True)
    d = pd.DataFrame(rows)
    d["sym"] = SYM
    d.to_pickle(R22.LONG / f"odte_trades_{SYM}.pkl")
    pd.DataFrame(fed_rows).to_pickle(R22.LONG / f"odte_fed_{SYM}.pkl")
    print("fed days", len(fed_rows), flush=True)
    print("trades", len(d), flush=True)


if __name__ == "__main__":
    main()
