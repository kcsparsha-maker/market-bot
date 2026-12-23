"""Round 66 V: volume profile HVN/LVN + shapes (history/preregistered_round66.md)."""
import math, warnings; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
import backtest_round22 as R
N = lambda x: 0.5 * (1 + math.erf(x / 2 ** .5))
def run(m):
    b = R.load(m); b.index = b.index.tz_convert("America/New_York")
    t = b.index.hour * 60 + b.index.minute
    b = b[(b.index.dayofweek < 5) & (t >= 570) & (t < 960)]
    days = [(k, g) for k, g in b.groupby(b.index.date) if len(g) >= 70]
    dl = pd.DataFrame({"H": [g.High.max() for _, g in days], "L": [g.Low.min() for _, g in days], "C": [g.Close.iloc[-1] for _, g in days],
                       "O": [g.Open.iloc[0] for _, g in days]}, index=[k for k, _ in days])
    trr = pd.concat([dl.H - dl.L, (dl.H - dl.C.shift()).abs(), (dl.L - dl.C.shift()).abs()], axis=1).max(axis=1)
    atr = trr.rolling(14).mean().shift(1)
    v1, v2, v3 = [], [], []
    for i in range(6, len(days)):
        day, g = days[i]
        A = atr.iloc[i]
        if not A > 0: continue
        prior = pd.concat([x for _, x in days[i - 5:i]])
        ref = prior.Close.iloc[-1]; w = ref * 0.001
        tp = (prior.High + prior.Low + prior.Close) / 3
        bins = np.floor(tp / w).astype(int); vol = prior.Volume.groupby(bins).sum()
        lo, hi = int(np.floor(prior.Low.min() / w)), int(np.floor(prior.High.max() / w))
        vol = vol.reindex(range(lo, hi + 1), fill_value=0)
        if len(vol) < 10 or vol.sum() <= 0: continue
        q70, q30 = vol.quantile(.7), vol.quantile(.3)
        cls = {k: ("H" if v >= q70 else "L" if v <= q30 else "M") for k, v in vol.items()}
        # V2 shape of the prior day
        pd_ = days[i - 1][1]; tp1 = (pd_.High + pd_.Low + pd_.Close) / 3
        pv = pd_.Volume.groupby(np.floor(tp1 / w)).sum(); poc = pv.idxmax() * w
        pos = (poc - pd_.Low.min()) / max(pd_.High.max() - pd_.Low.min(), 1e-9)
        shape = "P" if pos >= 2 / 3 else "b" if pos <= 1 / 3 else "D"
        v2.append((day, shape, g.Close.iloc[-1] > g.Open.iloc[0]))
        # V1 / V3 bars
        O, C, H, L = g.Open.values, g.Close.values, g.High.values, g.Low.values
        hv = sorted(k for k, c in cls.items() if c == "H")
        prevc = None
        for j in range(len(g)):
            k = int(np.floor(O[j] / w)); c = cls.get(k)
            if c in ("H", "L"):
                v1.append((day.year, c, abs(C[j] - O[j]) / A))
            if j > 0 and c == "L" and cls.get(int(np.floor(O[j - 1] / w))) != "L" and j < len(g) - 6:
                up = O[j] > O[j - 1]
                tgt = next((h * w for h in hv if h > k), None) if up else next(((h + 1) * w for h in reversed(hv) if h < k), None)
                if tgt is None: continue
                dist = abs(tgt - O[j])
                hit = (H[j:].max() >= tgt) if up else (L[j:].min() <= tgt)
                # baseline: random later bar same day, same direction, same distance
                js = range(0, len(g) - 6)
                base = np.mean([(H[q:].max() >= O[q] + dist) if up else (L[q:].min() <= O[q] - dist) for q in js])
                v3.append((day.year, hit, base))
    return pd.DataFrame(v1, columns=["yr", "c", "mv"]), pd.DataFrame(v2, columns=["day", "shape", "up"]), pd.DataFrame(v3, columns=["yr", "hit", "base"])
for m in ["SPX", "NDX", "NVDA", "TSLA"]:
    a, s, z = run(m)
    piv = a.groupby(["yr", "c"]).mv.mean().unstack(); ratio = piv.L / piv.H - 1
    print(f"\n{m} V1: LVN bars move {100*(a[a.c=='L'].mv.mean()/a[a.c=='H'].mv.mean()-1):+.1f}% vs HVN bars; years >=+15%: {(ratio>=.15).sum()}/{len(ratio)}  by year: " + " ".join(f"{y}:{100*r:+.0f}" for y, r in ratio.items()))
    s["day"] = pd.to_datetime(s.day)
    for nm, part in (("2015-21", s[s.day < "2022"]), ("2022-26", s[s.day >= "2022"])):
        P, B, D = (part[part["shape"] == k].up for k in "PbD")
        print(f"  V2 {nm}: next day up after P {P.mean()*100:.1f}% (n={len(P)}), D {D.mean()*100:.1f}%, b {B.mean()*100:.1f}% (n={len(B)}), P-b {100*(P.mean()-B.mean()):+.1f}")
    n = len(z); hr, br = z.hit.mean(), z.base.mean(); se = math.sqrt((z.base * (1 - z.base)).sum()) / n
    print(f"  V3: after entering a thin zone, next fat zone reached {hr*100:.1f}% vs same-distance baseline {br*100:.1f}% ({100*(hr-br):+.1f} pts, p={1-N((hr-br)/se):.4f}, n={n})")
