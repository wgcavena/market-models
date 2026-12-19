"""Does Google search interest on Fri/Sat/Sun (days TSA hasn't reported yet) improve the TSA blend?
Feature srch_<term> = mean y/y log change in searches over elapsed-but-unreported days of the week,
minus the same over the days TSA has already reported (removes level drift). 0 when no such days."""
import numpy as np, pandas as pd, features as F
W = pd.read_csv('../data/backfill/search_history_windows.csv', parse_dates=['date'])
TERMS = ['flight status', 'tsa wait times', 'airport parking']
def stitch(term):
    wins = sorted(W.window.unique(), key=lambda w: w.split('_')[0]); S = None
    for w in wins:
        x = W[W.window == w].set_index('date')[term].astype(float)
        if S is None: S = x; continue
        ov = S.index.intersection(x.index); ov = [d for d in ov if S[d] > 0 and x[d] > 0]
        if len(ov) < 3: continue
        f = np.median([S[d] / x[d] for d in ov]); x = x * f
        S = pd.concat([S, x[x.index > S.index.max()]])
    return S
SER = {t: stitch(t) for t in TERMS}
for t in TERMS: print(t, SER[t].index.min().date(), SER[t].index.max().date(), len(SER[t]))
ELAPSED = {4: [], 5: [4], 6: [4, 5], 7: [4, 5, 6]}   # snapshot i -> fully elapsed unreported weekday offsets (k=4)
def feat(D, term):
    S = SER[term]; ly = lambda d: np.log(S.get(d, np.nan) + 1) - np.log(S.get(d - pd.Timedelta(days=364), np.nan) + 1)
    out = []
    for r in D.itertuples():
        un = ELAPSED.get(r.i, []) if r.i >= 4 else []
        if not un: out.append(0.0); continue
        a = np.nanmean([ly(r.monday + pd.Timedelta(days=j)) for j in un])
        b = np.nanmean([ly(r.monday + pd.Timedelta(days=j)) for j in range(r.k)]) if r.k else 0.0
        v = a - b; out.append(0.0 if np.isnan(v) else v)
    return np.array(out)

D = pd.read_csv('feature_table.csv', parse_dates=['monday'])
D['lm_late'] = D.lm * D.late; D['lk_late'] = D.lk * D.late
base = ['lm', 'lk', 'late', 'lm_late', 'lk_late']
R0 = F.walk(D, base); p0, n0 = F.profit(R0)
print(f"BASE profit ${p0:,.0f} on {n0} trades, logloss {F.logloss(R0).mean():.4f}")
rows = []
for t in TERMS:
    col = 'srch_' + t.replace(' ', '_'); D[col] = feat(D, t)
    nz = D[col] != 0; print(f"{col}: nonzero {nz.sum()}  corr with (y - mid) on those: {np.corrcoef(D.loc[nz, col], (D.y - D.mid)[nz])[0,1]:+.3f}")
    R1 = F.walk(D, base + [col]); prob, gain = F.compare(R0, R1); pr, n = F.profit(R1)
    rows.append((col, prob, gain, pr, n)); print(f"  + {col}: P(better)={prob:.2f} logloss gain {gain:+.2f} profit ${pr:,.0f} ({n})")
D['srch_all'] = D[[c for c in D.columns if c.startswith('srch_') and c != 'srch_all']].mean(axis=1)
R1 = F.walk(D, base + ['srch_all']); prob, gain = F.compare(R0, R1); pr, n = F.profit(R1)
rows.append(('srch_all', prob, gain, pr, n)); print(f"  + srch_all: P(better)={prob:.2f} logloss gain {gain:+.2f} profit ${pr:,.0f} ({n})")
# does search track TSA itself? y/y search vs y/y TSA on weekend days
s = F.s; xs, ys = [], []
for d in SER['flight status'].index:
    if d.weekday() >= 4 and d >= pd.Timestamp('2025-01-06') and d in s.index and (d - pd.Timedelta(days=364)) in s.index:
        a = np.log(SER['flight status'][d] + 1) - np.log(SER['flight status'].get(d - pd.Timedelta(days=364), np.nan) + 1)
        b = np.log(s[d]) - np.log(s[d - pd.Timedelta(days=364)])
        if not np.isnan(a): xs.append(a); ys.append(b)
print(f"weekend days: corr(y/y 'flight status' searches, y/y TSA) = {np.corrcoef(xs, ys)[0,1]:+.3f} over {len(xs)} days")
pd.DataFrame(rows, columns=['feature', 'p_better', 'll_gain', 'profit', 'trades']).to_csv('search_report.csv', index=False)
