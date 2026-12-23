"""
Historical US economic releases (actual vs consensus) from Nasdaq's free calendar feed.
Approach adapted from staskh/trading_skills calendar_nasdaq.py: the feed's `date`
parameter is one day ahead, so events for day D are requested with date=D+1.
Saves history/long/econ_calendar.json  {"YYYY-MM-DD": [{event, time, actual, consensus, previous}, ...]}
"""
import json
import time
from datetime import date, timedelta
from pathlib import Path

import requests

OUT = Path(__file__).resolve().parent / "history" / "long" / "econ_calendar.json"
URL = "https://api.nasdaq.com/api/calendar/economicevents"
HEAD = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}


def clean(v):
    v = (v or "").replace("&nbsp;", "").strip()
    return v or None


def fetch_day(d: date):
    for attempt in range(3):
        try:
            r = requests.get(URL, params={"date": (d + timedelta(days=1)).isoformat()}, headers=HEAD, timeout=15)
            if r.status_code == 200:
                rows = ((r.json() or {}).get("data") or {}).get("rows") or []
                return [{"event": clean(x.get("eventName")), "time": clean(x.get("gmt")),
                         "actual": clean(x.get("actual")), "consensus": clean(x.get("consensus")),
                         "previous": clean(x.get("previous"))}
                        for x in rows if x.get("country") == "United States"]
        except Exception:
            pass
        time.sleep(2 * (attempt + 1))
    return None


def main(start=date(2022, 11, 1), threads=8):
    from concurrent.futures import ThreadPoolExecutor, as_completed
    data = json.loads(OUT.read_text()) if OUT.exists() else {}
    days, d = [], start
    while d <= date.today():
        if d.weekday() < 5 and d.isoformat() not in data:
            days.append(d)
        d += timedelta(days=1)
    print("to fetch", len(days), flush=True)
    with ThreadPoolExecutor(threads) as ex:
        futs = {ex.submit(fetch_day, d): d for d in days}
        for n, f in enumerate(as_completed(futs), 1):
            ev = f.result()
            if ev is not None:
                data[futs[f].isoformat()] = ev
            if n % 40 == 0:
                OUT.write_text(json.dumps(data))
                print(n, len(data), flush=True)
    OUT.write_text(json.dumps(data))
    print("done", len(data))


if __name__ == "__main__":
    main()
