"""Round 58: Bitcoin while US markets are closed vs open (IBIT 2024-26; BTC-USD hourly 2017-26).
history/preregistered_round58.md. Reads cached public JSON only."""
import glob
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

import lever3x

ROOT = Path(__file__).resolve().parent
COST = 0.0005


def pone(x):
    x = pd.Series(x).dropna()
    z = x.mean() / x.std(ddof=1) * math.sqrt(len(x))
    return 0.5 * math.erfc(z / math.sqrt(2))


def btc_hourly():
    rows = []
    for f in glob.glob(str(ROOT / "history" / "crypto" / "btc_1h_*.json")):
        d = json.loads(Path(f).read_text())
        if isinstance(d, list):
            rows += d
    df = pd.DataFrame(rows, columns=["t", "low", "high", "open", "close", "vol"]).drop_duplicates("t").sort_values("t")
    df.index = pd.to_datetime(df.t, unit="s", utc=True).dt.tz_convert("America/New_York")
    return df


def btc_sessions(h):
    """Per NYSE session: price at 9:30 (mid of the 9:00 hour) and at 16:00 (open of the 16:00 hour)."""
    op = h.open
    days = sorted({d for d in h.index.date if lever3x.is_session(d) and not lever3x.early_close(d)})
    rows = []
    for d in days:
        t9 = pd.Timestamp(d).tz_localize("America/New_York") + pd.Timedelta(hours=9)
        t10, t16 = t9 + pd.Timedelta(hours=1), t9 + pd.Timedelta(hours=7)
        if t9 in op.index and t10 in op.index and t16 in op.index:
            rows.append((pd.Timestamp(d), (op[t9] + op[t10]) / 2, op[t16]))
    s = pd.DataFrame(rows, columns=["day", "p930", "p1600"]).set_index("day")
    s["open_ret"] = s.p1600 / s.p930 - 1
    s["closed_ret"] = s.p930 / s.p1600.shift(1) - 1
    return s.dropna()


def etf(sym):
    d = yf.Ticker(sym).history(start="2023-06-01", auto_adjust=True)
    d.index = pd.to_datetime(d.index.date)
    d["on"] = d.Open.shift(-1) / d.Close - 1             # close(t) -> open(t+1)
    d["day"] = d.Close / d.Open - 1
    d["acct"] = (1 - COST) ** 2 * (1 + d.on) - 1
    d["wkend"] = (pd.Series(d.index, index=d.index).shift(-1) - pd.Series(d.index, index=d.index)).dt.days >= 3
    return d.dropna(subset=["on"])


def main():
    print("=== IBIT (real ETF prices) ===")
    ib = etf("IBIT")
    ib = ib[ib.index >= "2024-01-11"]
    p1, p2 = pone(ib.on), pone(ib.on - ib.day)
    print(f"closed (close->open) n{len(ib)} mean {100*ib.on.mean():+.3f}% up {100*(ib.on > 0).mean():.0f}% p {p1:.4f} | "
          f"open (open->close) mean {100*ib.day.mean():+.3f}% | closed-open {100*(ib.on - ib.day).mean():+.3f}% p {p2:.4f}")
    yrs = {}
    for y, g in ib.groupby(ib.index.year):
        bal = 300 * (1 + g.acct).prod()
        bh = 300 * g.Close.iloc[-1] / g.Open.iloc[0]
        yrs[y] = bal
        print(f"   {y}: nights {len(g)} closed {100*g.on.mean():+.3f}% open {100*g.day.mean():+.3f}% | $300 nights-only -> "
              f"${bal:,.0f} (buy&hold ${bh:,.0f})")
    w = ib[ib.wkend]
    print(f"   weekends only: n{len(w)} mean {100*w.on.mean():+.3f}% p {pone(w.on):.3f}")
    cv = 300 * (1 + ib.acct).cumprod()
    print(f"   $300 every night 2024-26: ${cv.iloc[-1]:,.0f}, worst drop {100*(cv/cv.cummax()-1).min():.0f}%")
    try:
        bx = etf("BITX")
        bx = bx[bx.index >= "2024-01-11"]
        cvb = 300 * (1 + bx.acct).cumprod()
        print(f"   info BITX (2x) nights: mean {100*bx.on.mean():+.3f}% vs day {100*bx.day.mean():+.3f}% | $300 -> "
              f"${cvb.iloc[-1]:,.0f} worst {100*(cvb/cvb.cummax()-1).min():.0f}%")
    except Exception as e:
        print("   BITX unavailable:", e)
    print("\n=== BTC-USD hourly (Coinbase), per NYSE session ===")
    s = btc_sessions(btc_hourly())
    eras = {}
    for lab, a, b in (("2017-07..2017", "2017-01-01", "2017-12-31"), ("2018-2020", "2018-01-01", "2020-12-31"),
                      ("2021-2023", "2021-01-01", "2023-12-31"), ("2024-2026 (ETF era)", "2024-01-01", "2026-12-31")):
        g = s[(s.index >= a) & (s.index <= b)]
        d = g.closed_ret - g.open_ret
        eras[lab] = d.mean()
        print(f"{lab:20s} sessions {len(g):4d} | closed {100*g.closed_ret.mean():+.3f}% vs US-open {100*g.open_ret.mean():+.3f}% "
              f"| diff {100*d.mean():+.3f}% p {pone(d):.4f}")
    ok = (ib.on.mean() > 0 and p1 < 0.05 and (ib.on - ib.day).mean() > 0 and p2 < 0.05
          and eras["2018-2020"] > 0 and eras["2021-2023"] > 0 and all(v > 300 for v in yrs.values()))
    print("\nO1 verdict:", "PASS (candidate)" if ok else "FAILED")


if __name__ == "__main__":
    main()
