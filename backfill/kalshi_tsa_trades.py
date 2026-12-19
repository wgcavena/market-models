"""One-off: trade tape for past TSA weekly markets (strikes used in the backtest). Tries the live
endpoint, then Kalshi's archive (markets settled before the archive cutoff). Logs which route worked."""
import csv, gzip, os, sys, time, requests
API = "https://api.elections.kalshi.com/trade-api/v2"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tickers = sorted({f"KXTSAW-{l.split('|')[0]}-A{l.split('|')[1]}" for l in open(os.path.join(ROOT, "data/history/kalshi_quotes.txt"))})
out = os.path.join(ROOT, "data/backfill"); os.makedirs(out, exist_ok=True)
f = gzip.open(os.path.join(out, "kalshi_tsa_trades.csv.gz"), "wt", newline="")
w = csv.writer(f); w.writerow(["ticker", "created_time", "yes_price", "count", "taker_side"])
routes = {}
def pull(url, params):
    rows, cursor = [], ""
    for _ in range(200):
        r = requests.get(url, params={**params, "limit": 1000, "cursor": cursor}, timeout=30)
        if r.status_code != 200: return None, r.status_code
        j = r.json(); tr = j.get("trades", [])
        rows += tr; cursor = j.get("cursor") or ""
        if not cursor or not tr: break
        time.sleep(0.15)
    return rows, 200
for i, t in enumerate(tickers):
    got = None
    for name, url, params in [("live", f"{API}/markets/trades", {"ticker": t}),
                              ("hist", f"{API}/historical/trades", {"ticker": t}),
                              ("hist2", f"{API}/historical/markets/{t}/trades", {})]:
        rows, code = pull(url, params)
        if rows:  # first route that returns trades wins
            got = name; break
    routes[got] = routes.get(got, 0) + 1
    for x in rows or []:
        w.writerow([t, x.get("created_time"), x.get("yes_price_dollars") or x.get("yes_price"),
                    x.get("count_fp") or x.get("count"), x.get("taker_side")])
    if i % 25 == 0: print(i, t, got, len(rows or []), flush=True)
f.close(); print("routes used:", routes)
