"""Hourly: active National Weather Service alerts at the 25 busiest airports (winter storm, ice, etc.).
Public api.weather.gov feed; only needs a descriptive User-Agent."""
from common import get, append_rows, now_utc, load_config

FIELDS = ["ts", "airport", "event", "severity", "onset", "ends", "headline"]


def run():
    ts = now_utc().isoformat(); rows = []
    for a in load_config("airports.json"):
        try:
            j = get("https://api.weather.gov/alerts/active", params={"point": f"{a['lat']},{a['lon']}"},
                    headers={"Accept": "application/geo+json"}).json()
            for f in j.get("features", []):
                p = f.get("properties", {})
                rows.append(dict(ts=ts, airport=a["code"], event=p.get("event"), severity=p.get("severity"),
                                 onset=p.get("onset"), ends=p.get("ends"), headline=(p.get("headline") or "")[:200]))
        except Exception as e:
            print("nws failed", a["code"], e)
    if not rows:
        rows.append(dict(ts=ts, airport="", event="none"))
    print("nws rows", append_rows("nws_alerts", rows, FIELDS))


if __name__ == "__main__":
    run()
