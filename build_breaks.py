"""Round 42: every level-break event with entry features and PUSH/STAYS outcomes. -> history/long/breaks.pkl"""
import numpy as np
import pandas as pd
import yfinance as yf

import backtest_round22 as R22

MKTS = ("SPX", "NDX", "DOW", "RUT")


def main():
    vix = yf.Ticker("^VIX").history(start="2014-06-01").Open
    vix.index = pd.to_datetime(vix.index.date)
    rows = []
    for m in MKTS:
        b = R22.load(m).tz_convert("America/New_York").tz_localize(None)
        b = b[(b.index.time >= pd.Timestamp("09:30").time()) & (b.index.time < pd.Timestamp("16:00").time())]
        b["d"] = b.index.normalize()
        days = R22.days_table(m)
        dc = b.groupby("d").Close.last()
        sma20, sma200 = dc.rolling(20).mean().shift(1), dc.rolling(200).mean().shift(1)
        for day, g in b.groupby("d"):
            if day not in days.index or len(g) < 70:
                continue
            dd = days.loc[day]
            atr = float(dd.atr)
            if not np.isfinite(atr) or atr <= 0:
                continue
            o = float(g.Open.iloc[0])
            orb = g[g.index.time < pd.Timestamp("10:00").time()]
            lv = {("PD", 1): float(dd.prev_high), ("PD", -1): float(dd.prev_low),
                  ("OR", 1): float(orb.High.max()), ("OR", -1): float(orb.Low.min())}
            C, H, L = g.Close.values, g.High.values, g.Low.values
            tms = g.index
            buf = 0.03 * atr
            for (typ, sd), lvl in lv.items():
                if not np.isfinite(lvl):
                    continue
                if sd * (o - lvl) > 0 and typ == "PD":
                    continue                       # opened already beyond: not a break during the day
                beyond = sd * (C - lvl) > buf
                for i in range(1, len(C)):
                    t = tms[i]
                    if t.time() < pd.Timestamp("10:00").time() or t.time() > pd.Timestamp("15:00").time():
                        continue
                    if beyond[i] and beyond[i - 1] and not (i >= 2 and beyond[i - 2]):
                        tgt = lvl + sd * 0.5 * atr
                        push = False
                        for k in range(i + 1, len(C)):
                            if tms[k].time() > pd.Timestamp("15:55").time():
                                break
                            if sd * ((H[k] if sd > 0 else L[k]) - tgt) >= 0:
                                push = True
                                break
                            if sd * (C[k] - lvl) < 0:
                                break
                        px = C[i]
                        hi, lo = H[: i + 1].max(), L[: i + 1].min()
                        other = lv[("OR" if typ == "PD" else "PD", sd)]
                        rows.append({
                            "mkt": m, "day": day, "type": typ, "side": sd, "push": push,
                            "stays": bool(sd * (C[-1] - lvl) > 0),
                            "f_hour": t.hour + t.minute / 60, "f_pd": float(typ == "PD"),
                            "f_gap": sd * float(dd.gap_atr), "f_from_open": sd * (px - o) / atr,
                            "f_z": sd * (px - float(dd.prev_close)) / atr, "f_rng": (hi - lo) / atr,
                            "f_last30": sd * (px - C[max(0, i - 6)]) / atr,
                            "f_prev_ret": sd * float(dd.prev_ret) / float(dd.atr_pct),
                            "f_prev_rng": float(dd.prev_range_atr), "f_atr_pct": float(dd.atr_pct),
                            "f_vix": float(vix.get(day, np.nan)),
                            "f_trend20": sd * (float(dc.shift(1).get(day, np.nan)) - float(sma20.get(day, np.nan))) / atr,
                            "f_above200": sd * np.sign(float(dc.shift(1).get(day, np.nan)) - float(sma200.get(day, np.nan))),
                            "f_both": float(np.isfinite(other) and sd * (px - other) > 0),
                            "f_lvl_dist": sd * (lvl - o) / atr})
                        break
        print(m, len(rows), flush=True)
    d = pd.DataFrame(rows)
    d.to_pickle(R22.LONG / "breaks.pkl")
    print("events", len(d))


if __name__ == "__main__":
    main()
