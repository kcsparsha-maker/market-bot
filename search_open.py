"""Round 10 (history/preregistered_round10.md): sealed open-session pattern search.
Writes history/round10_results.json and history/round10_report.md."""
import itertools
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "history"
X = pd.read_pickle(OUT / "long" / "open_days10.pkl").sort_index()
X["on_ret_atr"] = X.on_ret / X.atr_pct
X["pre_60_atr"] = X.pre_60 / X.atr_pct
X["prev_ret_atr"] = X.prev_ret / X.atr_pct
X["so_far_atr"] = (X.p1400 - X.o930) / X.atr
for k in range(5):
    X[f"dow{k}"] = (X.dow == k).astype(float)
SEAL = "2021-01-01"
MIN_N, TOP = 100, 25

F930 = ["gap_atr", "on_ret_atr", "on_range_atr", "on_pos", "pre_60_atr", "pre_30", "prev_ret_atr", "prev_range_atr",
        "prev_clv", "prev_cc", "open_vs_prev_high_atr", "open_vs_prev_low_atr", "eur", "jpy", "on_vol_rel",
        "ndx_minus_spx_on", "atr_pct"]
FLAGS930 = ["gap_vs_prev", "dow0", "dow1", "dow2", "dow3", "dow4"]
F1000 = F930 + ["r30_atr", "pos30", "rng30_atr", "p1000_vs_pdc_atr"]
FLAGS1000 = FLAGS930 + ["broke_onh", "broke_onl", "broke_pdh", "broke_pdl", "filled30"]
F1400 = F1000 + ["so_far_atr"]
TARGETS = {"9:30->10:00": ("r30", F930, FLAGS930), "9:30->10:30": ("r60", F930, FLAGS930), "9:30->4:00": ("r_day", F930, FLAGS930),
           "10:00->10:30": ("t_1000_1030", F1000, FLAGS1000), "10:00->11:00": ("t_1000_1100", F1000, FLAGS1000),
           "10:00->4:00": ("t_1000_close", F1000, FLAGS1000), "2:00->4:00": ("t_1400_close", F1400, FLAGS1000)}


def wilson_lo(k, n, z=1.2816):
    p = k / n
    return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def p_one(k, n, p0):
    if n < 10:
        return 1.0
    return 0.5 * math.erfc((k - n * p0) / math.sqrt(n * p0 * (1 - p0)) / math.sqrt(2))


def conditions(S, feats, flags):
    out = []
    for c in feats:
        v = S[c].dropna()
        for q in (0.1, 0.2, 0.3):
            t = float(v.quantile(q))
            out.append((f"{c} <= {t:.4g}", c, "le", t))
        for q in (0.7, 0.8, 0.9):
            t = float(v.quantile(q))
            out.append((f"{c} > {t:.4g}", c, "gt", t))
    for c in flags:
        if c == "gap_vs_prev":
            out += [("open above yesterday's high", c, "eq", 1.0), ("open below yesterday's low", c, "eq", -1.0),
                    ("open inside yesterday's range", c, "eq", 0.0)]
        else:
            out += [(c, c, "eq", 1.0), (f"not {c}", c, "eq", 0.0)]
    return out


def mask(df, cond):
    _, c, op, t = cond
    v = df[c].values
    return (v <= t) if op == "le" else (v > t) if op == "gt" else (v == t)


