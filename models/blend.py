"""Walk-forward blend of model probability and Kalshi mid. Fit logistic regression on past weeks only."""
import math, numpy as np, pandas as pd
q = pd.read_csv('market_snapshots_fixed.csv')
MON=dict(JAN=1,FEB=2,MAR=3,APR=4,MAY=5,JUN=6,JUL=7,AUG=8,SEP=9,OCT=10,NOV=11,DEC=12)
q['date']=[pd.Timestamp(2000+int(c[:2]),MON[c[2:5]],int(c[5:7])) for c in q.week]
q['mid']=(q.bid+q.ask)/2
L=lambda p: np.log(np.clip(p,.01,.99)/(1-np.clip(p,.01,.99)))
q['lm']=L(q.p); q['lk']=L(q.mid); q['late']=(q.i>=4).astype(float)
def fit(X,y,l2=1.0,it=300):
    w=np.zeros(X.shape[1])
    for _ in range(it):
        p=1/(1+np.exp(-X@w)); g=X.T@(p-y)+l2*np.r_[0,w[1:]]; H=(X.T*(p*(1-p)))@X+l2*np.diag(np.r_[0,np.ones(len(w)-1)])
        w-=np.linalg.solve(H,g)
    return w
feats=lambda d: np.column_stack([np.ones(len(d)), d.lm, d.lk, d.lm*d.late, d.lk*d.late])
weeks=sorted(q.date.unique()); out=[]
for wk in weeks:
    tr=q[q.date<wk-pd.Timedelta(days=6)]   # only weeks already settled
    te=q[q.date==wk]
    if tr.date.nunique()<12: continue
    w=fit(feats(tr),tr.y.values); te=te.copy(); te['pb']=1/(1+np.exp(-feats(te)@w)); out.append(te)
R=pd.concat(out); T=R[(R.ask-R.bid)<=.10]
print(f"weeks scored {R.date.nunique()} (blend fit on prior weeks only)")
print("Brier  model {:.4f}  market {:.4f}  blend {:.4f}".format(((T.p-T.y)**2).mean(),((T.mid-T.y)**2).mean(),((T.pb-T.y)**2).mean()))
print(T.groupby('snap').apply(lambda d: pd.Series({'model':((d.p-d.y)**2).mean(),'market':((d.mid-d.y)**2).mean(),'blend':((d.pb-d.y)**2).mean()})).round(4))
fee=lambda P: math.ceil(7*P*(1-P)-1e-9)/100
def bt(col,margin=.05,minp=.15):
    o=[]
    for r in R.itertuples():
        p=getattr(r,col)
        if r.ask<1 and r.ask>=minp and p-r.ask>fee(r.ask)+margin: P=r.ask; win=r.y
        elif r.bid>0 and 1-r.bid>=minp and r.bid-p>fee(1-r.bid)+margin: P=1-r.bid; win=1-r.y
        else: continue
        n=math.floor(100/(P+fee(P))); o.append((r.date,r.snap,n*(P+fee(P)),n*win-n*(P+fee(P))))
    return pd.DataFrame(o,columns=['date','snap','cost','profit'])
for col in ['p','pb']:
    t=bt(col); t['period']=pd.cut(t.date,pd.to_datetime(['2025-05-01','2025-11-01','2026-05-01','2026-12-31']),labels=['May-Oct25','Nov25-Apr26','May-Dec26'])
    print(f"\n{'MODEL' if col=='p' else 'BLEND'}: $100/trade, fee+5c, no contracts under 15c: trades {len(t)}, staked ${t.cost.sum():,.0f}, profit ${t.profit.sum():,.0f} ({100*t.profit.sum()/t.cost.sum():.1f}%)")
    print(t.groupby('period').profit.agg(['size','sum']).round(0).to_string())
    print(t.groupby('snap').profit.agg(['size','sum']).round(0).to_string())
