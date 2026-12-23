"""Round 44 tests C (end-of-day strike magnet) and D (late-day 0DTE straddle buys). See preregistered_round44.md."""
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

from backtest_round44a import Quotes, FEE, pstat

ROOT = Path(__file__).resolve().parent


def line(lab, g, col="ret"):
    if not len(g):
        return f"{lab:38s} n0"
    r = g[col]
    nd, mu, p = pstat(g, col)
    pf = r[r > 0].sum() / max(-r[r < 0].sum(), 1e-9)
    h1, h2 = g[g.day < "2024-01-01"][col].mean(), g[g.day >= "2024-01-01"][col].mean()
    cost = f" cost ${g.cost.mean():4.0f}" if "cost" in g else ""
    return (f"{lab:38s} n{len(g):4d} win {100*(r > 0).mean():3.0f}% mean {100*r.mean():+6.1f}% med {100*r.median():+6.1f}% "
            f"pf {pf:4.2f}{cost} | 22-23 {100*h1:+6.1f}% 24-26 {100*h2:+6.1f}% | p {p:.4f}")


def binom_p(k, n, p0=0.5):
    z = (k - n * p0) / math.sqrt(n * p0 * (1 - p0))
    return 0.5 * math.erfc(z / math.sqrt(2))


def main():
    C, D = [], []
    for etf in ("SPY", "QQQ"):
        close = yf.Ticker(etf).history(start="2019-12-01", auto_adjust=False).Close
        close.index = pd.to_datetime(close.index.date)
        oi = pd.read_pickle(ROOT / "history" / "theta" / f"oi_{etf}.pkl")
        oi["day"] = pd.to_datetime(oi.expiration.astype(str))
        tot = oi.groupby(["day", "strike"]).open_interest.sum()
        oidays = set(tot.index.get_level_values(0))
        for f in sorted((ROOT / "history" / "theta" / etf).glob("q_*_5m.pkl")):
            a, b = f.name.split("_")[1:3]
            if a != b:
                continue
            day = pd.Timestamp(a)
            if day < pd.Timestamp("2020-01-01") or day not in close.index:
                continue
            qs = Quotes(etf, day)
            if not qs.ok:
                continue
            cl = float(close.loc[day])
            # ---- D: late straddles
            for hm in ("14:00", "15:00", "15:30"):
                S = qs.spot(hm)
                if S is None:
                    continue
                kc, kp = qs.strikes(hm, "CALL"), qs.strikes(hm, "PUT")
                ks = sorted(set(kc) & set(kp))
                if not ks:
                    continue
                K = min(ks, key=lambda k: abs(k - S))
                ca, pa = qs.px(hm, K, "CALL", "ask"), qs.px(hm, K, "PUT", "ask")
                cb, pb = qs.px("15:55", K, "CALL", "bid"), qs.px("15:55", K, "PUT", "bid")
                if not ca or not pa:
                    continue
                cost = ca + pa + 2 * FEE
                val = max((cb or 0) - FEE, 0) + max((pb or 0) - FEE, 0)
                D.append({"etf": etf, "day": day, "slot": hm, "ret": (val - cost) / cost, "cost": (ca + pa) * 100})
            # ---- C: magnet
            if day not in oidays:
                continue
            S = qs.spot("15:00")
            if S is None:
                continue
            s = tot.loc[day]
            near = s[(s.index >= S * 0.99) & (s.index <= S * 1.01)]
            if len(near) < 3 or near.max() <= 0:
                continue
            Mk = float(near.idxmax())
            kc, kp = qs.strikes("15:00", "CALL"), qs.strikes("15:00", "PUT")
            ks = sorted(set(kc) & set(kp))
            if not ks:
                continue
            K0 = min(ks, key=lambda k: abs(k - S))
            st = sum((qs.px("15:00", K0, r, "bid") + qs.px("15:00", K0, r, "ask")) / 2 for r in ("CALL", "PUT"))
            if abs(Mk - S) < 0.25 * st:
                continue
            up = Mk > S
            right = "CALL" if up else "PUT"
            cand = [k for k in (kc if up else kp) if (k > S if up else k < S)]
            if not cand:
                continue
            K = min(cand) if up else max(cand)
            a = qs.px("15:00", K, right, "ask")
            bb = qs.px("15:55", K, right, "bid")
            if not a:
                continue
            cost = a + FEE
            C.append({"etf": etf, "day": day, "S": S, "M": Mk, "dist_st": abs(Mk - S) / st, "close": cl,
                      "hit": float(np.sign(cl - S) == np.sign(Mk - S)), "closer": float(abs(cl - Mk) < abs(S - Mk)),
                      "ret": (max((bb or 0) - FEE, 0) - cost) / cost, "cost": a * 100,
                      "oi_share": float(near.max() / near.sum())})
    C, D = pd.DataFrame(C), pd.DataFrame(D)
    C.to_pickle(ROOT / "history" / "long" / "r44c.pkl")
    D.to_pickle(ROOT / "history" / "long" / "r44d.pkl")
    print("=== TEST C: strike magnet at 15:00 (2022-26) ===")
    for lab, g in (("both funds", C), ("SPY", C[C.etf == "SPY"]), ("QQQ", C[C.etf == "QQQ"])):
        k, n = int(g.hit.sum()), len(g)
        h1 = g[g.day < "2024-01-01"].hit.mean()
        h2 = g[g.day >= "2024-01-01"].hit.mean()
        print(f"C1 {lab:10s} close moved toward magnet {100*k/n:.1f}% of {n} days (22-23 {100*h1:.0f}%, 24-26 {100*h2:.0f}%) p {binom_p(k, n):.4f}"
              f" | ended closer {100*g.closer.mean():.0f}%")
    for lab, g in (("C2 option toward magnet, both", C), ("   SPY", C[C.etf == "SPY"]), ("   QQQ", C[C.etf == "QQQ"])):
        print(line(lab, g))
    for lo, hi in ((0.25, 0.5), (0.5, 1.0), (1.0, 9)):
        g = C[(C.dist_st >= lo) & (C.dist_st < hi)]
        print(line(f"   magnet {lo}-{hi} straddles away", g), f"| toward {100*g.hit.mean():.0f}%")
    g = C[C.oi_share >= C.oi_share.quantile(0.75)]
    print(line("   dominant magnet (top 25% OI share)", g), f"| toward {100*g.hit.mean():.0f}%")
    print("\n=== TEST D: buy 0DTE ATM straddle, sell 15:55 ===")
    for slot in ("14:00", "15:00", "15:30"):
        g = D[(D.slot == slot) & (D.day >= "2022-01-01")]
        print(line(f"D {slot} both funds 2022-26", g))
        for etf in ("SPY", "QQQ"):
            print(line(f"   {etf}", g[g.etf == etf]))
        print(line(f"   2020-21 (info)", D[(D.slot == slot) & (D.day < "2022-01-01")]))


if __name__ == "__main__":
    main()
