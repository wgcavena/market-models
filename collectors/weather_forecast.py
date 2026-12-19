"""Daily: 7-day forecasts for the 25 busiest airports, saved with the date they were issued,
so later backtests only use the forecast a trader could have seen at the time (no lookahead).
Open-Meteo, free, no key."""
from common import get, append_rows, now_utc, load_config

FIELDS = ["issued_utc", "airport", "date", "snowfall_cm", "precip_mm", "gust_kmh", "weather_code"]


def run():
    aps = load_config("airports.json")
    r = get("https://api.open-meteo.com/v1/forecast", params={
        "latitude": ",".join(str(a["lat"]) for a in aps), "longitude": ",".join(str(a["lon"]) for a in aps),
        "daily": "snowfall_sum,precipitation_sum,wind_gusts_10m_max,weather_code",
        "forecast_days": 7, "timezone": "America/New_York"}).json()
    r = r if isinstance(r, list) else [r]
    ts = now_utc().isoformat(); rows = []
    for a, loc in zip(aps, r):
        d = loc["daily"]
        for i, day in enumerate(d["time"]):
            rows.append(dict(issued_utc=ts, airport=a["code"], date=day, snowfall_cm=d["snowfall_sum"][i],
                             precip_mm=d["precipitation_sum"][i], gust_kmh=d["wind_gusts_10m_max"][i], weather_code=d["weather_code"][i]))
    print("forecast rows", append_rows("weather_forecasts", rows, FIELDS))


if __name__ == "__main__":
    run()
