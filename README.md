# market-models

Data collectors and models for prediction markets settled by public data. Separate from Trellis.
Nothing here trades: it only reads public data. Bets are placed by hand.

## What it collects (GitHub Actions, free)

| Collector | Schedule | What | Why |
|---|---|---|---|
| `kalshi` | hourly | Quotes, order-book depth within 5¢, and every trade for open TSA, Rotten Tomatoes and Netflix markets | Real fill sizes; the trade tape shows who moves prices before data comes out |
| `tsa_daily` | hourly | TSA national checkpoint counts, the time each day first appeared, and revisions | Pins down exactly what the market could know when (TSA posts Mon–Fri only) |
| `weather_forecast` | daily | 7-day forecasts for the 25 busiest airports, stamped with the issue time | Lets later backtests use only the forecast a trader could have seen |
| `search_trends` | daily | Google search interest, last 7 days hourly: "flight status", "tsa wait times", "airport parking" | Travel-day searches as a read on traffic. Best effort: Google rate-limits |
| `road_traffic` | hourly | Live vs free-flow drive time on the main approach road at 10 hubs | Heavy travel days back up airport roads. **Needs a free TomTom key** (below) |

Data lands in `data/<table>/<YYYY-MM>.csv` and is committed by the workflow, so the repo is the database.
`data/history/` holds the backtest inputs from December 2026 (TSA daily 2019–2026, 66 weeks of Kalshi quotes, hub weather days).

## Setup
1. Repo exists and the workflows are in `.github/workflows/`. Actions run on their own once pushed.
2. Road traffic: create a free key at developer.tomtom.com, then in this repo go to Settings > Secrets and variables > Actions > New repository secret, name `TOMTOM_API_KEY`.
3. To run a collector now: Actions tab > collect-hourly (or collect-daily) > Run workflow.

GitHub's free plan gives private repos 2,000 Actions minutes a month; these jobs use roughly 1,000–1,500.

## Next sources (need checking before they're added)
- Airport security wait times from airports' own sites (TSA's old wait-time feed is shut down)
- Airport parking garage status
- Seat-map fill for next-day flights out of the hubs

## Models
`models/` holds the TSA weekly model, the walk-forward backtest against Kalshi prices, the model+market blend, and the tests of weather and other variants. See the comments at the top of each file.
