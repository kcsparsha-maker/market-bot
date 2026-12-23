"""Round 66 G: GEX walls + gamma flip (history/preregistered_round66.md)."""
import math, warnings; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf
N = lambda x: 0.5 * (1 + math.erf(x / 2 ** .5))
def phi(x): return math.exp(-x * x / 2) / math.sqrt(2 * math.pi)
oi = pd.read_pickle("history/theta/oi_SPY.pkl"); oi["expiration"] = pd.to_datetime(oi.expiration)
d = yf.Ticker("SPY").history(period="max", auto_adjust=False)[["Open", "High", "Low", "Close"]]; d.index = d.index.tz_localize(None).normalize()
vix = yf.Ticker("^VIX").history(period="max").Close; vix.index = vix.index.tz_localize(None).normalize()
pc = d.Close.shift(1); rng = (d.High - d.Low) / pc
d["ER"] = rng.shift(1).rolling(10).mean(); d["U"] = (d.High - d.Open) / d.Open; d["D"] = (d.Open - d.Low) / d.Open
d["VIX"] = vix.reindex(d.index).shift(1)
tr = d[(d.index >= "2010") & (d.index < "2020")].dropna()
UU, DD = np.sort((tr.U / tr.ER).values), np.sort((tr.D / tr.ER).values)
cdf = lambda arr, x: np.searchsorted(arr, x, side="right") / len(arr)
rows = []
for day, g in oi.groupby("expiration"):
    if day not in d.index: continue
    r = d.loc[day]
    if np.isnan(r.ER) or np.isnan(r.VIX): continue
    o = r.Open
    c = g[(g.right == "CALL") & (g.strike > o) & (g.strike <= o * 1.03)]
    p = g[(g.right == "PUT") & (g.strike < o) & (g.strike >= o * 0.97)]
    if c.empty or p.empty: continue
    cw = c.loc[c.open_interest.idxmax(), "strike"]; pw = p.loc[p.open_interest.idxmax(), "strike"]
    # gamma flip: net GEX (calls +, puts -) by spot, flat IV = VIX, T = 6.5h
    T = 6.5 / 24 / 365; iv = r.VIX / 100
    K = g.strike.values; sgn = np.where(g.right == "CALL", 1, -1); w = g.open_interest.values
    def gex(S):
        dd = (np.log(S / K) + iv * iv / 2 * T) / (iv * math.sqrt(T))
        return float((sgn * w * np.exp(-dd * dd / 2) / (S * iv * math.sqrt(T))).sum())
    grid = np.linspace(o * 0.97, o * 1.03, 121); vals = [gex(S) for S in grid]
    flip = None
    for i in range(1, len(grid)):
        if (vals[i - 1] < 0) != (vals[i] < 0):
            if flip is None or abs(grid[i] - o) < abs(flip - o): flip = grid[i]
    above = (gex(o) > 0) if flip is None else (o > flip)
    rows.append(dict(day=day, cw=cw, pw=pw, cw_hold=r.High <= cw, pw_hold=r.Low >= pw,
                     cw_base=cdf(UU, (cw / o - 1) / r.ER), pw_base=cdf(DD, (1 - pw / o) / r.ER), above=above))
x = pd.DataFrame(rows)
print("days", len(x), x.day.min().date(), x.day.max().date())
def test(h, b, name):
    n = len(h); a = h.mean(); e = b.mean(); se = math.sqrt((b * (1 - b)).sum()) / n
    z = (a - e) / se; p = 1 - N(z)
    print(f"{name}: held {a*100:.1f}% vs same-distance baseline {e*100:.1f}%  diff {100*(a-e):+.1f} pts  p={p:.4f}  n={n}")
test(x.cw_hold, x.cw_base, "G1 call wall = ceiling")
test(x.pw_hold, x.pw_base, "G1 put wall = floor")
for yr, g in x.groupby(x.day.dt.year):
    print("  ", yr, f"call {100*(g.cw_hold.mean()-g.cw_base.mean()):+.1f}  put {100*(g.pw_hold.mean()-g.pw_base.mean()):+.1f}  n={len(g)}")
both = x.cw_hold & x.pw_hold
a, b = both[x.above], both[~x.above]
pp = (a.sum() + b.sum()) / len(both); se = math.sqrt(pp * (1 - pp) * (1 / len(a) + 1 / len(b))) if len(b) else float("nan")
z = (a.mean() - b.mean()) / se if len(b) else float("nan")
print(f"G2 gamma flip: both walls held {a.mean()*100:.1f}% above flip (n={len(a)}) vs {b.mean()*100:.1f}% below (n={len(b)}), diff {100*(a.mean()-b.mean()):+.1f}, p={1-N(z):.4f}")
bb = (x.cw_base * x.pw_base)
print(f"   baseline both-hold expected: above {bb[x.above].mean()*100:.1f}%, below {bb[~x.above].mean()*100:.1f}%")
