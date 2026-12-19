"""Every ~5 min around TSA's ~9 AM ET release (and on weekends): TSA page check + TSA market top-of-book.
Answers two questions: exactly when TSA posts, and how fast Kalshi reprices afterwards."""
import re
from common import get, append_rows, now_utc

API = "https://api.elections.kalshi.com/trade-api/v2"
FIELDS = ["ts", "tsa_latest_date", "tsa_latest_value", "ticker", "yes_bid", "yes_ask", "last", "volume"]


def run():
    ts = now_utc().isoformat()
    try:
        m = re.search(r"(\d{1,2}/\d{1,2}/\d{4})\s*</td>\s*<td[^>]*>\s*([\d,]+)", get("https://www.tsa.gov/travel/passenger-volumes").text)
        d, v = (m.group(1), m.group(2).replace(",", "")) if m else ("", "")
    except Exception as e:
        d, v = "", f"err:{str(e)[:40]}"
    rows = []
    r = get(f"{API}/markets", params={"series_ticker": "KXTSAW", "status": "open", "limit": 100}).json()
    for mk in r.get("markets", []):
        if float(mk.get("volume_fp") or 0) > 0:
            rows.append(dict(ts=ts, tsa_latest_date=d, tsa_latest_value=v, ticker=mk["ticker"], yes_bid=mk.get("yes_bid_dollars"),
                             yes_ask=mk.get("yes_ask_dollars"), last=mk.get("last_price_dollars"), volume=mk.get("volume_fp")))
    if not rows:
        rows.append(dict(ts=ts, tsa_latest_date=d, tsa_latest_value=v))
    print("release rows", append_rows("release_watch", rows, FIELDS), "tsa latest", d)


if __name__ == "__main__":
    run()
