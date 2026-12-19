"""Backtest the TSA model against real Kalshi quotes (top of book).
Decision k (0..6): snapshot after k days of the week are published.
Buy YES at ask if p - ask > fee + margin; buy NO at (1-bid) if (1-p) - (1-bid) > fee + margin.
Taker fee = ceil(7% * P * (1-P)) cents per contract. Each signal = 1 contract."""
import math, warnings, numpy as np, pandas as pd
warnings.filterwarnings('ignore')
import tsa_model as tm
s = tm.load()
errs = pd.read_csv('errors.csv', parse_dates=['monday'])
MON = dict(JAN=1,FEB=2,MAR=3,APR=4,MAY=5,JUN=6,JUL=7,AUG=8,SEP=9,OCT=10,NOV=11,DEC=12)
rows = []
for line in open('kalshi_quotes.txt'):
    code, k_, vol, hx = line.strip().split('|')
    sun = pd.Timestamp(2000+int(code[:2]), MON[code[2:5]], int(code[5:7])); m = sun - pd.Timedelta(days=6)
    K = round(float(k_)*1e6); true = s[m:sun].mean(); y = int(true > K)
    for k in range(7):
        q = hx[4*k:4*k+4]
        if 'x' in q: continue
        bid, ask = int(q[:2],16)/100, int(q[2:],16)/100
        if bid <= 0 and ask >= 1: continue
        rows.append(dict(week=code, monday=m, strike=K, k=k, bid=bid, ask=ask, y=y, vol=int(vol)))
q = pd.DataFrame(rows)
cache = {}
def model_p(m, k, K):
    key = (m, k)
    if key not in cache:
        w, g, hol = tm.week_forecast(s, m, k)
        pool = tm.past_pool(errs, m, k, hol)
        cache[key] = (w, pool)
    w, pool = cache[key]
    return tm.prob_above(w, K, pool)
q['p'] = [model_p(r.monday, r.k, r.strike) for r in q.itertuples()]
q = q.dropna(subset=['p'])
fee = lambda P: math.ceil(7*P*(1-P)-1e-9)/100
q.to_csv('market_snapshots.csv', index=False)
print(f"{q.week.nunique()} weeks, {len(q)} quote snapshots with a model probability ({q.monday.min().date()} to {q.monday.max().date()})")

# 1) who is better calibrated where both have a view? (mid, spread <= 10c)
t = q[(q.ask-q.bid) <= 0.10].copy(); t['mid'] = (t.bid+t.ask)/2
print("\nBrier score, model vs market mid (lower is better), spread<=10c")
b = t.groupby('k').apply(lambda d: pd.Series({'n':len(d),'model':((d.p-d.y)**2).mean(),'market':((d.mid-d.y)**2).mean()}))
b.loc['all'] = [len(t), ((t.p-t.y)**2).mean(), ((t.mid-t.y)**2).mean()]
print(b.round(4))

# 2) trading
def trades(q, margin):
    out = []
    for r in q.itertuples():
        ey = r.p - r.ask; en = (1-r.p) - (1-r.bid)
        if r.ask < 1 and ey > fee(r.ask) + margin:
            out.append(dict(k=r.k, week=r.week, side='YES', price=r.ask, edge=ey, pnl=r.y - r.ask - fee(r.ask)))
        elif r.bid > 0 and en > fee(1-r.bid) + margin:
            P = 1-r.bid; out.append(dict(k=r.k, week=r.week, side='NO', price=P, edge=en, pnl=(1-r.y) - P - fee(P)))
    return pd.DataFrame(out)
for margin in [0.0, 0.05, 0.10]:
    tr = trades(q, margin)
    if tr.empty: print(f"\nmargin {margin}: no trades"); continue
    print(f"\n=== Edge threshold: fee + {int(margin*100)}c ===  trades={len(tr)}  total P&L ${tr.pnl.sum():.2f} per 1 contract each  "
          f"avg ${tr.pnl.mean():.3f}/contract  win {100*(tr.pnl>0).mean():.0f}%  avg cost ${tr.price.mean():.2f}")
    g = tr.groupby('k').agg(n=('pnl','size'), pnl=('pnl','sum'), avg=('pnl','mean'), win=('pnl', lambda x:(x>0).mean()))
    print(g.round(3))
    # split halves to check stability
    tr['half'] = np.where(tr.week.str[:2]=='25','2025','2026')
    print(tr.groupby('half').pnl.agg(['size','sum','mean']).round(3))
