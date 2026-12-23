"""Round 36 (history/preregistered_round36.md): long 0DTE calls/puts with stops and trailing exits, real quotes."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_round22 as R22
import backtest_round35_0dte as B35
from backtest_round29 import summarize

ROOT = Path(__file__).resolve().parent
rng = np.random.default_rng(36)
H1_END = pd.Timestamp("2023-07-01")
EXITS = ("F1", "F2", "F3")


def path(q, right, K, t0):
    s = q[(q.right == right) & (q.strike == K)].copy()
    s["hm"] = s.timestamp.str.slice(11, 16)
    s = s[(s.hm >= t0) & (s.hm <= "15:55")].set_index("hm")
    return s[["bid", "ask"]]


def run_exit(p, ex):
    if len(p) < 2 or p.ask.iloc[0] <= 0:
        return None
    entry = float(p.ask.iloc[0])
    peak = 0.0
    for hm, row in p.iloc[1:].iterrows():
        b = float(row.bid)
        r = b / entry - 1
        if r <= -0.20:
            return r
        if ex == "F3" and r >= 1.0:
            return r
        if ex == "F2":
            peak = max(peak, b)
            if peak / entry - 1 >= 0.5 and b <= 0.7 * peak:
                return r
    return float(p.bid.iloc[-1]) / entry - 1


def main():
    spx = R22.load("SPX").tz_convert("America/New_York").tz_localize(None)
    spx = spx[(spx.index.time >= pd.Timestamp("09:30").time()) & (spx.index.time < pd.Timestamp("16:00").time())]
    days = R22.days_table("SPX")
    res_rows = []
    for f in sorted(B35.QDIR.glob("q_*_5m.pkl")):
        exp = f.name.split("_")[1]
        day = pd.Timestamp(exp)
        q = pd.read_pickle(f)
        if not len(q):
            continue
        q["right"] = q["right"].str.upper()
        a10 = B35.snap(q, "10:00")
        c10, p10 = a10[a10.right == "CALL"].set_index("strike"), a10[a10.right == "PUT"].set_index("strike")
        both = c10.index.intersection(p10.index)
        if len(both) < 5:
            continue
        mids = (c10.loc[both, "bid"] + c10.loc[both, "ask"]) / 2 - (p10.loc[both, "bid"] + p10.loc[both, "ask"]) / 2
        S = float(np.median((pd.Series(both, index=both) + mids).values))
        K = float(min(both, key=lambda k: abs(k - S)))
        z = float(days.z_T30.get(day, np.nan))
        sides = {"D3": "CALL", "D4": "CALL" if rng.random() < 0.5 else "PUT"}
        if np.isfinite(z) and abs(z) >= 0.6:
            sides["D1"] = "CALL" if z > 0 else "PUT"
        entries = {k: ("10:00", v, K) for k, v in sides.items()}
        # D2 opening-range break on SPX 5m bars
        b = spx[spx.index.normalize() == day]
        if len(b) > 60:
            orb = b[b.index.time < pd.Timestamp("10:00").time()]
            hi, lo = orb.High.max(), orb.Low.min()
            after = b[(b.index.time >= pd.Timestamp("10:00").time()) & (b.index.time < pd.Timestamp("14:00").time())]
            for ts, r in after.iterrows():
                side = "CALL" if r.Close > hi else "PUT" if r.Close < lo else None
                if side:
                    t_in = (ts + pd.Timedelta(minutes=5)).strftime("%H:%M")      # bar close time
                    snapq = B35.snap(q, t_in)
                    cc, pp = snapq[snapq.right == "CALL"].set_index("strike"), snapq[snapq.right == "PUT"].set_index("strike")
                    bb = cc.index.intersection(pp.index)
                    if len(bb) >= 5:
                        m2 = (cc.loc[bb, "bid"] + cc.loc[bb, "ask"]) / 2 - (pp.loc[bb, "bid"] + pp.loc[bb, "ask"]) / 2
                        S2 = float(np.median((pd.Series(bb, index=bb) + m2).values))
                        entries["D2"] = (t_in, side, float(min(bb, key=lambda k: abs(k - S2))))
                    break
        for dname, (t0, side, k) in entries.items():
            p = path(q, side, k, t0)
            for ex in EXITS:
                r = run_exit(p, ex)
                if r is not None:
                    res_rows.append({"day": day, "D": dname, "E": ex, "r": r})
    d = pd.DataFrame(res_rows)
    out = {}
    for (dn, ex), g in d.groupby(["D", "E"]):
        o = {}
        for h, m in (("H1", g.day < H1_END), ("H2", g.day >= H1_END)):
            s = summarize(g[m].r.values)
            s["big_wins_pct"] = round(float((g[m].r >= 1).mean()) * 100, 1)
            s["avg_loss_pct"] = round(float(g[m].r[g[m].r <= 0].mean()) * 100, 1)
            s["avg_win_pct"] = round(float(g[m].r[g[m].r > 0].mean()) * 100, 1)
            o[h] = s
        out[f"{dn} {ex}"] = o
    for k, o in out.items():
        dn, ex = k.split()
        ctrl = out.get(f"D4 {ex}")
        o["pass"] = bool(dn != "D4" and all(o[h]["avg_pct"] > 0 and o[h]["pf"] > 1.2 and o[h]["avg_pct"] > ctrl[h]["avg_pct"] for h in ("H1", "H2")))
        a, b2 = o["H1"], o["H2"]
        print(f"{k:6s} H1 n{a['n']} win{a['win']} avg{a['avg_pct']}% pf{a['pf']} big{a['big_wins_pct']} W{a['avg_win_pct']} L{a['avg_loss_pct']} | H2 n{b2['n']} win{b2['win']} "
              f"avg{b2['avg_pct']}% pf{b2['pf']} big{b2['big_wins_pct']} W{b2['avg_win_pct']} L{b2['avg_loss_pct']} | PASS={o['pass']}", flush=True)
    (ROOT / "history" / "round36b_results.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
