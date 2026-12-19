"""Hourly: live drive time on the main approach road to each hub's terminals vs free-flow time.
Uses the TomTom Routing API (free tier ~2,500 requests/day). Needs a TOMTOM_API_KEY repository secret;
skips quietly without it."""
import os
from common import get, append_rows, now_utc, load_config

FIELDS = ["ts", "airport", "route", "travel_s", "free_flow_s", "delay_s"]


def run():
    key = os.environ.get("TOMTOM_API_KEY")
    if not key:
        print("road_traffic: no TOMTOM_API_KEY secret yet, skipping"); return
    ts = now_utc().isoformat(); rows = []
    for rt in load_config("airport_routes.json"):
        try:
            url = f"https://api.tomtom.com/routing/1/calculateRoute/{rt['from']}:{rt['to']}/json"
            s = get(url, params={"key": key, "traffic": "true", "computeTravelTimeFor": "all"}).json()["routes"][0]["summary"]
            rows.append(dict(ts=ts, airport=rt["airport"], route=rt["name"], travel_s=s["travelTimeInSeconds"],
                             free_flow_s=s.get("noTrafficTravelTimeInSeconds"), delay_s=s.get("trafficDelayInSeconds")))
        except Exception as e:
            print("route failed", rt["name"], e)
    print("road rows", append_rows("road_traffic", rows, FIELDS))


if __name__ == "__main__":
    run()
