"""Waits for the next bounce_watch alert, a stalled feed, or the end of the session, prints it, exits."""
import json, sys, time
from datetime import datetime
from bounce_watch import OUT, BEAT, CFG, ET
day = json.loads(CFG.read_text())["date"]
seen = int(sys.argv[1]) if len(sys.argv) > 1 else 0
while True:
    L = OUT.read_text(encoding="utf-8").splitlines() if OUT.exists() else []
    if len(L) > seen:
        print(f"seen={len(L)}"); print("\n".join(L[seen:])); break
    n = datetime.now(ET); d, hm = str(n.date()), n.strftime("%H:%M")
    if d > day or (d == day and hm >= "16:00"):
        print("SESSION OVER"); break
    if d == day and "09:50" <= hm < "15:55" and time.time() - (float(BEAT.read_text()) if BEAT.exists() else 0) > 900:
        print("FEED STALLED: no fresh SPY prices for 15 minutes"); break
    time.sleep(10)
