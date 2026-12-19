"""Score model variants: point error (2025+) and vs Kalshi quotes on the real TSA schedule."""
import math, warnings, datetime as dt, numpy as np, pandas as pd
warnings.filterwarnings('ignore')
from dateutil.easter import easter
import tsa_model as tm
s = tm.load()
base_analog = tm.holiday_analog

def analog_easter(date):
    d = pd.Timestamp(date).date(); y = d.year
    e = easter(y); off = (d - e).days
    if abs(off) <= 8:
        return [easter(y-1) + dt.timedelta(days=off)], True
    return base_analog(date)

def forecast(s, m, k, weekday_growth=0.0, analog=None):
    av = (lambda d: (lambda ds_h: (float(np.nanmean([s.get(pd.Timestamp(x), np.nan) for x in ds_h[0]])), ds_h[1]))(analog(d))) if analog else (lambda d: tm.analog_value(s, d))
    days = [m + pd.Timedelta(days=i) for i in range(7)]; fu = m + pd.Timedelta(days=k)
    ratios = []; wd = {i: [] for i in range(7)}
    for i in range(1, 71):
        d = fu - pd.Timedelta(days=i); a, h = av(d)
        if h or d not in s.index or not np.isfinite(a): continue
        r = s[d]/a
        if len(ratios) < 28: ratios.append(r)
        if len(wd[d.weekday()]) < 6: wd[d.weekday()].append(r)
    g = float(np.median(ratios)) if ratios else 1.0
    if k > 0:
        wn = sum(s[d] for d in days[:k]); wdn = sum(av(d)[0] for d in days[:k])
        wt = k/(k+7.0); g = (1-wt)*g + wt*wn/wdn
    tot = 0; hol_week = False
    for i, d in enumerate(days):
        a, h = av(d); hol_week |= h
        if i < k: tot += s[d]; continue
        gd = g
        if weekday_growth and len(wd[d.weekday()]) >= 3:
            gd = (1-weekday_growth)*g + weekday_growth*float(np.median(wd[d.weekday()]))
        tot += gd*a
    return tot/7, hol_week

def evaluate(name, **kw):
    # walk-forward errors
    errs = []
    for m in tm.mondays('2025-01-06', '2026-12-13'):
        t = s[m:m+pd.Timedelta(days=6)].mean()
        for k in range(5):
            w, hol = forecast(s, m, k, **kw)
            if np.isfinite(w): errs.append(dict(monday=m, k=k, w_hat=w, w_true=t, hol=hol, logerr=math.log(t/w)))
    E = pd.DataFrame(errs)
    mae = (E.w_hat/E.w_true-1).abs().mul(100).groupby(E.k).mean()
    # market comparison
    q = pd.read_csv('market_snapshots_fixed.csv')
    MON = dict(JAN=1,FEB=2,MAR=3,APR=4,MAY=5,JUN=6,JUL=7,AUG=8,SEP=9,OCT=10,NOV=11,DEC=12)
    q['monday'] = [pd.Timestamp(2000+int(c[:2]), MON[c[2:5]], int(c[5:7])) - pd.Timedelta(days=6) for c in q.week]
    q['strike'] = 0
    # need strike: rebuild from quotes file order
    strikes = {}
    for line in open('kalshi_quotes.txt'):
        c, k_, *_ = line.strip().split('|'); strikes.setdefault(c, []).append(round(float(k_)*1e6))
    ps = []; cache = {}
    # recompute p for each snapshot using variant
    rows = []
    for line in open('kalshi_quotes.txt'):
        c, k_, vol, hx = line.strip().split('|')
        m = pd.Timestamp(2000+int(c[:2]), MON[c[2:5]], int(c[5:7])) - pd.Timedelta(days=6); K = round(float(k_)*1e6)
        y = int(s[m:m+pd.Timedelta(days=6)].mean() > K)
        for i, kk in enumerate([0,1,2,3,4,4,4,4]):
            qq = hx[4*i:4*i+4]
            if 'x' in qq: continue
            bid, ask = int(qq[:2],16)/100, int(qq[2:],16)/100
            if bid <= 0 and ask >= 1: continue
            if (m, kk) not in cache:
                w, hol = forecast(s, m, kk, **kw)
                cache[(m, kk)] = (w, tm.past_pool(E, m, kk, hol))
            w, pool = cache[(m, kk)]; p = tm.prob_above(w, K, pool)
            if np.isnan(p): continue
            rows.append(dict(i=i, bid=bid, ask=ask, p=p, y=y, wk=c))
    Q = pd.DataFrame(rows); T = Q[(Q.ask-Q.bid) <= .10]; mid = (T.bid+T.ask)/2
    fee = lambda P: math.ceil(7*P*(1-P)-1e-9)/100
    pnl = []
    for r in Q.itertuples():
        if r.ask < 1 and r.p-r.ask > fee(r.ask)+.05: pnl.append((r.i, r.y-r.ask-fee(r.ask)))
        elif r.bid > 0 and r.bid-r.p > fee(1-r.bid)+.05: P = 1-r.bid; pnl.append((r.i, (1-r.y)-P-fee(P)))
    P_ = pd.DataFrame(pnl, columns=['i','pnl'])
    fri_sun = T[T.i.isin([4,5,6])]
    print(f"{name:28s} MAE k0-4: {' '.join(f'{v:.2f}' for v in mae.values)} | Brier model {((T.p-T.y)**2).mean():.4f} vs mkt {((mid-T.y)**2).mean():.4f}"
          f" | Fri-Sun model {((fri_sun.p-fri_sun.y)**2).mean():.4f} vs mkt {(((fri_sun.bid+fri_sun.ask)/2-fri_sun.y)**2).mean():.4f}"
          f" | trades {len(P_)} P&L ${P_.pnl.sum():.1f} avg {P_.pnl.mean():.3f}")
    return E

if __name__ == '__main__':
    evaluate('baseline')
    evaluate('weekday growth 0.5', weekday_growth=0.5)
    evaluate('weekday growth 1.0', weekday_growth=1.0)
    evaluate('easter', analog=analog_easter)
    evaluate('easter + weekday 0.5', analog=analog_easter, weekday_growth=0.5)
