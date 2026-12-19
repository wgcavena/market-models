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

## 5. Does the slide depend on the film's early score? (not adopted)
Final minus market-implied median at 1–2 weeks out, by implied score: <60: −5.3 · 60–75: −8.0 · 75–88: −1.8 · 88+: +0.1.
The NO rule made $11.9K on films implied <75 vs $1.1K on 75+ — **but only in Aug–Dec**. In Jan–Jul both groups earned about the same
($2.6K vs $2.1K) and the slide was larger for 75+ films. Unstable across halves, so the rule stays as is. Watch it in paper trading.

## 6. Wikipedia score timelines (backfill/rt_wiki_timeline.py)
Editors record the Tomatometer and review count in each film's reception section; revision history gives a timeline (47 of 100 films matched).
- **Too laggy to trade on directly:** 2h before settlement the Wikipedia score still differs from final by ~4 points (sd); a walk-forward
  model on it lost to the market (Brier 0.090 vs 0.029). A real live score feed would need a licensed source (e.g. OMDb API).
- **But it dates when reviews come out:** the first Wikipedia score appears a median **5 days** before settlement (IQR 3–9).

## 7. The edge is pre-review optimism
Splitting the NO rule (35–80¢, 1–2 weeks out) by whether any reviews were published at entry (films with a timeline):

| at entry | trades | films | P&L | per trade | NO won |
|---|---|---|---|---|---|
| **no reviews yet** | 155 | 36 | **+$6,968** | $45 | 64% |
| reviews out | 22 | 11 | −$45 | −$2 | 45% |

Before critics publish, the market's guess runs high; once reviews land it corrects within days and the edge is gone.
**Practical rule:** buy NO on mid-priced strikes only before the review embargo lifts. The paper trader (168–336h) is mostly in that window.