def main():
    spx, ndx = X[X.sym == "SPX"], X[X.sym == "NDX"]
    S = spx[spx.index < SEAL]
    tested = []
    for tname, (tcol, feats, flags) in TARGETS.items():
        s = S.dropna(subset=[tcol])
        s = s[s[tcol] != 0]
        y = s[tcol].values
        conds = conditions(s, feats, flags)
        M = {c[0]: mask(s, c) for c in conds}
        base_up = float((y > 0).mean())
        rows = []
        for combo in [()] + [(a,) for a in M] + list(itertools.combinations(M, 2)):
            m = np.ones(len(s), bool)
            for nm in combo:
                m &= M[nm]
            n = int(m.sum())
            if n < MIN_N:
                continue
            yy = y[m]
            ku = int((yy > 0).sum())
            for side, k, base in ((1, ku, base_up), (-1, n - ku, 1 - base_up)):
                rows.append((wilson_lo(k, n) - base, combo, side, n, k / n, base, float((yy * side).mean())))
        rows.sort(key=lambda r: -r[0])
        cmap = {c[0]: c for c in conds}
        picked, seen = [], set()
        for r in rows:
            key = (frozenset(r[1]), r[2])
            if key in seen:
                continue
            seen.add(key)
            picked.append(r)
            if len(picked) >= TOP:
                break
        for score, combo, side, n, hit, base, avg in picked:
            res = {"target": tname, "rule": " AND ".join(combo) or "every day", "call": "UP" if side > 0 else "DOWN",
                   "search_n": n, "search_per_week": round(n / len(s) * 5, 2), "search_hit": round(hit * 100, 1),
                   "search_base": round(base * 100, 1), "search_avg_bp": round(avg * 1e4, 2)}
            for nm, part in (("spx", spx[spx.index >= SEAL]), ("ndx", ndx[ndx.index >= SEAL])):
                p_ = part.dropna(subset=[tcol])
                p_ = p_[p_[tcol] != 0]
                m = np.ones(len(p_), bool)
                for c in combo:
                    m &= mask(p_, cmap[c])
                yy = p_[tcol].values[m]
                k = int((np.sign(yy) == side).sum())
                nn = len(yy)
                b = float((np.sign(p_[tcol].values) == side).mean())
                res[f"{nm}_n"], res[f"{nm}_hit"], res[f"{nm}_base"] = nn, round(k / nn * 100, 1) if nn else None, round(b * 100, 1)
                res[f"{nm}_p"] = p_one(k, nn, b)
                res[f"{nm}_avg_bp"] = round(float((yy * side).mean()) * 1e4, 2) if nn else None
                res[f"{nm}_per_week"] = round(nn / len(p_) * 5, 2)
            tested.append(res)
    # Benjamini-Hochberg over all sealed SPX tests
    m = len(tested)
    order = sorted(range(m), key=lambda i: tested[i]["spx_p"])
    cut = 0
    for rank, i in enumerate(order, 1):
        if tested[i]["spx_p"] <= 0.10 * rank / m:
            cut = rank
    for rank, i in enumerate(order, 1):
        t = tested[i]
        t["bh_ok"] = rank <= cut
        t["pass"] = bool(t["bh_ok"] and t["spx_hit"] is not None and t["spx_hit"] > t["spx_base"]
                         and t["ndx_hit"] is not None and t["ndx_hit"] > t["ndx_base"] and (t["spx_avg_bp"] or 0) > 1)
    (OUT / "round10_results.json").write_text(json.dumps({"tests": m, "results": tested}, indent=1))
    L = [f"# Round 10: sealed open-session search ({m} sealed tests, BH 10%)", "",
         "| target | rule | call | search % (normal) /wk | SPX 2021-26 % (normal) n p | NDX 2021-26 % (normal) | SPX avg bp | pass |",
         "|---|---|---|---|---|---|---|---|"]
    for t in sorted(tested, key=lambda t: t["spx_p"]):
        L.append(f"| {t['target']} | {t['rule']} | {t['call']} | {t['search_hit']} ({t['search_base']}) {t['search_per_week']} | "
                 f"{t['spx_hit']} ({t['spx_base']}) n={t['spx_n']} p={t['spx_p']:.4f} | {t['ndx_hit']} ({t['ndx_base']}) | "
                 f"{t['spx_avg_bp']} | {'YES' if t['pass'] else ''} |")
    (OUT / "round10_report.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L[:45]))
    print("passed:", sum(t["pass"] for t in tested), "of", m)


if __name__ == "__main__":
    main()
