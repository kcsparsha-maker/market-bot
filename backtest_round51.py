"""Round 51: favorite-longshot bias in Kalshi S&P 500 daily range contracts. See history/preregistered_round51.md.
Reads cached public JSON only (history/kalshi)."""
import json
import math
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
K = ROOT / "history" / "kalshi"
ET = ZoneInfo("America/New_York")


def fee(p):
    return 0.07 * p * (1 - p) + 0.01


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")


def build():
    ms = json.loads((K / "all_markets_KXINX.json").read_text(encoding="utf-8"))
    rows = []
    for m in ms:
        cf = K / "candles" / f"{m['ticker']}.json"
        if not cf.exists() or m.get("result") not in ("yes", "no"):
            continue
        if m["ticker"].startswith(("INXW", "INXM")):      # weekly/monthly series: not the daily markets pre-registered
            continue
        cs = json.loads(cf.read_text(encoding="utf-8"))
        if not cs:
            continue
        close = datetime.fromisoformat(m["close_time"].replace("Z", "+00:00")).astimezone(ET)
        if close.hour != 16:                       # daily 4pm markets only
            continue
        day = close.date()
        snaps = {}
        for hh in (12, 15):
            ts = int(datetime(day.year, day.month, day.day, hh, 0, tzinfo=ET).timestamp())
            best = None
            for c in cs:
                e = c.get("end_period_ts", 0)
                if e <= ts and (best is None or e > best["end_period_ts"]) and e > ts - 6 * 3600:
                    best = c
            if best:
                yb = best.get("yes_bid", {})
                ya = best.get("yes_ask", {})
                snaps[hh] = (f(yb.get("close_dollars", yb.get("close"))), f(ya.get("close_dollars", ya.get("close"))))
        for hh, (yb, ya) in snaps.items():
            if not (np.isfinite(yb) and np.isfinite(ya)) or ya <= 0 or ya > 1:
                continue
            st = m.get("strike_type") or ("between" if m["ticker"].rsplit("-", 1)[-1].startswith("B") else "tail")
            rows.append({"day": pd.Timestamp(day), "snap": hh, "ticker": m["ticker"], "type": st,
                         "yb": yb, "ya": ya, "mid": (yb + ya) / 2, "yes": m["result"] == "yes"})
    return pd.DataFrame(rows)


def pclust(g, col="ret"):
    x = g.groupby("day")[col].mean()
    n = len(x)
    if n < 3 or x.std() == 0:
        return float("nan")
    t = x.mean() / x.std(ddof=1) * math.sqrt(n)
    return 0.5 * math.erfc(t / math.sqrt(2))


def line(lab, g, col="ret"):
    if not len(g):
        return f"{lab:40s} n0"
    r = g[col]
    h1, h2 = r[g.day < "2024-07-01"].mean(), r[g.day >= "2024-07-01"].mean()
    return (f"{lab:40s} n{len(g):5d} days {g.day.nunique():4d} win {100*(r > 0).mean():4.1f}% mean {100*r.mean():+6.2f}% "
            f"| H1 {100*h1:+6.2f}% H2 {100*h2:+6.2f}% | p {pclust(g, col):.4f}")


def main():
    d = build()
    d.to_pickle(ROOT / "history" / "long" / "r51_kalshi.pkl")
    print("snapshots", len(d), "days", d.day.nunique(), d.day.min().date(), "->", d.day.max().date())
    # calibration
    print("\nCalibration at 12:00 ET (how often Yes won vs its price):")
    g = d[d.snap == 12].copy()
    g["b"] = pd.cut(g.mid, [0, .05, .10, .20, .40, .60, .80, .90, .95, 1.0])
    print(g.groupby("b", observed=True).agg(n=("yes", "size"), price=("mid", "mean"), won=("yes", "mean")).round(3).to_string())
    for hh in (12, 15):
        x = d[(d.snap == hh) & (d.ya <= 0.15) & (d.yb >= 0.02)].copy()
        cost = (1 - x.yb) + fee(1 - x.yb)
        x["ret"] = ((~x.yes).astype(float) - cost) / cost
        tag = " (PRIMARY)" if hh == 12 else ""
        print()
        print(line(f"L buy No on longshots at {hh}:00{tag}", x))
        print(line("   ranges only", x[x.type == "between"]))
        print(line("   tails only", x[x.type != "between"]))
        print(f"   avg No price {100*(1-x.yb).mean():.1f}c, Yes won {100*x.yes.mean():.1f}% vs priced {100*x.mid.mean():.1f}%")
        y = d[(d.snap == hh) & (d.yb >= 0.80)].copy()
        cost = y.ya + fee(y.ya)
        y["ret"] = (y.yes.astype(float) - cost) / cost
        print(line(f"F buy Yes on favorites at {hh}:00", y))


if __name__ == "__main__":
    main()
