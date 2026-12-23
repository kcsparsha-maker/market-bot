"""Round 54: intraday momentum (noise-area breakout, Zarattini-Barbon-Aziz 2024) traded with 3x ETFs.
See history/preregistered_round54.md."""
import math
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_round22 as R22
import lever3x

ROOT = Path(__file__).resolve().parent
COST = 0.0005
CHECKS = [f"{h:02d}:{m:02d}" for h in range(10, 16) for m in (0, 30)]          # 10:00 .. 15:30
P1, P2, OOS = ("2015-01-01", "2019-12-31"), ("2020-01-01", "2024-05-31"), ("2024-06-01", "2026-12-31")


def bar_before(t):
    h, m = map(int, t.split(":"))
    m -= 5
    if m < 0:
        h, m = h - 1, m + 60
    return f"{h:02d}:{m:02d}"


_F = {}


def frames(m):
    if m not in _F:
        _F[m] = _frames(m)
    return _F[m]


def _frames(m):
    x = R22.load(m).tz_convert("America/New_York")
    x = x[(x.index.time >= pd.Timestamp("09:30").time()) & (x.index.time <= pd.Timestamp("15:55").time())]
    df = pd.DataFrame({"d": x.index.date, "t": x.index.strftime("%H:%M"), "O": x.Open.values, "H": x.High.values,
                       "L": x.Low.values, "C": x.Close.values, "V": x.Volume.values})
    piv = {k: df.pivot_table(index="d", columns="t", values=k) for k in "OHLCV"}
    days = [d for d in piv["C"].index if lever3x.is_session(d) and not lever3x.early_close(d)
            and not np.isnan(piv["O"].loc[d].get("09:30", np.nan)) and not np.isnan(piv["C"].loc[d].get("15:55", np.nan))]
    for k in piv:
        piv[k] = piv[k].loc[days]
    cols = [c for c in piv["C"].columns]
    tp = (piv["H"] + piv["L"] + piv["C"]) / 3
    v = piv["V"].fillna(0).clip(lower=1e-9)
    cumpv, cumv = (tp.ffill(axis=1) * v).cumsum(axis=1), v.cumsum(axis=1)
    vwap = cumpv / cumv
    C = piv["C"].ffill(axis=1)
    o = piv["O"]["09:30"]
    pc = C["15:55"].shift(1)
    price = pd.DataFrame({t: C[bar_before(t)] for t in CHECKS})
    vw = pd.DataFrame({t: vwap[bar_before(t)] for t in CHECKS})
    mv = (price.div(o, axis=0) - 1).abs()
    sig = mv.shift(1).rolling(14).mean()
    out = pd.DataFrame({"open": o, "pc": pc, "close": C["15:55"]})
    return out, price, vw, sig


def fund(i, pc, s):
    return 1 + s * 3 * (i / pc - 1)


def simulate(m, first_only=True, long_only=False):
    day, price, vw, sig = frames(m)
    rows = []
    for d in day.index:
        o, pc, cl = day.loc[d, "open"], day.loc[d, "pc"], day.loc[d, "close"]
        if np.isnan(pc) or sig.loc[d].isna().any():
            continue
        pos, ent, et, n = 0, None, None, 0
        for t in CHECKS:
            p, s_ = price.loc[d, t], sig.loc[d, t]
            ub, lb = max(o, pc) * (1 + s_), min(o, pc) * (1 - s_)
            if pos == 0:
                if first_only and n:
                    continue
                if p > ub:
                    pos, ent, et = 1, p, t
                elif p < lb and not long_only:
                    pos, ent, et = -1, p, t
            elif pos == 1 and p < max(ub, vw.loc[d, t]):
                rows.append((d, et, t, 1, ent, p, pc))
                pos, n = 0, n + 1
            elif pos == -1 and p > min(lb, vw.loc[d, t]):
                rows.append((d, et, t, -1, ent, p, pc))
                pos, n = 0, n + 1
        if pos:
            rows.append((d, et, "16:00", pos, ent, cl, pc))
    t = pd.DataFrame(rows, columns=["day", "t_in", "t_out", "side", "p_in", "p_out", "pc"])
    t["day"] = pd.to_datetime(t.day)
    t["idx"] = t.side * (t.p_out / t.p_in - 1)
    t["ret"] = (1 - COST) ** 2 * fund(t.p_out, t.pc, t.side) / fund(t.p_in, t.pc, t.side) - 1
    return t


