"""Round 43 test B: do option open-interest walls between the level and the target stop strong breaks?"""
import math
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

import backtest_round22 as R22

ROOT = Path(__file__).resolve().parent
M = pickle.loads((ROOT / "history" / "breakscore_model.pkl").read_bytes())
d = pd.read_pickle(ROOT / "history" / "long" / "breaks.pkl")
d["f_side"] = d.side.astype(float)
d = d[(d.day >= "2022-01-01") & d.mkt.isin(["SPX", "NDX"])].reset_index(drop=True)
d["strong"] = M["gbm"].predict(d[M["F"]].values.astype(float)) >= M["thr"]
rows = []
for mkt, etf in (("SPX", "SPY"), ("NDX", "QQQ")):
    oi = pd.read_pickle(ROOT / "history" / "theta" / f"oi_{etf}.pkl")
    oi["day"] = pd.to_datetime(oi.expiration.astype(str))
    tot = oi.groupby(["day", "strike"]).open_interest.sum()
    e = yf.Ticker(etf).history(start="2021-12-01", auto_adjust=False).Close
    e.index = pd.to_datetime(e.index.date)
    days = R22.days_table(mkt)
    for i, r in d[d.mkt == mkt].iterrows():
        if r.day not in tot.index.get_level_values(0) or r.day not in days.index:
            continue
        prev = e[e.index < r.day]
        if not len(prev):
            continue
        ratio = float(prev.iloc[-1]) / float(days.loc[r.day, "prev_close"])
        atr = float(days.loc[r.day, "atr"]) * ratio
        s = tot.loc[r.day]
        lvl = r.f_lvl_dist * r.side * float(days.loc[r.day, "atr"]) + float(days.loc[r.day, "open"])
        L, T = lvl * ratio, (lvl + r.side * 0.5 * float(days.loc[r.day, "atr"])) * ratio
        near = s[(s.index > L - atr) & (s.index < L + atr)]
        band = s[(s.index > min(L, T)) & (s.index < max(L, T))]
        if len(near) < 3:
            continue
        rows.append({"i": i, "wall": bool(len(band) and band.max() >= 2 * near.mean())})
w = pd.DataFrame(rows).set_index("i")
d = d.join(w, how="inner")
print("events with OI", len(d), "| strong", int(d.strong.sum()))
for lab, g in (("STRONG breaks", d[d.strong]), ("all breaks", d)):
    a, b = g[g.wall].push, g[~g.wall].push
    pa, pb = a.mean(), b.mean()
    p0 = (a.sum() + b.sum()) / (len(a) + len(b))
    z = (pb - pa) / math.sqrt(p0 * (1 - p0) * (1 / len(a) + 1 / len(b)))
    print(f"{lab}: wall {pa*100:.0f}% (n{len(a)}) vs no wall {pb*100:.0f}% (n{len(b)}) | diff {(pb-pa)*100:+.0f} pts p={0.5*math.erfc(z/math.sqrt(2)):.3f}")
