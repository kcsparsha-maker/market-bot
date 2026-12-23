"""Merge round 15 + 16 into history/stock_rates.json: per stock, normal next-open-higher rate, the rate after SPY's
GOOD/STRONG tier, and after the stock's own GOOD/STRONG selloff (2013-2026). own_ok = own STRONG beat normal in testing."""
import json
from pathlib import Path

import pandas as pd
import yfinance as yf

from backtest_round15 import daily, tiers, score, HI

ROOT = Path(__file__).resolve().parent
H = ROOT / "history"
r15 = json.loads((H / "round15_results.json").read_text())
r16 = json.loads((H / "round16_results.json").read_text())
out = {}
for s in r15["A_market_signal"]:
    a, b = r15["A_market_signal"][s], r15["B_own_selloff"][s]
    out[s] = {"base": a["base"], "spy": {t: a[t] for t in ("GOOD", "STRONG")}, "own": {t: b[t] for t in ("GOOD", "STRONG")},
              "round": 15}
spy = daily("SPY")
vix = yf.Ticker("^VIX").history(start="2011-01-01", end=HI).Close
vix.index = pd.to_datetime(vix.index.date)
spy_sig = tiers(spy, vix)
for s, b in r16["stocks"].items():
    df = daily(s)
    a = score(df, spy_sig.reindex(df.index).fillna(False))
    out[s] = {"base": b["base"], "spy": {t: a[t] for t in ("GOOD", "STRONG")}, "own": {t: b[t] for t in ("GOOD", "STRONG")},
              "round": 16}
for s, v in out.items():
    v["own_ok"] = bool(v["own"]["STRONG"]["up"] > v["base"])
(H / "stock_rates.json").write_text(json.dumps(out, indent=1))
for s, v in out.items():
    print(f"{s:5} normal {v['base']}  after SPY STRONG {v['spy']['STRONG']['up']}%  after own STRONG {v['own']['STRONG']['up']}%  own_ok={v['own_ok']}")
