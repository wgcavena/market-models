"""Daily: Google search interest (last 7 days, hourly) for travel-day searches. Best effort:
Google rate-limits automated requests, so a failed day is logged and skipped, never fatal."""
from common import append_rows, now_utc

TERMS = ["flight status", "tsa wait times", "airport parking"]
FIELDS = ["pulled_utc", "term", "hour_utc", "value"]


def run():
    try:
        from pytrends.request import TrendReq
        pt = TrendReq(hl="en-US", tz=0, timeout=(10, 30))
        pt.build_payload(TERMS, timeframe="now 7-d", geo="US")
        df = pt.interest_over_time()
    except Exception as e:
        print("search_trends: skipped,", e); return
    ts = now_utc().isoformat(); rows = []
    for hour, r in df.iterrows():
        for t in TERMS:
            rows.append(dict(pulled_utc=ts, term=t, hour_utc=hour.isoformat(), value=int(r[t])))
    print("trend rows", append_rows("search_trends", rows, FIELDS))


if __name__ == "__main__":
    run()
