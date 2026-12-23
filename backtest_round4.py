"""Round 4 (pre-registered in history/preregistered_round4.md): VIX curve and cross-asset stress."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "history"


def load(sym):
    d = yf.Ticker(sym).history(period="max", auto_adjust=False)
    d.index = pd.to_datetime(d.index.date)
    return d


def p_two(k, n, p0):
    if n < 10:
        return 1.0
    return math.erfc(abs(k - n * p0) / math.sqrt(n * p0 * (1 - p0)) / math.sqrt(2))


def main():
    spy = load("SPY")
    px = {s: load(s)["Close"] for s in ("^VIX", "^VIX3M", "^VIX9D", "HYG", "TLT")}
    c, o = spy.Close, spy.Open
    df = pd.DataFrame(index=spy.index)
    df["on"] = o.shift(-1) / c - 1
    df["oc"] = c.shift(-1) / o.shift(-1) - 1
    df["cc"] = c.shift(-1) / c - 1
    r = c.pct_change()
    v, v3, v9 = (px[s].reindex(df.index) for s in ("^VIX", "^VIX3M", "^VIX9D"))
    hyg, tlt = (px[s].reindex(df.index).pct_change() for s in ("HYG", "TLT"))
    sig = {
        "R4-1": ((v > v3).where(v3.notna()), 1, "VIX curve inverted (VIX above VIX3M)"),
        "R4-2": ((v9 / v > 1.10).where(v9.notna()), 1, "Short-term fear spike (VIX9D/VIX > 1.10)"),
        "R4-3": (((hyg <= -0.01) & (r > -0.01)).where(hyg.notna()), -1, "Credit stress (HYG -1%, SPY less)"),
        "R4-4": (((tlt >= 0.015) & (r <= -0.01)).where(tlt.notna()), 1, "Flight to safety (TLT +1.5%, SPY -1%)"),
        "R4-5": ((v / v3 < 0.80).where(v3.notna()), -1, "Complacent curve (VIX/VIX3M < 0.80)"),
    }
    res, plist = {}, []
    for sid, (s, exp, desc) in sig.items():
        d = df.assign(s=s).dropna()
        cut = int(len(d) * 0.6)
        row = {"desc": desc, "expected": exp, "from": str(d.index[0].date()), "split": str(d.index[cut].date())}
        for out in ("on", "oc", "cc"):
            ok = True
            pm = 0
            for nm, part in (("train", d.iloc[:cut]), ("test", d.iloc[cut:])):
                base = float((part[out] > 0).mean())
                on = part[part.s.astype(bool)]
                k, n = int((on[out] > 0).sum()), len(on)
                up = k / n if n else 0
                p = p_two(k, n, base)
                row[f"{out}_{nm}"] = {"n": n, "up": round(up * 100, 1), "base": round(base * 100, 1), "p": round(p, 4),
                                      "avg_bp": round(float(on[out].mean()) * 1e4, 1) if n else None,
                                      "base_bp": round(float(part[out].mean()) * 1e4, 1)}
                ok = ok and n >= 20 and (up - base) * exp > 0
                pm = max(pm, p)
            plist.append((sid, out, pm if ok else 1.0))
        res[sid] = row
    m = len(plist)
    order = sorted(range(m), key=lambda i: plist[i][2])
    cut = 0
    for rank, i in enumerate(order, 1):
        if plist[i][2] <= 0.10 * rank / m:
            cut = rank
    for rank, i in enumerate(order, 1):
        sid, out, p = plist[i]
        res[sid][f"{out}_pass"] = bool(rank <= cut and p < 0.05)
    (OUT / "round4_results.json").write_text(json.dumps(res, indent=1))
    L = ["# Round 4 results", "", "| id | idea | outcome | train up% (normal) | test up% (normal) | test avg bp (normal) | pass |",
         "|---|---|---|---|---|---|---|"]
    nm = {"on": "overnight", "oc": "9:30-4:00", "cc": "close-close"}
    for sid, row in res.items():
        for out in ("on", "oc", "cc"):
            a, b = row[f"{out}_train"], row[f"{out}_test"]
            L.append(f"| {sid} | {row['desc']} | {nm[out]} | {a['up']} ({a['base']}) n={a['n']} p={a['p']} | "
                     f"{b['up']} ({b['base']}) n={b['n']} p={b['p']} | {b['avg_bp']} ({b['base_bp']}) | {'YES' if row[f'{out}_pass'] else 'no'} |")
    (OUT / "round4_report.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
