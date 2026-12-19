"""Run a group of collectors; one failing source never stops the others."""
import sys, traceback, importlib

GROUPS = {
    "hourly": ["kalshi", "road_traffic", "tsa_daily", "faa_status", "nws_alerts", "rt_paper"],
    "release": ["release_watch"],
    "daily": ["weather_forecast", "search_trends"],
}

if __name__ == "__main__":
    for name in GROUPS[sys.argv[1]]:
        try:
            print(f"--- {name}")
            importlib.import_module(name).run()
        except Exception:
            traceback.print_exc()
