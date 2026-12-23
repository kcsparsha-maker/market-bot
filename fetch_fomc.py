"""Scheduled FOMC announcement dates (last day of each scheduled meeting), 1994-2026, from federalreserve.gov.
Writes history/long/fomc_dates.json."""
import json
import re
from datetime import date
from pathlib import Path

import requests

OUT = Path(__file__).resolve().parent / "history" / "long" / "fomc_dates.json"
H = {"User-Agent": "Mozilla/5.0 (research script)"}
MONTHS = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August",
                                      "September", "October", "November", "December"], 1)}


def last_day(text, year):
    """'January 31-February 1' -> date(year,2,1); 'March 17-18' -> date(year,3,18); 'Apr/May 30-1' handled."""
    text = text.replace("&nbsp;", " ").strip()
    s = re.match(r"([A-Za-z]{3})[a-z]*/([A-Za-z]{3})[a-z]*\s+\d+\s*-\s*(\d+)", text)   # 'Jan/Feb 31-1'
    if s:
        abbr = {k[:3]: v for k, v in MONTHS.items()}
        return date(year, abbr[s.group(2).title()], int(s.group(3)))
    m = re.match(r"([A-Z][a-z]+)\s+(\d+)(?:\s*-\s*(?:([A-Z][a-z]+)\s+)?(\d+))?", text)
    if not m or m.group(1) not in MONTHS:
        return None
    mon = MONTHS[m.group(3)] if m.group(3) in MONTHS else MONTHS[m.group(1)]
    day = int(m.group(4) or m.group(2))
    if m.group(4) and not m.group(3) and int(m.group(4)) < int(m.group(2)):   # e.g. 'April 30-1' -> May 1
        mon += 1
    return date(year, mon, day)


def main():
    dates = set()
    for y in range(1994, 2021):
        t = requests.get(f"https://www.federalreserve.gov/monetarypolicy/fomchistorical{y}.htm", headers=H, timeout=60).text
        for h in re.findall(r"<h5[^>]*>([^<]*)</h5>", t):
            if "Meeting" not in h or re.search(r"unscheduled|conference|call", h, re.I):
                continue
            d = last_day(h.split("Meeting")[0], y)
            if d:
                dates.add(d)
    t = requests.get("https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm", headers=H, timeout=60).text
    for block in re.split(r'<h4><a id="\d+">', t)[1:]:
        y = int(block[:4])
        if y < 2021:
            continue
        for mon, dd in re.findall(r'fomc-meeting__month[^>]*><strong>([^<]+)</strong>.*?fomc-meeting__date[^>]*>([^<]+)<', block, re.S):
            if re.search(r"unscheduled|notation|call", dd, re.I):
                continue
            d = last_day(f"{mon.strip()} {dd.strip().rstrip('*').strip()}", y)
            if d:
                dates.add(d)
    out = sorted(str(d) for d in dates)
    OUT.write_text(json.dumps(out, indent=0))
    by = {}
    for d in out:
        by[d[:4]] = by.get(d[:4], 0) + 1
    print(len(out), by)


if __name__ == "__main__":
    main()
