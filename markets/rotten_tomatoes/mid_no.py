"""Follow-up: YES looks overpriced in the 35-80c range. Test buying NO there, by horizon and over time."""
import math, numpy as np, pandas as pd
S = pd.read_csv('data/snapshots.csv', parse_dates=['close'])
fee = lambda P: math.ceil(7*P*(1-P)-1e-9)/100
def run(D, lo, hi, side='no'):
    out=[]
    for r in D.itertuples():
        if not (lo <= r.p <= hi): continue
        P = min(1-r.p+.01,.99) if side=='no' else min(r.p+.01,.99); win = (1-r.y) if side=='no' else r.y
        c = math.floor(100/(P+fee(P))); out.append(dict(film=r.film, close=r.close, h=r.h, pnl=c*win-c*(P+fee(P))))
    return pd.DataFrame(out)
def rep(name,R):
    if R.empty: print(name,'none'); return
    f=R.groupby('film').pnl.sum(); rng=np.random.default_rng(1)
    bs=np.array([f.sample(len(f),replace=True,random_state=int(rng.integers(1e9))).sum() for _ in range(3000)])
    R=R.sort_values('close').reset_index(drop=True); q=np.array_split(np.arange(len(R)),4)
    print(f"{name:36s} n={len(R):4d} films={f.size:3d} P&L ${R.pnl.sum():7,.0f} ${R.pnl.mean():6.2f}/trade P(loss)={np.mean(bs<=0):.3f} quarters: "+" ".join(f"${R.pnl.iloc[x].sum():,.0f}" for x in q))
for lo,hi in [(.35,.80),(.40,.70),(.50,.80)]:
    for hs in [[336,168],[96,72],[48,24],[12,6,2]]:
        rep(f"NO {lo:.2f}-{hi:.2f} h={hs}", run(S[S.h.isin(hs)], lo, hi))
first = S[(S.p>=.35)&(S.p<=.80)].sort_values('h',ascending=False).groupby('ticker').head(1)
rep("NO .35-.80 first entry per market", run(first,.35,.80))
first2 = S[(S.p>=.35)&(S.p<=.80)&(S.h<=96)].sort_values('h',ascending=False).groupby('ticker').head(1)
rep("NO .35-.80 first entry, h<=96", run(first2,.35,.80))
S['q']=S.close.dt.to_period('Q'); m=S[(S.p>=.35)&(S.p<=.8)]
print(m.groupby('q').apply(lambda d: pd.Series(dict(n=len(d),films=d.film.nunique(),price=d.p.mean(),actual=d.y.mean(),gap=d.p.mean()-d.y.mean()))).round(3).to_string())
