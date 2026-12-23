"""Per-ticker dip-buy stats (2009-2026) for the 34 tested tickers (rounds 18 + 26) -> history/dipbuy_rates.json."""
import json
from pathlib import Path

import numpy as np

import backtest_round26 as R26

ROOT = Path(__file__).resolve().parent
TICKERS = ["SPY", "QQQ", "IWM", "DIA"] + R26.GROUPS["funds"] + R26.GROUPS["stocks"]

out = {}
for tk in TICKERS:
    o = R26.one(tk)
    rows = o["2009_2017"] + o["2018_2026"]
    r = np.array([x[0] for x in rows])
    out[tk] = {"trades": len(rows), "win": round(float((r > 0).mean()) * 100, 1),
               "base_win": round(float(np.mean([x[1] for x in rows])) * 100, 1),
               "avg_pct": round(float(r.mean()) * 100, 2), "avg_win_pct": round(float(r[r > 0].mean()) * 100, 2),
               "avg_loss_pct": round(float(r[r <= 0].mean()) * 100, 2), "worst_pct": round(float(r.min()) * 100, 1),
               "avg_days": round(float(np.mean([x[3] for x in rows])), 1), "years": "2009-2026"}
    print(tk, out[tk], flush=True)
(ROOT / "history" / "dipbuy_rates.json").write_text(json.dumps(out, indent=1))
