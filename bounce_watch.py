"""Watches SPY for the user's own one-day bounce/breakdown rules and alerts. Never places trades."""
import json, time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
HERE = Path(__file__).parent
CFG, STATE, OUT, BEAT = (HERE / "logs" / f for f in
    ("bounce_watch.json", "bounce_state.json", "bounce_alerts.jsonl", "bounce_beat.txt"))
TOL, CHASE, TARGET = 0.10, 1.00, 1.10


def evaluate(bars, levels, floor):
    """bars: finished regular-hours 5m bars [(end 'HH:MM', o, h, l, c)]. Returns [(key, kind, text)] in order."""
    ev, pos = [], None                       # pos = the day's single setup
    st = {l: {"hit": False, "up": 0, "dn": 0, "low": None, "high": None, "broke": False} for l in levels}
    for end, o, h, l, c in bars:
        if pos and not pos["over"]:
            call = pos["side"] == "CALL"
            if (c < pos["stop"]) if call else (c > pos["stop"]):
                pos["over"] = True
                ev.append(("fail", "OUT", f"SELL your {pos['side'].lower()} now if you have one. The setup failed (SPY {c:.2f}). Done for today."))
            elif not pos["hit"] and ((h >= pos["px"] + TARGET) if call else (l <= pos["px"] - TARGET)):
                pos["hit"] = True
                ev.append(("target", "TARGET", f"Check your {pos['side'].lower()} now. If it's up 30%, SELL. If not, keep your stop where it is."))
            if not pos["over"] and end >= "15:45":
                pos["over"] = True
                ev.append(("time", "OUT", "3:45 PM. SELL now if you still have the option. Don't hold overnight."))
            continue
        if pos:
            continue
        for lv in levels:
            s = st[lv]
            if l <= lv + TOL and not s["hit"]:
                s["hit"] = True
                ev.append((f"hit{lv:g}", "WATCH", f"Don't buy yet. SPY hit {lv:g}. Wait for my next alert."))
            if not s["hit"]:
                continue
            s["low"] = l if s["low"] is None else min(s["low"], l)
            s["high"] = h if s["dn"] == 0 else max(s["high"], h)
            s["up"], s["dn"] = (s["up"] + 1, 0) if c > lv else (0, s["dn"] + 1 if c < lv else 0)
            ok = "09:45" <= end <= "15:30"
            if s["up"] >= 2 and ok and c - lv <= CHASE:
                pos = {"side": "CALL", "px": c, "stop": s["low"], "over": False, "hit": False}
                ev.append(("entry", "CALL", f"SPY bounced off {lv:g}. Your CALL rules are met."))
                break
            if s["dn"] >= 2 and not s["broke"] and "09:45" <= end:
                s["broke"] = True
                if lv == min(levels) and ok and lv - c <= CHASE:
                    pos = {"side": "PUT", "px": c, "stop": max(s["high"], lv), "over": False, "hit": False}
                    ev.append(("entry", "PUT", f"SPY broke {lv:g}. Your PUT rules are met. No calls."))
                    break
                nxt = max([x for x in levels if x < lv], default=floor)
                ev.append((f"broke{lv:g}", "NO CALL", f"Don't buy. SPY broke {lv:g}. Wait for {nxt:g}."))
        if not pos and end >= "15:30" and not any(e[0] == "none" for e in ev):
            ev.append(("none", "NO TRADE", "Don't buy anything today. Your setup never came. Keep the $100."))
    return ev


def contract(side, exp, budget=100):
    """Nearest option at or under budget, with its price gap."""
    try:
        import yfinance as yf
        ch = yf.Ticker("SPY").option_chain(exp)
        d = ch.calls if side == "CALL" else ch.puts
        d = d[(d.bid > 0) & (d.ask > 0) & (d.ask * 100 <= budget)]
        tight = d[((d.ask - d.bid) / d.ask < 0.04) & (d.ask * 100 >= budget / 2)]
        r = (tight if len(tight) else d).sort_values("ask").iloc[-1]
        gap = (r.ask - r.bid) / r.ask * 100
        if gap >= 4:
            return " SKIP IT: the price gap is too wide right now."
        m, d8 = exp[5:].split("-")
        return (f" If you take it: 1 SPY ${r.strike:g} {side.lower()}, exp {int(m)}/{int(d8)}, limit ${r.ask:.2f}. "
                f"Sell at ${r.ask * 1.3:.2f}. Stop ${r.ask * .85:.2f}. Skip if it costs over ${r.ask * 1.05:.2f}.")
    except Exception:
        return " Couldn't get an option price. Skip it unless the price gap in Robinhood is under 4%."


def tick(hist, alert, log):
    cfg = json.loads(CFG.read_text())
    n = datetime.now(ET); day = str(n.date()); hm = n.strftime("%H:%M")
    if day != cfg["date"] or not "09:30" <= hm <= "16:05":
        return
    df = hist("SPY", "1d", "5m")
    bars = []
    for t, r in df.iterrows():
        e = t + timedelta(minutes=5)
        if str(t.date()) == day and "09:30" <= t.strftime("%H:%M") < "16:00" and e <= n - timedelta(seconds=5):
            bars.append((e.strftime("%H:%M"), r.Open, r.High, r.Low, r.Close))
    if not bars:
        return
    last = datetime.strptime(f"{day} {bars[-1][0]}", "%Y-%m-%d %H:%M").replace(tzinfo=ET)
    if (n - last).total_seconds() < 720:     # only counts as alive when prices are fresh
        BEAT.write_text(str(time.time()))
    st = json.loads(STATE.read_text()) if STATE.exists() else {}
    sent = st.get("sent", []) if st.get("date") == day else []
    for key, kind, text in evaluate(bars, cfg["levels"], cfg["floor"]):
        if key in sent:
            continue
        if kind in ("CALL", "PUT"):
            text += contract(kind, cfg["exp"])
        sent.append(key)
        STATE.write_text(json.dumps({"date": day, "sent": sent}))
        with OUT.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"t": n.isoformat(), "kind": kind, "text": text}) + "\n")
        alert(f"SPY watch: {kind}", text, "bull" if kind == "CALL" else "bear" if kind == "PUT" else "warn", sym="SPY")


def run(hist, alert, log):
    while True:
        try:
            if CFG.exists():
                tick(hist, alert, log)
        except Exception as e:
            log("errors.log", f"bounce_watch: {e!r}")
        time.sleep(20)
