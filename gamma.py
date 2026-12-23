"""
Options gamma exposure (GEX) from free Yahoo option chains.

Black-Scholes gamma as in staskh/trading_skills (black_scholes.py / greeks.py), applied to
every strike of the nearest expiries. Standard GEX convention: dealers are assumed long call
gamma (from call overwriters) and short put gamma (from protective-put buyers), so call GEX
counts + and put GEX counts -. It is an approximation; real dealer books are unknown.

  * net GEX > 0  -> dealers hedge against the move (buy dips, sell rips): days tend to be
                    tighter and levels hold more often ("pinned").
  * net GEX < 0  -> dealers hedge with the move: days tend to be wider and breaks run further.
  * zero-gamma flip: the price where net GEX changes sign.
  * gamma walls: strikes with the biggest positive / negative GEX (magnets / accelerants).

There is no free history of option open interest, so this can't be backtested. The bot logs
each day's GEX next to the day's actual range (history/gex_log.csv) so it can be graded later.
"""
from __future__ import annotations

import math
from datetime import date

import numpy as np
import pandas as pd

RATE = 0.04


def bs_gamma(S, K, T, sigma, r=RATE):
    """Vectorised Black-Scholes gamma."""
    S, K, T, sigma = (np.asarray(x, dtype=float) for x in (S, K, T, sigma))
    with np.errstate(divide="ignore", invalid="ignore"):
        d1 = (np.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
        g = np.exp(-0.5 * d1 ** 2) / (np.sqrt(2 * np.pi) * S * sigma * np.sqrt(T))
    return np.nan_to_num(g)


def chain_rows(tk, session: date, max_days: int = 45, max_exp: int = 8) -> pd.DataFrame:
    rows = []
    for e in tk.options:
        ed = date.fromisoformat(e)
        dte = (ed - session).days
        if dte < 0 or dte > max_days:
            continue
        try:
            ch = tk.option_chain(e)
        except Exception:
            continue
        for df, sign in ((ch.calls, 1), (ch.puts, -1)):
            df = df[["strike", "openInterest", "impliedVolatility"]].fillna(0).copy()
            df["sign"] = sign
            df["T"] = max(dte, 0) / 365 + 1 / (365 * 4)     # same-day expiry: ~6h left
            df["exp"] = e
            rows.append(df)
        if len(rows) >= max_exp * 2:
            break
    if not rows:
        return pd.DataFrame()
    out = pd.concat(rows, ignore_index=True)
    out = out[(out.openInterest > 0) & (out.impliedVolatility.between(0.03, 3.0))]
    return out


def gex_at(rows: pd.DataFrame, S: float) -> np.ndarray:
    """Dollar gamma per 1% move, per row, at spot S."""
    g = bs_gamma(S, rows.strike.values, rows["T"].values, rows.impliedVolatility.values)
    return rows.sign.values * g * rows.openInterest.values * 100 * S * S * 0.01


def compute(tk, spot: float, session: date) -> dict | None:
    rows = chain_rows(tk, session)
    if rows.empty or len(rows) < 20:
        return None
    rows = rows[(rows.strike > spot * 0.75) & (rows.strike < spot * 1.25)]
    g = gex_at(rows, spot)
    total = float(g.sum())
    by_k = pd.Series(g, index=rows.strike.values).groupby(level=0).sum()
    near = by_k[(by_k.index > spot * 0.95) & (by_k.index < spot * 1.05)]
    pos_wall = float(near.idxmax()) if len(near) and near.max() > 0 else None
    neg_wall = float(near.idxmin()) if len(near) and near.min() < 0 else None

    grid = np.linspace(spot * 0.92, spot * 1.08, 161)
    prof = np.array([gex_at(rows, s).sum() for s in grid])
    flip = None
    sgn = np.sign(prof)
    idx = np.where(np.diff(sgn) != 0)[0]
    if len(idx):
        cands = []
        for i in idx:   # linear interpolation of the crossing
            a, b = prof[i], prof[i + 1]
            cands.append(grid[i] + (grid[i + 1] - grid[i]) * (-a / (b - a)))
        flip = float(min(cands, key=lambda x: abs(x - spot)))

    bn = total / 1e9
    if bn > 0.5:
        regime, text = "positive", ("Options dealers are positioned to calm moves today (positive gamma). "
                                    "Expect tighter, choppier trading: levels tend to hold and breaks tend to stall.")
    elif bn < -0.5:
        regime, text = "negative", ("Options dealers are positioned to speed up moves today (negative gamma). "
                                    "Expect wider swings: once a level breaks, the move can run.")
    else:
        regime, text = "neutral", "Options dealer positioning is roughly neutral today."
    if flip:
        side = "above" if spot > flip else "below"
        text += (f" The gamma flip is near {flip:.2f}; price is {side} it. "
                 f"{'Dropping under it can make moves faster.' if side == 'above' else 'Getting back over it tends to calm things down.'}")
    return {"total_bn": round(bn, 2), "regime": regime, "flip": round(flip, 2) if flip else None,
            "pos_wall": pos_wall, "neg_wall": neg_wall, "text": text,
            "profile": [[round(float(s), 2), round(float(p) / 1e9, 3)] for s, p in zip(grid[::8], prof[::8])],
            "n_contracts": int(len(rows))}
