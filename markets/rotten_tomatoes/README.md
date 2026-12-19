# Rotten Tomatoes (Kalshi KXRT)

Separate from the TSA work. Shares `collectors/` (the hourly Kalshi collector already records KXRT quotes, depth and trades).

## The contract
Each KXRT event is one film; strikes ask "Tomatometer above X" on the settlement date (usually a Monday 10 AM ET).
Books are deep (thousands of contracts within 5¢, 1¢ spreads) — ~50–100x TSA capacity.

## Data rules
- Rotten Tomatoes' Terms of Use (Sec. 10) forbid scrapers, so **nothing here scrapes rottentomatoes.com**.
- Allowed sources: Kalshi public API (prices, trades, settlements), Wikipedia/Wikidata API (edit history of each film's
  reception section often records the RT score and review count over time), TMDB (release dates, popularity; free key),
  OMDb (licensed API that returns the RT score; free key).

## Plan
1. Backfill every settled KXRT event: rules, strikes, settlement values, full trade tapes. (`backfill/kalshi_rt_history.py`)
2. Market-only backtests: calibration by hours-to-close, favorite/longshot bias, drift after release, ladder consistency.
3. Score timelines from Wikipedia revision history → how much the score moves after N reviews (the core of a model).
4. Model: P(final score > strike | current score, review count, days to settlement), compared against market prices.

See FINDINGS.md in this folder for results.
