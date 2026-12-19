"""Uses Wikipedia score timelines (score, review count over time) for KXRT films.
(1) how far the score moves from 'current' (as of each snapshot) to final, by hours left and review count;
(2) does the market's implied median track the current score (anchoring) or anticipate the slide?
(3) walk-forward model P(final > strike | current score, reviews, hours left), vs market and vs the NO rule."""
import math, numpy as np, pandas as pd
from scipy.stats import norm
S = pd.read_csv('data/snapshots.csv', parse_dates=['close'])
I = pd.read_csv('data/implied_median.csv')
W = pd.read_csv('../../data/backfill/rt_wiki_timeline.csv')
W['rev_ts'] = pd.to_datetime(W.rev_ts, utc=True).dt.tz_localize(None)
W = W.sort_values('rev_ts'); TL = {f: g for f, g in W.groupby('film')}
fee = lambda P: math.ceil(7*P*(1-P)-1e-9)/100
def current(film, t):
    g = TL.get(film)
    if g is None: return np.nan, np.nan
    g = g[g.rev_ts <= t]
    return (g.score.iloc[-1], g.n_reviews.iloc[-1]) if len(g) else (np.nan, np.nan)
S['t'] = S.close - pd.to_timedelta(S.h, unit='h')
cur = [current(r.film, r.t) for r in S.itertuples()]
S['cur'] = [c[0] for c in cur]; S['n'] = [c[1] for c in cur]
X = S.dropna(subset=['cur']).copy()
print(f"films with a timeline: {S[S.cur.notna()].film.nunique()} of {S.film.nunique()}; snapshots with current score: {len(X)}")
F = X.groupby(['film', 'h']).first().reset_index()
F['move'] = F.final - F.cur
print("\n(1) final minus then-current score, by hours before settlement")
print(F.groupby('h').move.agg(['count', 'mean', 'median', 'std', lambda x: (x < 0).mean()]).rename(columns={'<lambda_0>': 'share_down'}).round(2).to_string())
F['nb'] = pd.cut(F.n, [0, 40, 80, 150, 1000])
print("\n    by review count at the time")
print(F.groupby('nb', observed=True).move.agg(['count', 'mean', 'median', 'std']).round(2).to_string())
J = F.merge(I, on=['film', 'h'], suffixes=('', '_i'))
J['mkt_minus_cur'] = J.implied - J.cur
print("\n(2) market-implied median minus then-current score (negative = market expects the slide)")
print(J.groupby('h').agg(n=('film', 'size'), mkt_minus_cur=('mkt_minus_cur', 'mean'), final_minus_cur=('move', 'mean'),
                         final_minus_mkt=('drift', 'mean')).round(2).to_string())

# (3) walk-forward model: final = cur + mu + sd*z, mu/sd fit on earlier films within the same horizon band
X['band'] = pd.cut(X.h, [0, 30, 100, 400], labels=['<=24h', '48-96h', '1-2wk'])
films = X.groupby('film').close.max().sort_values()
out = []
for i, (film, cl) in enumerate(films.items()):
    tr = F[F.film.isin(films.index[:i])]
    if tr.film.nunique() < 8: continue
    for r in X[X.film == film].itertuples():
        b = tr[(tr.h >= r.h * .5) & (tr.h <= r.h * 2)]
        if len(b) < 6: continue
        mu, sd = b.move.mean(), max(b.move.std(), .75)
        q = 1 - norm.cdf((r.strike + .5 - (r.cur + mu)) / sd)   # 'above K' means final >= K+1 (integer scores)
        out.append(dict(film=film, close=r.close, h=r.h, strike=r.strike, p=r.p, y=r.y, q=float(np.clip(q, .01, .99))))
R = pd.DataFrame(out)
if len(R):
    ll = lambda v: -(R.y*np.log(np.clip(v, .01, .99)) + (1-R.y)*np.log(1-np.clip(v, .01, .99))).mean()
    print(f"\n(3) model vs market on {len(R)} snapshots, {R.film.nunique()} films: Brier model {((R.q-R.y)**2).mean():.4f} market {((R.p-R.y)**2).mean():.4f}; log loss model {ll(R.q):.4f} market {ll(R.p):.4f}")
    for band, d in R.groupby(pd.cut(R.h, [0, 30, 100, 400])):
        print(f"    h {band}: n={len(d)} Brier model {((d.q-d.y)**2).mean():.4f} market {((d.p-d.y)**2).mean():.4f}")
    def trade(D, m=.05):
        tot = []
        for r in D.itertuples():
            if r.q - (r.p+.01) > fee(r.p+.01) + m: P, win = r.p+.01, r.y
            elif (r.p-.01) - r.q > fee(1-r.p+.01) + m: P, win = 1-r.p+.01, 1-r.y
            else: continue
            if not (.05 <= P <= .95): continue
            c = math.floor(100/(P+fee(P))); tot.append(dict(film=r.film, h=r.h, pnl=c*win - c*(P+fee(P))))
        return pd.DataFrame(tot)
    for m in [.05, .10]:
        T = trade(R, m)
        if len(T):
            f = T.groupby('film').pnl.sum(); rng = np.random.default_rng(3)
            pl = np.mean([f.sample(len(f), replace=True, random_state=int(rng.integers(1e9))).sum() <= 0 for _ in range(2000)])
            print(f"    model taker trades (edge>fee+{m:.2f}): {len(T)} trades, {f.size} films, P&L ${T.pnl.sum():,.0f}, P(loss) {pl:.2f}")
    R.to_csv('data/wiki_model_oos.csv', index=False)
