"""Hourly: FAA airport status (ground stops, ground delay programs, general delays, closures).
Public feed, no key. A ground stop at a hub on a Friday-Sunday is exactly the kind of disruption
the model can't see until TSA posts Monday."""
import re
import xml.etree.ElementTree as ET
from common import get, append_rows, now_utc

FIELDS = ["ts", "feed_time", "type", "airport", "reason", "detail"]


def run():
    xml = get("https://nasstatus.faa.gov/api/airport-status-information").text
    root = ET.fromstring(xml); ts = now_utc().isoformat()
    feed_time = (root.findtext("Update_Time") or "").strip(); rows = []
    for dt_ in root.findall("Delay_type"):
        name = (dt_.findtext("Name") or "").strip()
        for el in dt_.iter():
            arpt = el.findtext("ARPT")
            if arpt and el.tag in ("Delay", "Program", "Airport", "Ground_Stop", "Closure"):
                reason = el.findtext("Reason") or ""
                detail = " ".join(x.strip() for x in el.itertext() if x.strip() and x.strip() not in (arpt, reason))[:300]
                rows.append(dict(ts=ts, feed_time=feed_time, type=name, airport=arpt.strip(), reason=reason.strip(), detail=detail))
    if not rows:
        rows.append(dict(ts=ts, feed_time=feed_time, type="none", airport="", reason="", detail=""))
    print("faa rows", append_rows("faa_status", rows, FIELDS))


if __name__ == "__main__":
    run()
