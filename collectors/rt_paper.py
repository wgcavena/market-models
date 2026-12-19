"""Hourly paper trading of the Rotten Tomatoes rule (no real orders, ever):
buy NO at $100 when a live KXRT strike is 168-336h from close, mid 35-80c, and >=100 contracts on the YES bid within 5c.
One entry per ticker. Settles entries from Kalshi's market result after close. Log: data/rt_paper/trades.csv."""
import csv, glob, math, os
from datetime import datetime, timezone
from common import get, DATA, now_utc

API = "https://api.elections.kalshi.com/trade-api/v2"
LOG = os.path.join(DATA, "rt_paper", "trades.csv")
F = ["entered_utc", "ticker", "hours_to_close", "yes_bid", "yes_ask", "no_price", "fee", "contracts", "cost",
     "close_time", "result", "pnl"]
fee = lambda P: math.ceil(7 * P * (1 - P) - 1e-9) / 100


def run():
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    book = list(csv.DictReader(open(LOG))) if os.path.exists(LOG) else []
    have = {r["ticker"] for r in book}
    files = sorted(glob.glob(os.path.join(DATA, "kalshi_quotes", "*.csv")))
    q = [r for r in csv.DictReader(open(files[-1])) if r["series"] == "KXRT"] if files else []
    last = max((r["ts"] for r in q), default=None); now = now_utc(); new = 0
    for r in (x for x in q if x["ts"] == last):
        try:
            bid, ask = float(r["yes_bid"]), float(r["yes_ask"]); depth = float(r["bid_depth_5c"] or 0)
            hrs = (datetime.fromisoformat(r["close_time"].replace("Z", "+00:00")) - now).total_seconds() / 3600
        except (ValueError, TypeError):
            continue
        mid = (bid + ask) / 2
        if r["ticker"] in have or not (168 <= hrs <= 336) or not (.35 <= mid <= .80) or depth < 100 or bid <= 0:
            continue
        P = round(1 - bid, 2); c = math.floor(100 / (P + fee(P)))
        book.append(dict(entered_utc=now.isoformat(), ticker=r["ticker"], hours_to_close=round(hrs, 1), yes_bid=bid, yes_ask=ask,
                         no_price=P, fee=fee(P), contracts=c, cost=round(c * (P + fee(P)), 2), close_time=r["close_time"], result="", pnl=""))
        new += 1
    settled = 0
    for b in book:
        if b["result"] or datetime.fromisoformat(b["close_time"].replace("Z", "+00:00")) > now:
            continue
        try:
            m = get(f"{API}/markets/{b['ticker']}").json().get("market", {})
        except Exception:
            continue
        if m.get("result") in ("yes", "no"):
            b["result"] = m["result"]; c = int(b["contracts"])
            b["pnl"] = round(c * (m["result"] == "no") - float(b["cost"]), 2); settled += 1
    with open(LOG, "w", newline="") as f:
        w = csv.DictWriter(f, F); w.writeheader(); w.writerows(book)
    done = [float(b["pnl"]) for b in book if b["pnl"] != ""]
    print(f"rt_paper: {new} new entries, {settled} settled, open {sum(1 for b in book if not b['result'])}, "
          f"settled P&L ${sum(done):,.2f} on {len(done)}")


if __name__ == "__main__":
    run()
