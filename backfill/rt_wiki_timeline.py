"""One-off: Rotten Tomatoes score + review count over time for every KXRT film, from Wikipedia's revision history
(editors update the reception section as reviews come in). Wikipedia API, descriptive User-Agent, sequential.
Output: data/backfill/rt_wiki_timeline.csv (film, close, page, rev_ts, score, n_reviews) and rt_wiki_pages.csv."""
import csv, os, re, time, requests
import pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data/backfill")
W = "https://en.wikipedia.org/w/api.php"
S = requests.Session(); S.headers["User-Agent"] = "market-models research (github.com/wgcavena/market-models)"
T0 = time.time()
M = pd.read_csv(os.path.join(OUT, "rt_markets.csv"))
M["film"] = M.title.str.replace(r"\s*Rotten Tomatoes score\??$", "", regex=True)
M["close"] = pd.to_datetime(M.close_time, format="ISO8601", utc=True)
films = M.groupby("film").close.max().reset_index().sort_values("close")

def api(**p):
    for i in range(4):
        r = S.get(W, params={"format": "json", "formatversion": 2, **p}, timeout=60)
        if r.status_code == 429 or r.status_code >= 500: time.sleep(5 * (i + 1)); continue
        return r.json()
    return {}

PATS = [re.compile(r"Rotten Tomatoes prose\s*\|\s*(\d{1,3})\s*\|[^|}]*\|\s*([\d,]+)", re.I),
        re.compile(r"Rotten Tomatoes.{0,400}?(\d{1,3})%.{0,200}?([\d,]+)\s+(?:critics|reviews|critic)", re.I | re.S)]
def parse(txt):
    for p in PATS:
        m = p.search(txt or "")
        if m:
            s, n = int(m.group(1)), int(m.group(2).replace(",", ""))
            if 0 <= s <= 100 and n > 0: return s, n
    return None

pages, rows = [], []
for f in films.itertuples():
    if time.time() - T0 > 80 * 60: print("time guard"); break
    yr = f.close.year
    hits = []
    for q in [f'"{f.film}" {yr} film', f"{f.film} film", f.film]:
        hits = api(action="query", list="search", srsearch=q, srlimit=5).get("query", {}).get("search", [])
        if hits: break
    if not hits: pages.append([f.film, "", "no hit"]); continue
    norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
    pick = next((h["title"] for h in hits if norm(h["title"].split(" (")[0]) == norm(f.film)), hits[0]["title"])
    start = (f.close - pd.Timedelta(days=75)).strftime("%Y-%m-%dT%H:%M:%SZ"); end = (f.close + pd.Timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    cont, last, nrev = {}, None, 0
    while True:
        j = api(action="query", prop="revisions", titles=pick, redirects=1, rvprop="timestamp|content", rvslots="main",
                rvlimit=50, rvdir="newer", rvstart=start, rvend=end, **cont)
        pg = (j.get("query", {}).get("pages") or [{}])[0]
        for rv in pg.get("revisions", []):
            nrev += 1; got = parse(rv.get("slots", {}).get("main", {}).get("content", ""))
            if got and got != last:
                rows.append([f.film, f.close.isoformat(), pg.get("title"), rv["timestamp"], got[0], got[1]]); last = got
        if "continue" not in j: break
        cont = j["continue"]; time.sleep(0.3)
    pages.append([f.film, pg.get("title", pick), f"{nrev} revs"])
    print(f.film, "->", pg.get("title", pick), nrev, "revs", flush=True); time.sleep(0.3)
with open(os.path.join(OUT, "rt_wiki_timeline.csv"), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["film", "close", "page", "rev_ts", "score", "n_reviews"]); w.writerows(rows)
with open(os.path.join(OUT, "rt_wiki_pages.csv"), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["film", "page", "note"]); w.writerows(pages)
print("rows", len(rows), "films with data", len({r[0] for r in rows}), "of", len(films))
