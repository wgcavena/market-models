"""Feature testing for the TSA model+market blend.
Every snapshot = (week, strike, decision time). Walk-forward: weights fit only on weeks already settled.
A feature is kept only if (a) out-of-sample log loss improves in >=90% of week-block bootstrap resamples
and (b) $100/trade paper profit is not worse than the current set."""
import math, os, sys, warnings, numpy as np, pandas as pd
warnings.filterwarnings('ignore')
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE); sys.path.insert(0, HERE)
import tsa_model as tm
ROOT = os.path.dirname(HERE)
s = tm.load(os.path.join(HERE, 'tsa_daily.csv')); errs = pd.read_csv('errors.csv', parse_dates=['monday'])
MON = dict(JAN=1,FEB=2,MAR=3,APR=4,MAY=5,JUN=6,JUL=7,AUG=8,SEP=9,OCT=10,NOV=11,DEC=12)
INFO = [0,1,2,3,4,4,4,4]; HRS = [20,16,16,16,16,16,16,28.5]
trades = pd.read_csv(os.path.join(ROOT, 'data/backfill/kalshi_tsa_trades.csv.gz'), parse_dates=['created_time'])
TR = {k: g.sort_values('created_time') for k, g in trades.groupby('ticker')}
L = lambda p: np.log(np.clip(p, .01, .99)/(1-np.clip(p, .01, .99)))

def build():
    cache, rows = {}, []
    for code, k_, vol, hx in (l.strip().split('|') for l in open(os.path.join(ROOT, 'data/history/kalshi_quotes.txt'))):
        sun = pd.Timestamp(2000+int(code[:2]), MON[code[2:5]], int(code[5:7])); m = sun - pd.Timedelta(days=6)
        K = round(float(k_)*1e6); y = int(s[m:sun].mean() > K); tk = f"KXTSAW-{code}-A{k_}"; tt = TR.get(tk)
        prev_mid = None; mon_mid = None
        for i in range(8):
            qq = hx[4*i:4*i+4]
            if 'x' in qq: continue
            bid, ask = int(qq[:2],16)/100, int(qq[2:],16)/100
            if bid <= 0 and ask >= 1: continue
            k = INFO[i]
            if (m, k) not in cache:
                w, g, hol = tm.week_forecast(s, m, k); cache[(m, k)] = (w, tm.past_pool(errs, m, k, hol), hol, g)
            w, pool, hol, g = cache[(m, k)]; p = tm.prob_above(w, K, pool)
            if np.isnan(p): continue
            mid = (bid+ask)/2; snap = (m + pd.Timedelta(days=i, hours=HRS[i])).tz_localize('UTC')
            f24 = v24 = 0.0
            if tt is not None:
                ww = tt[(tt.created_time >= snap - pd.Timedelta(hours=24)) & (tt.created_time < snap)]
                f24 = ww.loc[ww.taker_side=='yes','count'].sum() - ww.loc[ww.taker_side=='no','count'].sum(); v24 = ww['count'].sum()
            pe = errs[(errs.k==0) & (errs.monday == m - pd.Timedelta(days=7))].logerr
            rows.append(dict(week=code, monday=m, i=i, k=k, strike=K, bid=bid, ask=ask, mid=mid, p=p, y=y,
                lm=L(p), lk=L(mid), spread=ask-bid, mom_prev=(mid - prev_mid) if prev_mid is not None else 0.0,
                mom_week=(mid - mon_mid) if mon_mid is not None else 0.0, flow=np.sign(f24)*np.log1p(abs(f24)), vol24=np.log1p(v24),
                prev_err=float(pe.iloc[0]) if len(pe) else 0.0, hol=float(hol), growth=g-1,
                gap=(w-K)/w, month_sin=math.sin(2*math.pi*m.month/12), month_cos=math.cos(2*math.pi*m.month/12),
                late=float(i>=4), disagree=abs(p-mid)))
            if mon_mid is None: mon_mid = mid
            prev_mid = mid
    return pd.DataFrame(rows)

