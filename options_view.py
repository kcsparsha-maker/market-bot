"""Options panel for the website: a compact chain around the money (free delayed Yahoo data, cached 5 minutes).
Display only: no trade calls are made from it."""
from __future__ import annotations

import math
import time

import yfinance as yf

_C: dict = {}


def _num(x, nd=2):
    try:
        x = float(x)
        return None if math.isnan(x) else round(x, nd)
    except Exception:
        return None


def chain(sym: str, exp: str | None = None, width: int = 8) -> dict:
    key = (sym, exp)
    hit = _C.get(key)
    if hit and hit[0] > time.time() - 300:
        return hit[1]
    tk = yf.Ticker(sym)
    exps = list(tk.options or [])
    if not exps:
        return {"symbol": sym, "error": f"No listed options found for {sym}."}
    e = exp if exp in exps else exps[0]
    h = tk.history(period="5d", interval="1m", prepost=False)
    spot = float(h.Close.dropna().iloc[-1]) if len(h) else float(tk.fast_info["last_price"])
    ch = tk.option_chain(e)
    c, p = ch.calls.set_index("strike"), ch.puts.set_index("strike")
    ks = sorted(set(c.index) | set(p.index), key=lambda k: abs(k - spot))[: 2 * width]
    ks.sort()
    rows = []
    for k in ks:
        r = {"strike": float(k), "itm_call": k < spot}
        for side, df in (("c", c), ("p", p)):
            if k in df.index:
                x = df.loc[k]
                r[side] = {"bid": _num(x.get("bid")), "ask": _num(x.get("ask")), "last": _num(x.get("lastPrice")),
                           "vol": int(_num(x.get("volume"), 0) or 0), "oi": int(_num(x.get("openInterest"), 0) or 0),
                           "iv": _num(100 * float(x.get("impliedVolatility") or 0), 1)}
        rows.append(r)
    atm = min(ks, key=lambda k: abs(k - spot))
    def mid(df):
        if atm not in df.index:
            return float("nan")
        b, a = float(df.loc[atm, "bid"] or 0), float(df.loc[atm, "ask"] or 0)
        return (b + a) / 2 if b > 0 and a > 0 else float(df.loc[atm, "lastPrice"])
    straddle = mid(c) + mid(p)
    tot = lambda df, f: int(df[f].fillna(0).sum())
    out = {"symbol": sym, "spot": round(spot, 2), "exp": e, "exps": exps[:10], "rows": rows, "atm": float(atm),
           "move": _num(straddle), "move_pct": _num(100 * straddle / spot),
           "pc_vol": _num(tot(p, "volume") / max(tot(c, "volume"), 1)), "pc_oi": _num(tot(p, "openInterest") / max(tot(c, "openInterest"), 1)),
           "quotes_live": bool((c["bid"].fillna(0) > 0).any()), "call_vol": tot(c, "volume"), "put_vol": tot(p, "volume"), "asof": time.strftime("%H:%M")}
    _C[key] = (time.time(), out)
    return out
