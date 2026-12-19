# Rotten Tomatoes (KXRT) — findings

Data: every settled KXRT market since Jan 2026 — **100 films, 1,599 markets, 1.09M trades (96.7M contracts)**,
from Kalshi's public API (`backfill/kalshi_rt_history.py`). No Rotten Tomatoes scraping (their ToS forbids it).
Price at a time = last trade within the prior 12h. Execution assumed at last price + 1¢ plus Kalshi taker fee. $100 per trade.
Significance = bootstrap resampling by film (strikes of one film move together).

## 1. Early markets overrate the final score
Final Tomatometer minus market-implied median score (from each film's strike ladder):

| hours before settlement | films | mean | median | share where final came in lower |
|---|---|---|---|---|
| 336 (2 weeks) | 60 | **−6.5** | −5.8 | 60% |
| 168 (1 week) | 88 | **−2.3** | −1.2 | 53% |
| 96 | 97 | +0.4 | +0.5 | 42% |
| 24 | 93 | +0.6 | +0.5 | 24% |

(the late +0.5 is a strike-interpolation artifact). Consistent with early reviews running hot and the score
sliding as more critics post; the market only fully prices that within the last ~4 days.

## 2. Strategy: buy NO on 35–80¢ strikes 1–2 weeks out
| version | trades | films | P&L | per trade | P(loss) | by quarter |
|---|---|---|---|---|---|---|
| NO 35–80¢, h=336/168 | 423 | 94 | **+$12,324** | $29 | 0.01 | $3.0K / $2.4K / $2.4K / $4.5K |
| NO 50–80¢, h=336/168 | 303 | 92 | +$11,353 | $37 | 0.004 | all positive |
| NO 40–70¢, h=336/168 | 299 | 90 | +$6,575 | $22 | 0.03 | all positive |
| NO 35–80¢, one entry per market (earliest) | 506 | 100 | +$7,037 | $14 | 0.05 | all positive |
| same, but 72–96h out | 302 | 99 | −$2,206 | | 0.79 | |
| same, but 24–48h out | 127 | 74 | −$4,375 | | 0.995 | |

Late in the window the same trade loses; the edge is only early.
Calibration (all horizons): contracts priced 50–65¢ won 51%; 35–50¢ won 39% — YES runs ~4–7 points rich mid-range.

**Capacity:** early markets traded a median ~500 contracts in the 24h before entry (25th pct 158; 72% ≥200), so $100 orders fill;
much larger sizes would move early prices. Rough rate: ~2 films/week, ~8 trades/week ≈ **$250/week at $100/trade** in backtest.

**Caveats:** the price range came from looking at this same data (in-sample), so paper-trade it first.
Last-trade prices are a proxy for the book; the hourly collector now records true bid/ask/depth for live KXRT markets.
Not financial advice.

## Next
- Paper-trade the rule on live films for 4–6 weeks using collected quotes.
- Wikipedia revision history → score + review-count timelines (to model the slide directly: how far scores fall from N reviews).
- Split by genre/franchise, festival premieres vs wide releases, and whether reviews were embargoed at entry.

## 3. Robustness (robustness.py)
- **Held-out:** choosing the price range/horizon on the first 50 films only (to Jul 27) and testing on the next 50:
  chosen rule (NO 35–90¢, 2wk/1wk/4d) **+$6,486** on 410 trades (P(loss) 0.17); the original 35–80¢, 1–2wk rule earned **+$7,586** on 223 (P(loss) 0.02).
- **Worse fills:** +2¢ → $10,975; +3¢ → $9,696; +5¢ → $7,336 (P(loss) 0.06). Survives.
- **One trade per strike** (earliest entry only): $9,263 on 314, P(loss) 0.009.
- **Titles:** sequel/franchise-looking $2,890 (15 films, P 0.09); others $9,434 (79 films, P 0.02).
- **Concentration:** top 5 films = $5,443 of $12,324; without them still $6,881. 52% of films positive (wins are lopsided).

## 4. Live paper trading (started Dec 18)
`collectors/rt_paper.py` runs hourly: enters a $100 paper NO when a live strike is 1–2 weeks out, mid 35–80¢, ≥100 contracts on the YES bid,
entering at the real bid; settles from Kalshi's result. Log: `data/rt_paper/trades.csv`. No real orders.