def last_half(m, thr=0.005):
    day, price, _, _ = frames(m)
    p = price["15:30"]
    r = p / day.pc - 1
    s = np.sign(r).where(r.abs() >= thr, 0)
    t = pd.DataFrame({"day": pd.to_datetime(day.index), "side": s.values, "p_in": p.values, "p_out": day.close.values,
                      "pc": day.pc.values}).dropna()
    t = t[t.side != 0]
    t["idx"] = t.side * (t.p_out / t.p_in - 1)
    t["ret"] = (1 - COST) ** 2 * fund(t.p_out, t.pc, t.side) / fund(t.p_in, t.pc, t.side) - 1
    return t


def pday(t):
    x = t.groupby("day").ret.sum()
    n = len(x)
    if n < 3:
        return float("nan")
    z = x.mean() / x.std(ddof=1) * math.sqrt(n)
    return 0.5 * math.erfc(z / math.sqrt(2))


def acct(t, a, b):
    x = t[(t.day >= a) & (t.day <= b)].groupby("day").ret.apply(lambda r: np.prod(1 + r) - 1)
    if not len(x):
        return 300.0, 0.0
    cv = 300 * (1 + x).cumprod()
    return float(cv.iloc[-1]), float((cv / cv.cummax() - 1).min())


def line(lab, t):
    if not len(t):
        return f"{lab:34s} n0"
    s = []
    for a, b in (P1, P2, OOS):
        g = t[(t.day >= a) & (t.day <= b)]
        s.append(f"{100*g.ret.mean():+.2f}%" if len(g) else "  n/a")
    bal = [acct(t, a, b)[0] for a, b in (P1, P2, OOS)]
    full, dd = acct(t, "2015-01-01", "2026-12-31")
    return (f"{lab:34s} n{len(t):5d} win {100*(t.ret > 0).mean():3.0f}% mean {100*t.ret.mean():+.3f}% (index move "
            f"{100*t.idx.mean():+.3f}%) p {pday(t):.4f} | 15-19 {s[0]} 20-24/5 {s[1]} OOS {s[2]} | $300 -> "
            f"${bal[0]:,.0f} / ${bal[1]:,.0f} / ${bal[2]:,.0f}; all ${full:,.0f} worst {100*dd:.0f}%")


def main():
    res = {}
    for m in ("SPX", "NDX"):
        t = simulate(m)
        res[m] = t
        print(line(f"B1 {m} first signal{' (PRIMARY)' if m == 'SPX' else ''}", t))
        print(line(f"   {m} long-only", simulate(m, long_only=True)))
        print(line(f"   {m} all signals (re-entry)", simulate(m, first_only=False)))
        print(line(f"   {m} last half hour (0.5%+)", last_half(m)))
    t = res["SPX"]
    t.to_pickle(ROOT / "history" / "long" / "r54_spx_b1.pkl")
    oos = t[t.day >= OOS[0]]
    ok = (t.ret.mean() > 0 and pday(t) < 0.05 and oos.ret.mean() > 0
          and all(acct(t, a, b)[0] > 300 for a, b in (P1, P2, OOS)))
    print("\nB1 verdict:", "PASS (candidate)" if ok else "FAILED")
    print("entry time mix:", t.t_in.value_counts().sort_index().to_dict())
    print("exit at 16:00 share:", f"{100*(t.t_out == '16:00').mean():.0f}%", "| long share:", f"{100*(t.side > 0).mean():.0f}%")


if __name__ == "__main__":
    main()
