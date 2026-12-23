"""Round 20 (history/preregistered_round20.md): opening-range breaks, do they hold into the close?"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
H = ROOT / "history"
LONG = H / "long"


def load(sym):
    if sym in ("SPX", "NDX"):
        d = pd.read_pickle(LONG / f"{sym}_5m.pkl")
        o = pd.read_pickle(LONG / f"{sym}_5m_old.pkl")
        d = pd.concat([o[o.index < d.index[0]], d])
    else:
        d = pd.read_pickle(LONG / f"{sym}_5m_all.pkl")
    return d.tz_convert("America/New_York")


def breaks(sym):
    d = load(sym)
    d = d[(d.index.time >= pd.Timestamp("09:30").time()) & (d.index.time <= pd.Timestamp("15:55").time())]
    rows = []
    for day, g in d.groupby(d.index.date):
        if len(g) < 70 or g.index[0].time() != pd.Timestamp("09:30").time() or g.index[-1].time() != pd.Timestamp("15:55").time():
            continue
        orb = g[g.index.time < pd.Timestamp("10:00").time()]
        rest = g[g.index.time >= pd.Timestamp("10:00").time()]
        hi, lo, close = float(orb.High.max()), float(orb.Low.min()), float(g.Close.iloc[-1])
        up = (rest.High > hi).values
        dn = (rest.Low < lo).values
        iu = np.argmax(up) if up.any() else 10 ** 6
        idn = np.argmax(dn) if dn.any() else 10 ** 6
        if iu == idn == 10 ** 6 or iu == idn:
            continue
        side = "up" if iu < idn else "down"
        held = close > hi if side == "up" else close < lo
        rows.append({"date": pd.Timestamp(day), "side": side, "held": bool(held)})
    return pd.DataFrame(rows).set_index("date")


def pv(k, n):
    z = (k - n * 0.5) / math.sqrt(n * 0.25)
    return 0.5 * math.erfc(z / math.sqrt(2))


def summarize(b):
    k, n = int(b.held.sum()), len(b)
    u, dd = b[b.side == "up"], b[b.side == "down"]
    return {"n": n, "held": round(k / n * 100, 1), "p": round(pv(k, n), 4),
            "up_held": round(float(u.held.mean()) * 100, 1), "down_held": round(float(dd.held.mean()) * 100, 1)}


def main():
    res = {}
    for sym in ("SPX", "NDX", "DOW", "RUT"):
        b = breaks(sym)
        res[sym] = {"2015_2020": summarize(b[b.index < "2021-01-01"]), "2021_2026": summarize(b[b.index >= "2021-01-01"])}
        print(sym, res[sym], flush=True)
    ok = all(res[s][w]["held"] > 50 and res[s][w]["p"] < 0.05 for s in ("SPX", "NDX") for w in ("2015_2020", "2021_2026"))
    ok = ok and all(res[s]["2021_2026"]["held"] > 50 for s in ("DOW", "RUT"))
    # R20-2: quiet vs wild forecast days (SPX/NDX)
    X = pd.read_pickle(LONG / "open_days_full.pkl")
    R8 = json.loads((H / "round8_results.json").read_text())["R8-2 first-30 range size"]
    X["abs_gap"], X["abs_pre"], X["mon"] = X.gap_atr.abs(), X.pre_60.abs() / X.atr_pct, (X.dow == 0).astype(float)
    FE = list(R8["mu"])
    X = X.dropna(subset=FE)
    X["F"] = np.exp(R8["weights"]["bias"] + sum(R8["weights"][k] * (X[k] - R8["mu"][k]) / R8["sd"][k] for k in FE))
    r2 = {}
    for sym in ("SPX", "NDX"):
        b = breaks(sym).join(X[X.sym == sym][["F"]], how="inner")
        lab = np.where(b.F < 0.85 * 0.34, "quiet", np.where(b.F > 1.2 * 0.34, "wild", "normal"))
        r2[sym] = {l: summarize(b[lab == l]) for l in ("quiet", "normal", "wild") if (lab == l).sum() > 30}
    res["R20-2"] = r2
    res["verdict"] = {"pass": bool(ok)}
    (H / "round20_results.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({"R20-2": r2, "verdict": res["verdict"]}, indent=1))


if __name__ == "__main__":
    main()
