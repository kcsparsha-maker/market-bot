"""Round 16 (history/preregistered_round16.md): replicate round-15 stock bounce on 12 new stocks; count lean nights."""
import json
from pathlib import Path

import pandas as pd
import yfinance as yf

from backtest_round15 import daily, tiers, score, LO, HI

ROOT = Path(__file__).resolve().parent
NEW = ["JPM", "LLY", "V", "UNH", "XOM", "COST", "NFLX", "AMD", "ORCL", "CRM", "ADBE", "WMT"]
R15 = json.loads((ROOT / "history" / "round15_results.json").read_text())
OLD_OK = ["NVDA", "MSFT", "AMZN", "AVGO", "TSLA"]


def main():
    spy = daily("SPY")
    vix = yf.Ticker("^VIX").history(start="2011-01-01", end=HI).Close
    vix.index = pd.to_datetime(vix.index.date)
    spy_sd = spy.Close.pct_change().rolling(20).std()
    res = {}
    for s in NEW:
        df = daily(s)
        res[s] = score(df, tiers(df, vix, spy_sd))
        r = res[s]
        print(f"{s:5} base {r['base']}  " + "  ".join(f"{t}: {r[t]['up']}% n={r[t]['n']} p={r[t]['p']} avg={r[t]['avg_pct']}%"
                                             for t in ("GOOD", "STRONG")), flush=True)
    verdict = {}
    for t in ("GOOD", "STRONG"):
        above = sum(res[s][t]["up"] > res[s]["base"] for s in NEW)
        sig = sum(res[s][t]["up"] > res[s]["base"] and res[s][t]["p"] < 0.05 for s in NEW)
        verdict[t] = {"above_base": f"{above} of 12", "individually_p<0.05": f"{sig} of 12", "pass": bool(above >= 8 and sig >= 3)}
    print(json.dumps(verdict, indent=1))

    # R16-2: distinct lean nights across passed rules
    passed_new = [s for s in NEW if verdict["STRONG"]["pass"] and res[s]["STRONG"]["up"] > res[s]["base"]]
    spy_t = tiers(spy, vix)
    nights = {}
    for sym in ["SPY", "QQQ", "IWM"] + OLD_OK + passed_new:
        df = daily(sym)
        t = tiers(df, vix) if sym in ("SPY", "QQQ", "IWM") else tiers(df, vix, spy_sd)
        if sym not in ("SPY", "QQQ", "IWM"):
            t = t | spy_t.reindex(t.index).fillna(False)          # SPY's GOOD/STRONG also counts for stocks
        on = (t.GOOD | t.STRONG)
        nxt = df.Open.shift(-1)
        up = (nxt > df.Close)
        for d in on[on & (on.index >= LO) & nxt.notna()].index:
            nights.setdefault(d, []).append((sym, bool(up[d]), bool(t.STRONG[d])))
    weeks = (pd.Timestamp(HI) - pd.Timestamp(LO)).days / 7
    any_up = [sum(u for _, u, _ in v) / len(v) for v in nights.values()]
    spy_only = [u for v in nights.values() for s, u, _ in v if s == "SPY"]
    summary = {"passed_new_stocks": passed_new, "lean_nights": len(nights), "per_week": round(len(nights) / weeks, 2),
               "avg_share_of_calls_right": round(sum(any_up) / len(any_up) * 100, 1),
               "calls_total": sum(len(v) for v in nights.values())}
    print(json.dumps(summary, indent=1))
    (ROOT / "history" / "round16_results.json").write_text(json.dumps({"stocks": res, "verdict": verdict, "nights": summary}, indent=1))


if __name__ == "__main__":
    main()
