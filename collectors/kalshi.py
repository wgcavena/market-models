"""Hourly: quotes, order-book depth and the trade tape for open markets in the tracked Kalshi series.
Public market-data endpoints only; no account or API key is used or needed."""
import time
from common import get, append_rows, now_utc, load_config, state

API = "https://api.elections.kalshi.com/trade-api/v2"
QUOTE_FIELDS = ["ts", "series", "event", "ticker", "strike", "yes_bid", "yes_ask", "last", "volume", "open_interest",
                "bid_depth_5c", "ask_depth_5c", "close_time"]
TRADE_FIELDS = ["trade_id", "ticker", "created_time", "yes_price", "no_price", "count", "taker_side"]


def depth(ticker):
    """Contracts available within 5 cents of the best bid / best ask (how much you could actually trade)."""
    try:
        ob = get(f"{API}/markets/{ticker}/orderbook", params={"depth": 20}).json().get("orderbook_fp") or {}
    except Exception:
        return None, None
    yes = [(float(p), float(q)) for p, q in (ob.get("yes_dollars") or [])]
    no = [(float(p), float(q)) for p, q in (ob.get("no_dollars") or [])]
    bid = max((p for p, _ in yes), default=None)
    ask = 1 - max((p for p, _ in no), default=1) if no else None
    bd = sum(q for p, q in yes if bid is not None and p >= bid - 0.05)
    ad = sum(q for p, q in no if no and (1 - p) <= (ask or 1) + 0.05)
    return round(bd), round(ad)


def run():
    ts = now_utc().isoformat()
    quotes, trades = [], []
    for series in load_config("kalshi_series.json"):
        cursor = ""
        while True:
            r = get(f"{API}/markets", params={"series_ticker": series, "status": "open", "limit": 200, "cursor": cursor}).json()
            for m in r.get("markets", []):
                bd, ad = depth(m["ticker"]) if float(m.get("volume_fp") or 0) > 0 else (None, None)
                quotes.append(dict(ts=ts, series=series, event=m["event_ticker"], ticker=m["ticker"],
                                   strike=m.get("floor_strike"), yes_bid=m.get("yes_bid_dollars"), yes_ask=m.get("yes_ask_dollars"),
                                   last=m.get("last_price_dollars"), volume=m.get("volume_fp"), open_interest=m.get("open_interest_fp"),
                                   bid_depth_5c=bd, ask_depth_5c=ad, close_time=m.get("close_time")))
                # trade tape since last run
                key = f"trades:{m['ticker']}"
                since = state(key, 0)
                tr = get(f"{API}/markets/trades", params={"ticker": m["ticker"], "min_ts": since, "limit": 1000}).json()
                newest = since
                for t in tr.get("trades", []):
                    trades.append(dict(trade_id=t.get("trade_id"), ticker=m["ticker"], created_time=t.get("created_time"),
                                       yes_price=t.get("yes_price_dollars"), no_price=t.get("no_price_dollars"),
                                       count=t.get("count_fp"), taker_side=t.get("taker_side")))
                state(key, value=int(time.time()))
                time.sleep(0.2)
            cursor = r.get("cursor") or ""
            if not cursor:
                break
    print("quotes", append_rows("kalshi_quotes", quotes, QUOTE_FIELDS), "trades", append_rows("kalshi_trades", trades, TRADE_FIELDS))


if __name__ == "__main__":
    run()
