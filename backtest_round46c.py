"""Round 46-C (descriptive): E4 robustness — slippage, 2x instead of 3x, and 1-year outcome spread for $300."""
import numpy as np
import pandas as pd

import backtest_round46 as R


def main():
    Praw = {s: R.px(s, False) for s in R.LEV}
    out = []
    for lev_name, LEV in (("3x", {"SPY": "UPRO", "QQQ": "TQQQ", "IWM": "TNA", "DIA": "UDOW"}),
                          ("2x", {"SPY": "SSO", "QQQ": "QLD", "IWM": "UWM", "DIA": "DDM"})):
        R.LEV = LEV
        P = {s: R.px(s, True) for s in list(LEV) + list(LEV.values())}
        cal = P["SPY"].index[(P["SPY"].index >= R.W0) & (P["SPY"].index <= R.W1)]
        pos = R.signals(Praw)
        pos = [(k, a, b, LEV[{v: kk for kk, v in {"SPY": "UPRO", "QQQ": "TQQQ", "IWM": "TNA", "DIA": "UDOW"}.items()}[i]] if i in ("UPRO", "TQQQ", "TNA", "UDOW") else i)
               for k, a, b, i in pos]
        for slip in (0.0, 0.0005, 0.001):
            R.SLIP = slip
            cv = R.run(pos, P, cal)
            yrs = (cv.index[-1] - cv.index[0]).days / 365.25
            dd = (cv / cv.cummax() - 1).min()
            out.append((lev_name, slip, cv.iloc[-1], 100 * ((cv.iloc[-1] / 300) ** (1 / yrs) - 1), 100 * dd))
            if slip == 0.0005:
                d = cv.pct_change().dropna()
                rng = np.random.default_rng(7)
                months = [g.values for _, g in d.groupby([d.index.year, d.index.month])]
                sims = []
                for _ in range(5000):
                    pick = rng.integers(0, len(months), 12)
                    sims.append(np.prod([np.prod(1 + months[i]) for i in pick]) - 1)
                sims = np.array(sims)
                print(f"{lev_name}: one random year from $300 (month-block bootstrap of 2013-26): median ${300*(1+np.median(sims)):.0f}, "
                      f"1-in-10 bad ${300*(1+np.quantile(sims, .1)):.0f}, 1-in-10 good ${300*(1+np.quantile(sims, .9)):.0f}, "
                      f"lose money {100*(sims < 0).mean():.0f}% of years, double {100*(sims >= 1).mean():.1f}%")
    R.SLIP = 0.0005
    print("\nlev slip/side  final $   CAGR  worstDD")
    for lev_name, slip, fin, cagr, dd in out:
        print(f"{lev_name}  {100*slip:.2f}%   ${fin:7,.0f}  {cagr:5.1f}%  {dd:5.0f}%")


if __name__ == "__main__":
    main()
