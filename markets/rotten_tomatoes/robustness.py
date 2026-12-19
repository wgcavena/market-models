"""Robustness checks for 'buy NO mid-range early'. (a) held-out: pick range/horizon on first half of films, test on second;
(b) worse fills (+2c, +3c); (c) one trade per film-strike; (d) franchise/sequel vs original; (e) leave-one-film-out influence."""
import math, itertools, numpy as np, pandas as pd
S = pd.read_csv('data/snapshots.csv', parse_dates=['close'])
fee = lambda P: math.ceil(7*P*(1-P)-1e-9)/100
def pnl(D, lo, hi, slip=.01):
    D = D[(D.p >= lo) & (D.p <= hi)]; out = []
    for r in D.itertuples():
        P = min(1-r.p+slip, .99); c = math.floor(100/(P+fee(P))); out.append(c*(1-r.y) - c*(P+fee(P)))
    return D.assign(pnl=out)
def boot(R, B=3000):
    f = R.groupby('film').pnl.sum(); rng = np.random.default_rng(2)
    return np.mean([f.sample(len(f), replace=True, random_state=int(rng.integers(1e9))).sum() <= 0 for _ in range(B)])
order = S.groupby('film').close.max().sort_values(); half = set(order.index[:len(order)//2])
A, Bh = S[S.film.isin(half)], S[~S.film.isin(half)]
print(f"(a) HELD-OUT: first half {len(half)} films (to {order.iloc[len(order)//2-1].date()}), second half {len(order)-len(half)} films")
grid = []
for lo, hi in itertools.product([.2,.3,.35,.4,.5,.6], [.6,.7,.8,.9]):
    if hi <= lo: continue
    for hs in [(336,), (168,), (336,168), (336,168,96), (96,72)]:
        R = pnl(A[A.h.isin(hs)], lo, hi); grid.append((R.pnl.sum(), lo, hi, hs, len(R)))
grid.sort(reverse=True)
for g in grid[:5]: print(f"   train best: NO {g[1]:.2f}-{g[2]:.2f} h={g[3]}  train P&L ${g[0]:,.0f} ({g[4]})")
_, lo, hi, hs, _ = grid[0]; R = pnl(Bh[Bh.h.isin(hs)], lo, hi)
print(f"   >>> TEST on unseen films: NO {lo:.2f}-{hi:.2f} h={hs}: ${R.pnl.sum():,.0f} on {len(R)} trades, ${R.pnl.mean():.2f}/trade, P(loss)={boot(R):.3f}")
R = pnl(Bh[Bh.h.isin([336,168])], .35, .80); print(f"   original rule on second half: ${R.pnl.sum():,.0f} ({len(R)}) P(loss)={boot(R):.3f}")
E = S[S.h.isin([336,168])]
print("(b) worse fills:")
for sl in [.01,.02,.03,.05]:
    R = pnl(E, .35, .80, sl); print(f"   +{int(sl*100)}c: ${R.pnl.sum():,.0f} ({len(R)})  P(loss)={boot(R):.3f}")
R = pnl(E, .35, .80).sort_values('h', ascending=False).groupby('ticker').head(1)
print(f"(c) one trade per strike (earliest of 2wk/1wk): ${R.pnl.sum():,.0f} on {len(R)}  P(loss)={boot(R):.3f}")
fr = E.film.str.contains(r'\d|:|Part |Chapter|Returns|Again', regex=True)
for name, sub in [('sequel/franchise-looking titles', E[fr]), ('other titles', E[~fr])]:
    R = pnl(sub, .35, .80); print(f"(d) {name}: ${R.pnl.sum():,.0f} on {len(R)}, {R.film.nunique()} films, P(loss)={boot(R):.3f}")
R = pnl(E, .35, .80); f = R.groupby('film').pnl.sum().sort_values()
print(f"(e) biggest film contributions: top 5 ${f.tail(5).sum():,.0f} of ${f.sum():,.0f}; without top 5: ${f.iloc[:-5].sum():,.0f}; films positive {np.mean(f>0):.0%}")
print("    top 5:", ", ".join(f"{k} ${v:,.0f}" for k, v in f.tail(5).items()))
print("    bottom 3:", ", ".join(f"{k} ${v:,.0f}" for k, v in f.head(3).items()))