def fit(X, y, l2=2.0):
    w = np.zeros(X.shape[1])
    for _ in range(50):
        p = 1/(1+np.exp(-X@w)); R = np.r_[0, np.ones(len(w)-1)]*l2
        w -= np.linalg.solve((X.T*(p*(1-p)))@X + np.diag(R), X.T@(p-y) + R*w)
    return w

def walk(D, feats):
    out = []
    X_all = lambda d: np.column_stack([np.ones(len(d))] + [d[f].values for f in feats])
    mu = D[feats].mean(); sd = D[feats].std().replace(0, 1)
    Z = D.copy(); Z[feats] = (D[feats]-mu)/sd   # scaling only (no outcome info)
    for wk in sorted(Z.monday.unique()):
        tr = Z[Z.monday < wk - pd.Timedelta(days=6)]
        if tr.monday.nunique() < 12: continue
        te = Z[Z.monday == wk].copy(); w = fit(X_all(tr), tr.y.values)
        te['pb'] = 1/(1+np.exp(-X_all(te)@w)); out.append(te)
    return pd.concat(out)

fee = lambda P: math.ceil(7*P*(1-P)-1e-9)/100
def profit(R, col='pb', margin=.05, minp=.15):
    tot = 0; n = 0
    for r in R.itertuples():
        q = getattr(r, col)
        if r.ask < 1 and r.ask >= minp and q - r.ask > fee(r.ask)+margin: P, win = r.ask, r.y
        elif r.bid > 0 and 1-r.bid >= minp and r.bid - q > fee(1-r.bid)+margin: P, win = 1-r.bid, 1-r.y
        else: continue
        c = math.floor(100/(P+fee(P))); tot += c*win - c*(P+fee(P)); n += 1
    return tot, n

def logloss(R, col='pb'):
    q = np.clip(R[col], 1e-4, 1-1e-4); return -(R.y*np.log(q) + (1-R.y)*np.log(1-q))

def compare(R0, R1, B=2000, seed=0):
    a = R0.assign(ll=logloss(R0)).groupby('week').ll.sum(); b = R1.assign(ll=logloss(R1)).groupby('week').ll.sum()
    d = (a - b).dropna(); rng = np.random.default_rng(seed)
    bs = [d.sample(len(d), replace=True, random_state=int(rng.integers(1e9))).sum() for _ in range(B)]
    return float(np.mean(np.array(bs) > 0)), d.sum()

if __name__ == '__main__':
    D = build(); D.to_csv('feature_table.csv', index=False)
    base = ['lm', 'lk', 'late']
    cands = ['spread','mom_prev','mom_week','flow','vol24','prev_err','hol','growth','gap','month_sin','month_cos','disagree']
    D['lm_late'] = D.lm*D.late; D['lk_late'] = D.lk*D.late; base += ['lm_late','lk_late']
    cur = list(base); R0 = walk(D, cur); p0, n0 = profit(R0)
    print(f"BASE blend: OOS Brier {((R0.pb-R0.y)**2).mean():.4f} vs market {((R0.mid-R0.y)**2).mean():.4f}, logloss {logloss(R0).mean():.4f}, profit ${p0:,.0f} on {n0} trades")
    report = []
    while True:
        best = None
        for f in [c for c in cands if c not in cur]:
            R1 = walk(D, cur+[f]); prob, gain = compare(R0, R1); pr, n = profit(R1)
            report.append((len(cur), f, prob, gain, pr, n))
            print(f"  + {f:10s} P(better)={prob:.2f}  logloss gain={gain:+.1f}  profit ${pr:,.0f} ({n})", flush=True)
            if prob >= 0.90 and pr >= p0 and (best is None or gain > best[2]): best = (f, R1, gain, pr)
        if not best: break
        cur.append(best[0]); R0, p0 = best[1], best[3]; print(f"KEEP {best[0]} -> profit ${p0:,.0f}")
    print("FINAL features:", cur)
    pd.DataFrame(report, columns=['step','feature','p_better','ll_gain','profit','trades']).to_csv('feature_report.csv', index=False)
    R0.to_csv('blend_oos.csv', index=False)
