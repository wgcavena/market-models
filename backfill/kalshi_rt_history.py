"""One-off: every Kalshi Rotten Tomatoes (KXRT) market ever listed -> metadata + settlement value, then full trade tapes.
Writes data/backfill/rt_markets.csv, rt_events.csv, rt_trades.csv.gz. Stops trades at ~80 min and keeps what it has."""
import csv, gzip, json, os, time, requests
API = "https://api.elections.kalshi.com/trade-api/v2"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data/backfill"); os.makedirs(OUT, exist_ok=True)
T0 = time.time()

def pages(url, params, key):
    cursor, n = "", 0
    while True:
        for i in range(4):
            r = requests.get(url, params={**params, "limit": 1000 if key == "trades" else 200, "cursor": cursor}, timeout=30)
            if r.status_code == 429: time.sleep(3 * (i + 1)); continue
            break
        if r.status_code != 200:
            print("stop", url, r.status_code, r.text[:120]); return
        j = r.json(); items = j.get(key, [])
        yield from items
        cursor = j.get("cursor") or ""; n += 1
        if not cursor or not items or n > 500: return
        time.sleep(0.12)

# 1. markets (live + archive)
mk = {}
for route in [f"{API}/markets", f"{API}/historical/markets"]:
    c = 0
    for m in pages(route, {"series_ticker": "KXRT"}, "markets"):
        mk.setdefault(m["ticker"], m); c += 1
    print("markets via", route, c, flush=True)
F = ["ticker", "event_ticker", "title", "yes_sub_title", "floor_strike", "strike_type", "open_time", "close_time",
     "expiration_time", "status", "result", "expiration_value", "volume_fp", "open_interest_fp", "last_price_dollars", "rules_primary"]
with open(os.path.join(OUT, "rt_markets.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, F, extrasaction="ignore"); w.writeheader()
    for m in mk.values(): w.writerow({k: m.get(k) for k in F})
print("market keys sample:", sorted(next(iter(mk.values())).keys()) if mk else None)

# 2. events (film titles)
ev = {}
for route in [f"{API}/events", f"{API}/historical/events"]:
    for e in pages(route, {"series_ticker": "KXRT"}, "events"):
        ev.setdefault(e["event_ticker"], e)
with open(os.path.join(OUT, "rt_events.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["event_ticker", "title", "sub_title", "strike_date"])
    for e in ev.values(): w.writerow([e.get("event_ticker"), e.get("title"), e.get("sub_title"), e.get("strike_date")])
print("events", len(ev), flush=True)

# 3. trades
todo = sorted([m for m in mk.values() if float(m.get("volume_fp") or m.get("volume") or 0) > 0], key=lambda m: m.get("close_time") or "")
f = gzip.open(os.path.join(OUT, "rt_trades.csv.gz"), "wt", newline=""); w = csv.writer(f)
w.writerow(["ticker", "created_time", "yes_price", "count", "taker_side"])
routes, done = {}, 0
for m in todo:
    if time.time() - T0 > 80 * 60: print("time guard hit"); break
    t = m["ticker"]; got = None
    for name, url in [("live", f"{API}/markets/trades"), ("hist", f"{API}/historical/trades")]:
        rows = list(pages(url, {"ticker": t}, "trades"))
        if rows: got = name; break
    routes[got] = routes.get(got, 0) + 1
    for x in rows or []:
        w.writerow([t, x.get("created_time"), x.get("yes_price_dollars"), x.get("count_fp"), x.get("taker_side")])
    done += 1
    if done % 100 == 0: print(done, "/", len(todo), t, got, len(rows or []), round((time.time() - T0) / 60, 1), "min", flush=True)
f.close(); print("trades done for", done, "of", len(todo), "markets; routes", routes)
