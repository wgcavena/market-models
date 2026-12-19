"""Probe: DFW wait-time API, FAA airport status, and embedded wait data in other airport pages."""
import json, os, re, requests
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126 Safari/537.36"}
res = {}
def tryget(name, url, headers=None):
    try:
        r = requests.get(url, headers={**H, **(headers or {})}, timeout=25)
        res[name] = dict(url=url, status=r.status_code, type=r.headers.get("content-type"), body=r.text[:2500])
    except Exception as e:
        res[name] = dict(url=url, error=str(e)[:200])
tryget("DFW_api", "https://api.dfwairport.mobi/wait-times/checkpoint/DFW")
tryget("DFW_api_hdr", "https://api.dfwairport.mobi/wait-times/checkpoint/DFW", {"Origin": "https://www.dfwairport.com", "Referer": "https://www.dfwairport.com/"})
tryget("FAA_status", "https://nasstatus.faa.gov/api/airport-status-information")
for k, u in {"MCO": "https://flymco.com/security/", "IAH": "https://www.fly2houston.com/iah/security", "CLT": "https://www.cltairport.com/airport-info/security/",
             "MSP": "https://www.mspairport.com/airport/security-screening", "MIA": "https://www.miami-airport.com/tsa-waittimes.asp"}.items():
    try:
        t = requests.get(u, headers=H, timeout=25).text
        apis = sorted(set(re.findall(r'https?://[^"\'\s<>]*(?:wait|queue|checkpoint|security)[^"\'\s<>]*', t, re.I)))[:15]
        ctx = [t[max(0, m.start()-120): m.end()+120] for m in re.finditer(r'(?i)wait\s*time', t)][:4]
        res[k] = dict(url=u, api_like_urls=apis, contexts=ctx)
    except Exception as e:
        res[k] = dict(url=u, error=str(e)[:200])
os.makedirs(os.path.join(ROOT, "data/backfill"), exist_ok=True)
json.dump(res, open(os.path.join(ROOT, "data/backfill/source_probe2.json"), "w"), indent=1)
print({k: v.get("status", len(v.get("api_like_urls", [])) if "api_like_urls" in v else v.get("error")) for k, v in res.items()})
