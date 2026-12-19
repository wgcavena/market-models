"""One-off: check which airport security wait-time pages/feeds respond, and save a snippet of each."""
import json, os, requests
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = {
 "ATL": "https://www.atl.com/times/", "LAX": "https://www.flylax.com/wait-times",
 "DFW": "https://www.dfwairport.com/security/", "DEN": "https://www.flydenver.com/security/",
 "SEA": "https://www.portseattle.org/sea-tac/security-wait-times", "MIA": "https://www.miami-airport.com/tsa-waittimes.asp",
 "MCO": "https://flymco.com/security/", "PHX": "https://www.skyharbor.com/security/",
 "JFK": "https://avi-prod-mpp-webapp-api.azurewebsites.net/api/v1/SecurityWaitTimesPoints/JFK",
 "LGA": "https://avi-prod-mpp-webapp-api.azurewebsites.net/api/v1/SecurityWaitTimesPoints/LGA",
 "EWR": "https://avi-prod-mpp-webapp-api.azurewebsites.net/api/v1/SecurityWaitTimesPoints/EWR",
 "IAH": "https://www.fly2houston.com/iah/security", "CLT": "https://www.cltairport.com/airport-info/security/",
 "BOS": "https://www.massport.com/logan-airport/at-the-airport/security/", "MSP": "https://www.mspairport.com/airport/security-screening",
}
res = {}
for k, u in C.items():
    try:
        r = requests.get(u, timeout=20, headers={"User-Agent": "Mozilla/5.0 research"})
        t = r.text; low = t.lower()
        res[k] = dict(url=u, status=r.status_code, type=r.headers.get("content-type"), size=len(t),
                      mentions_minutes=low.count("min"), snippet=t[:1500] if "json" in (r.headers.get("content-type") or "") else
                      " ".join(x for x in t.split() if any(c.isdigit() for c in x))[:600])
    except Exception as e:
        res[k] = dict(url=u, error=str(e)[:200])
os.makedirs(os.path.join(ROOT, "data/backfill"), exist_ok=True)
json.dump(res, open(os.path.join(ROOT, "data/backfill/wait_time_probe.json"), "w"), indent=1)
print({k: v.get("status", v.get("error")) for k, v in res.items()})
