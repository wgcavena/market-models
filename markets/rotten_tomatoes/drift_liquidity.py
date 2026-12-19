"""(1) Implied median score from each film's strike ladder vs final score, by hours to close.
(2) Contracts traded in the 24h before each early snapshot (could you actually trade there?)."""
import numpy as np, pandas as pd
S = pd.read_csv('data/snapshots.csv', parse_dates=['close'])
def median_of(g):
    g = g.sort_values('strike'); k, p = g.strike.values, g.p.values
    p = np.minimum.accumulate(p)  # P(score > k) must fall with k
    if not (p.max() >= .5 >= p.min()): return np.nan
    i = np.argmax(p < .5); return k[i-1] + (k[i]-k[i-1]) * (p[i-1]-.5) / max(p[i-1]-p[i], 1e-9) if i > 0 else np.nan
rows = []
for (film, h), g in S.groupby(['film', 'h']):
    if len(g) >= 3:
        m = median_of(g)
        if not np.isnan(m): rows.append(dict(film=film, h=h, implied=m, final=g.final.iloc[0]))
Dm = pd.DataFrame(rows); Dm['drift'] = Dm.final - Dm.implied
print("== Final score minus market-implied median score (points) ==")
print(Dm.groupby('h').drift.agg(['count', 'mean', 'median', lambda x: (x < 0).mean()]).rename(columns={'<lambda_0>': 'share_below'}).round(2).to_string())
Dm.to_csv('data/implied_median.csv', index=False)

T = pd.read_csv('../../data/backfill/rt_trades.csv.gz'); T['created_time'] = pd.to_datetime(T.created_time, format='ISO8601', utc=True).dt.tz_localize(None)
G = {k: g for k, g in T.groupby('ticker')}
E = S[S.h.isin([336, 168]) & S.p.between(.35, .80)].copy(); vol = []
for r in E.itertuples():
    t = r.close - pd.Timedelta(hours=r.h); g = G[r.ticker]
    vol.append(g[(g.created_time > t - pd.Timedelta(hours=24)) & (g.created_time <= t)]['count'].sum())
E['vol24'] = vol
print("\n== Early entries (35-80c, 1-2 weeks out): contracts traded in prior 24h ==")
print(E.vol24.describe(percentiles=[.1, .25, .5, .75]).round(0).to_string())
print("share with >=200 contracts in prior 24h:", round((E.vol24 >= 200).mean(), 2))
