"""Daily: TSA national checkpoint numbers, plus the time we first saw each day posted
(that timing is what tells us what the market could know when)."""
import csv, os, re, datetime as dt
from common import get, DATA, now_utc

URL = "https://www.tsa.gov/travel/passenger-volumes"
PATH = os.path.join(DATA, "tsa_daily.csv")


def run():
    html = get(URL).text
    rows = re.findall(r"(\d{1,2}/\d{1,2}/\d{4})\s*</td>\s*<td[^>]*>\s*([\d,]+)", html)
    seen = {}
    if os.path.exists(PATH):
        for r in csv.DictReader(open(PATH)):
            seen[r["date"]] = r
    ts = now_utc().isoformat(); added = 0
    for d, n in rows:
        iso = dt.datetime.strptime(d, "%m/%d/%Y").date().isoformat()
        n = int(n.replace(",", ""))
        if iso not in seen:
            seen[iso] = dict(date=iso, screened=n, first_seen_utc=ts, revised="")
            added += 1
        elif int(seen[iso]["screened"]) != n:
            seen[iso]["revised"] = f"{seen[iso]['screened']}->{n}@{ts}"
            seen[iso]["screened"] = n
    with open(PATH, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "screened", "first_seen_utc", "revised"])
        w.writeheader()
        w.writerows(sorted(seen.values(), key=lambda r: r["date"]))
    print("tsa days parsed", len(rows), "new", added)


if __name__ == "__main__":
    run()
