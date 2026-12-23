"""Round 5 (history/preregistered_round5.md): selloff bounce, unchanged, on 15 untouched markets."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

OUT = Path(__file__).resolve().parent / "history"
MARKETS = ["^N225", "^GDAXI", "^FTSE", "^HSI", "^STOXX50E", "^AXJO",
           "XLK", "XLF", "XLE", "XLV", "XLY", "XLP", "XLI", "XLU", "XLB"]


def rsi2(c):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=0.5, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=0.5, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def main():
    rows, K, N, E = [], 0, 0, 0.0
    var = 0.0
    for m in MARKETS:
        try:
            px = yf.Ticker(m).history(period="max", auto_adjust=False)
        except Exception as e:
            print(m, "failed", e)
            continue
        px.index = pd.to_datetime(px.index.date)
        px = px[px.index >= "2000-01-01"]
        c, o = px.Close, px.Open
        down = (c < c.shift()).astype(int)
        streak = down.groupby((down == 0).cumsum()).cumsum()
        sig = (streak >= 3) | (rsi2(c) < 10) | (c.pct_change() <= -0.02)
        y = o.shift(-1) / c - 1
        real_open = o.shift(-1) != c          # drop days with no real open printed
        df = pd.DataFrame({"s": sig, "y": y})[real_open].dropna()
        df = df[df.y != 0]
        base = float((df.y > 0).mean())
        on = df[df.s.astype(bool)]
        k, n = int((on.y > 0).sum()), len(on)
        z = (k - n * base) / math.sqrt(n * base * (1 - base))
        p = 0.5 * math.erfc(z / math.sqrt(2))
        rows.append({"market": m, "n": n, "up": round(k / n * 100, 1), "base": round(base * 100, 1), "p": round(p, 4),
                     "avg_bp": round(float(on.y.mean()) * 1e4, 1), "base_bp": round(float(df.y.mean()) * 1e4, 1),
                     "beats": k / n > base, "days": len(df)})
        K, N, E, var = K + k, N + n, E + n * base, var + n * base * (1 - base)
    wins = sum(r["beats"] for r in rows)
    M = len(rows)
    sign_p = sum(math.comb(M, i) for i in range(wins, M + 1)) / 2 ** M
    pooled_z = (K - E) / math.sqrt(var)
    pooled_p = 0.5 * math.erfc(pooled_z / math.sqrt(2))
    verdict = "NOT LUCK" if wins >= 11 and sign_p < 0.06 and pooled_p < 0.01 else "LUCK / US-ONLY"
    res = {"markets": rows, "wins": wins, "of": M, "sign_p": round(sign_p, 4), "pooled_up": round(K / N * 100, 1),
           "pooled_expected": round(E / N * 100, 1), "pooled_p": pooled_p, "verdict": verdict}
    (OUT / "round5_results.json").write_text(json.dumps(res, indent=1))
    L = ["# Round 5: selloff bounce on untouched markets", "",
         "| market | signals | next open higher % | normal % | p | avg bp | normal bp |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['market']} | {r['n']} | {r['up']} | {r['base']} | {r['p']} | {r['avg_bp']} | {r['base_bp']} |")
    L += ["", f"Beat normal in {wins} of {M} markets (sign test p={sign_p:.4f}). Pooled: {K / N * 100:.1f}% vs "
          f"{E / N * 100:.1f}% expected (p={pooled_p:.2e}).", "", f"**Verdict (rule fixed in advance): {verdict}**"]
    (OUT / "round5_report.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
