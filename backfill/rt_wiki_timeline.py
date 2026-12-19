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

PATS = [re.compile(r"Rotten Tomatoes prose\s*\|\s*(\d{1,3})\s*\|[^|}]*\|\s*(\d[\d,]*)", re.I),
        re.compile(r"Rotten Tomatoes prose[^}]*?score\s*=\s*(\d{1,3})[^}]*?reviews\s*=\s*(\d[\d,]*)", re.I | re.S),
        re.compile(r"Rotten Tomatoes.{0,400}?(\d{1,3})%.{0,200}?(\d[\d,]*)\s+(?:critics|reviews|critic)", re.I | re.S)]
def parse(txt):
    for p in PATS:
        m = p.search(txt or "")
        if m:
            try: s, n = int(m.group(1)), int(m.group(2).replace(",", ""))
            except ValueError: continue
            if 0 <= s <= 100 and n > 0: return s, n
    return None

pages, rows = [], []
for f in films.itertuples():
    if time.time() - T0 > 80 * 60: print("time guard"); break
    yr = f.close.year; pick = None
    cands = [f"{f.film} ({yr} film)", f"{f.film} ({yr-1} film)", f"{f.film} (film)", f.film]
    hits = api(action="query", list="search", srsearch=f'{f.film} {yr} film', srlimit=5).get("query", {}).get("search", [])
    cands += [h["title"] for h in hits]
    for c in cands:
        j = api(action="query", prop="revisions", titles=c, redirects=1, rvprop="content", rvslots="main")
        pg = (j.get("query", {}).get("pages") or [{}])[0]
        txt = ((pg.get("revisions") or [{}])[0].get("slots", {}).get("main", {}).get("content", "")) if not pg.get("missing") else ""
        if re.search(r"\{\{\s*Infobox film", txt, re.I) and str(yr) in txt[:6000] or (re.search(r"\{\{\s*Infobox film", txt, re.I) and str(yr-1) in txt[:6000]):
            pick = pg["title"]; break
    if not pick: pages.append([f.film, "", "no film page"]); print(f.film, "-> no film page", flush=True); continue
    start = (f.close - pd.Timedelta(days=100)).strftime("%Y-%m-%dT%H:%M:%SZ"); end = (f.close + pd.Timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    cont, last, nrev, nocontent, nparsed = {}, None, 0, 0, 0
    while True:
        j = api(action="query", prop="revisions", titles=pick, redirects=1, rvprop="timestamp|content", rvslots="main",
                rvlimit=50, rvdir="newer", rvstart=start, rvend=end, **cont)
        pg = (j.get("query", {}).get("pages") or [{}])[0]
        if j.get("warnings"): print("  warn", str(j["warnings"])[:200])
        for rv in pg.get("revisions", []):
            nrev += 1; body = rv.get("slots", {}).get("main", {}).get("content")
            if body is None: nocontent += 1; continue
            got = parse(body); nparsed += bool(got)
            if got and got != last:
                rows.append([f.film, f.close.isoformat(), pg.get("title"), rv["timestamp"], got[0], got[1]]); last = got
        if "continue" not in j: break
        cont = j["continue"]; time.sleep(0.3)
    pages.append([f.film, pick, f"{nrev} revs, {nocontent} no content, {nparsed} parsed"])
    print(f.film, "->", pick, nrev, "revs", nocontent, "nocontent", nparsed, "parsed", flush=True); time.sleep(0.3)
with open(os.path.join(OUT, "rt_wiki_timeline.csv"), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["film", "close", "page", "rev_ts", "score", "n_reviews"]); w.writerows(rows)
with open(os.path.join(OUT, "rt_wiki_pages.csv"), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["film", "page", "note"]); w.writerows(pages)
print("rows", len(rows), "films with data", len({r[0] for r in rows}), "of", len(films))
