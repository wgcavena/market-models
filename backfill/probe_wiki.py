"""Probe: print the wikitext around 'Rotten Tomatoes' on a few film pages, to fix the parser."""
import json, os, re, requests
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = requests.Session(); S.headers["User-Agent"] = "market-models research (github.com/wgcavena/market-models)"
out = {}
for t in ["Project Hail Mary (film)", "Project Hail Mary", "The Super Mario Galaxy Movie", "Spider-Man: Brand New Day", "Mercy (2026 film)", "Supergirl (2026 film)"]:
    j = S.get("https://en.wikipedia.org/w/api.php", params=dict(action="query", prop="revisions", titles=t, redirects=1, rvprop="content|timestamp",
             rvslots="main", format="json", formatversion=2), timeout=60).json()
    pg = j["query"]["pages"][0]; txt = (pg.get("revisions") or [{}])[0].get("slots", {}).get("main", {}).get("content", "")
    out[t] = dict(title=pg.get("title"), snippets=[txt[max(0, m.start()-150):m.start()+350] for m in re.finditer("Rotten Tomatoes", txt)][:3])
json.dump(out, open(os.path.join(ROOT, "data/backfill/wiki_probe.json"), "w"), indent=1)
print(json.dumps(out, indent=1)[:3000])
