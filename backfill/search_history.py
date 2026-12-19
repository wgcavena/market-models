"""One-off: daily Google search interest 2024-now in overlapping ~8-month windows (daily resolution
needs windows under ~270 days). Raw windows saved; stitched later."""
import csv, os, time, datetime as dt
from pytrends.request import TrendReq
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TERMS = ["flight status", "tsa wait times", "airport parking"]
out = os.path.join(ROOT, "data/backfill"); os.makedirs(out, exist_ok=True)
start, end = dt.date(2024, 1, 1), dt.date.today()
wins = []; s = start
while s < end:
    e = min(s + dt.timedelta(days=240), end); wins.append((s, e)); s = s + dt.timedelta(days=180)
pt = TrendReq(hl="en-US", tz=0, timeout=(10, 30), retries=3, backoff_factor=2)
with open(os.path.join(out, "search_history_windows.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["window", "date"] + TERMS)
    for a, b in wins:
        for attempt in range(4):
            try:
                pt.build_payload(TERMS, timeframe=f"{a} {b}", geo="US"); df = pt.interest_over_time(); break
            except Exception as ex:
                print("retry", a, ex); time.sleep(30 * (attempt + 1)); df = None
        if df is None: print("FAILED window", a); continue
        for d, r in df.iterrows(): w.writerow([f"{a}_{b}", d.date()] + [int(r[t]) for t in TERMS])
        print("window", a, b, len(df), flush=True); time.sleep(20)
