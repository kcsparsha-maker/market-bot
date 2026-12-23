"""Round 44-B follow-up (descriptive): a real $300 account buying ONE next-expiry call per STRONG/GOOD night
(15:55 ask -> 9:45 bid; SPY first if both fire), skipping nights it can't afford. Same idea as R50-B: can a losing
streak wipe it out?"""
import pandas as pd

from pathlib import Path

ROOT = Path(__file__).resolve().parent


def path(t, start=300.0):
    bal, low, peak, dd, n, skip = start, start, start, 0.0, 0, 0
    for day, g in t.sort_values("day").groupby("day"):
        g = g.sort_values("etf", key=lambda s: s.map({"SPY": 0, "QQQ": 1}))
        r = g.iloc[0]
        if r.cost > bal:
            skip += 1
            continue
        bal += r.ret * r.cost
        n += 1
        low, peak = min(low, bal), max(peak, bal)
        dd = min(dd, bal / peak - 1)
    return bal, low, dd, n, skip


def main():
    t = pd.read_pickle(ROOT / "history" / "long" / "r44b_trades.pkl")
    t = t[(t.entry == "15:55") & (t.exit == "09:45") & t.tier.isin(["STRONG", "GOOD"])]
    for lab, a, b in (("2020-22", "2020-01-01", "2023-01-01"), ("2023-26", "2023-01-01", "2027-01-01"), ("2020-26", "2020-01-01", "2027-01-01")):
        x = t[(t.day >= a) & (t.day < b)]
        bal, low, dd, n, skip = path(x)
        print(f"{lab}: $300 -> ${bal:,.0f} | lowest ${low:,.0f} | worst drop {100*dd:.0f}% | trades {n}, skipped {skip}")


if __name__ == "__main__":
    main()
