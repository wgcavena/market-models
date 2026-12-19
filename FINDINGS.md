# TSA weekly market: findings (night of Dec 18, 2026)

All tests: walk-forward (weights fit only on weeks already settled), real Kalshi quotes (top of book),
taker fees, TSA's real posting schedule (Mon–Fri only), $100 per trade, skip contracts under 15¢.
A variable is kept only if out-of-sample log loss improves in ≥90% of week-resampled runs AND profit doesn't fall.

## Best strategy so far
**Model + market blend, take the quoted price when the blend beats it by fee + 5¢, never buy under 15¢.**
- 274 trades over 51 weeks (May 2025–Dec 2026): **+$6,100**; 65% of weeks positive.
- Resampling weeks: 90% range +$2,256 to +$10,159; chance the true total is negative ≈ 0.3%.
- By year: 2025 31 trades +$1,326; 2026 243 trades +$4,774.
- Caveats: a few model settings were tuned on this same period; assumes $100 fills at the quote
  (order book depth is now being recorded to check this); the 15¢ floor comes from the known longshot bias.

## Tested and rejected (made it worse or no significant gain)
| Idea | Result |
|---|---|
| Weekday-specific growth | worse |
| Easter/spring-break alignment | worse vs market |
| Averaging 14/28/42-day growth windows | slightly worse |
| Hub snow (even with *perfect* knowledge of actual snow) | worse vs market: storms are already priced |
| Following Kalshi trade flow (any side, big trades, No-side only) | loses money |
| 12 blend features: spread, price momentum (day/week), 24h trade flow, volume, last week's model miss, holiday flag, growth level, strike distance, season (×2), model–market disagreement | none significant; most hurt |
| 8 interaction pairs (flow×late, gap×late, disagreement×spread, momentum×flow, prev miss×late, growth×holiday, flow+volume, disagreement+momentum) | none significant |
| Ladder arbitrage across strikes | none exists (0 cases) |
| Taker on big edges + maker on small edges | +$5,260, below taker-only |

## Worth keeping as an alternative
**Posting limit orders (maker) at best price +1¢**, filled only if a real later trade would hit it:
+$3,893 on 254 fills, 76% win rate, positive in 2025 and 2026. Lower total than taking, but lower fees.

## Hourly airport counts (TSA FOIA)
Arrive ~1 week after each week ends → no use for trading the current week.

## Data sources
| Source | Status |
|---|---|
| Kalshi quotes, order book depth, trade tape (TSA, Rotten Tomatoes, Netflix) | collecting hourly |
| TSA daily counts + first-seen time | collecting hourly |
| FAA airport status (ground stops, delays, closures) | collecting hourly (added tonight) |
| Hub weather forecasts (issue-time stamped) | collecting daily |
| Google search interest (current week) | collecting daily |
| Google search history 2024–2026 | backfill job running; test pending |
| Airport road traffic (TomTom) | ready; needs TOMTOM_API_KEY secret |
| Airport security wait times | blocked: DFW's feed needs a private key; ATL/LAX/DEN block bots; NY/NJ feed needs a key; others render in-browser |
| Garage status, seat maps / fares | not added (same blocking pattern; airline sites restrict scraping) |

## Re-test in ~2–4 weeks
FAA ground stops, search interest, road traffic (if key added) and order-book depth only have value
once a few weeks of history exist. Re-run `models/features.py` with them added as candidate features.

## Search history (Google Trends, 2024–2026 daily, stitched) — REJECTED (Dec 18 night)
Feature: y/y change in searches on Fri/Sat/Sun (elapsed but not yet reported by TSA), net of the same for reported days.
| term | P(log loss better) | log-loss gain | profit ($100/trade) |
|---|---|---|---|
| flight status | 0.01 | −8.0 | $5,566 (285) |
| tsa wait times | 0.04 | −5.8 | $6,780 (284) |
| airport parking | 0.14 | −3.5 | $6,158 (286) |
| average of all three | 0.04 | −7.3 | $6,955 (280) |
Baseline: $6,100 on 274 trades. Every version made forecasts worse; the profit bumps are noise.
Y/y weekend 'flight status' searches vs y/y TSA counts: correlation −0.11 (303 days) — the daily index is too coarse/noisy.
The live hourly collector keeps running in case intraday search does better; re-test in a few weeks.
Also: holiday weeks → user prefers to skip them entirely rather than model them.

## New collectors (Dec 18 night)
- `nws_alerts` (hourly): active NWS alerts at the 25 hubs (winter storm / ice warnings precede cancellations).
- `release_watch` (every 5 min, weekdays 13:00–14:55 UTC): TSA page + KXTSAW top of book, to measure how fast the market reprices after TSA's ~9 AM ET post.
