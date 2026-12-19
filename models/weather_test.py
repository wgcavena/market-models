import warnings, numpy as np, pandas as pd
warnings.filterwarnings('ignore')
import tsa_model as tm
s = tm.load()
# weather: share of hub traffic (%) with snow>=5cm, rain>=25mm, gusts>=70km/h
W = pd.DataFrame(0.0, index=pd.date_range('2024-01-01', periods=1082), columns=['snow','rain','gust'])
for tok in open('weather_days.txt').read().strip().split(';'):
    t, sn, rn, gu, th = map(int, tok.split(','))
    W.iloc[t] = [sn, rn, gu]
# daily residual vs the Monday (k=0) forecast of its week -> no same-week info used
rows = []
for m in tm.mondays('2025-01-06', '2026-12-13'):
    w, g, hol = tm.week_forecast(s, m, 0)
    for i in range(7):
        d = m + pd.Timedelta(days=i); a, h = tm.analog_value(s, d)
        an = tm.holiday_analog(d)[0][0]; an = pd.Timestamp(an)
        rows.append(dict(d=d, dow=d.weekday(), hol=h, r=np.log(s[d]/(g*a)),
                         **{f'{c}0': W.at[d, c] for c in W}, **{f'{c}1': W.at[d-pd.Timedelta(days=1), c] for c in W},
                         **{f'{c}A': W.at[an, c] if an in W.index else 0 for c in W}))
D = pd.DataFrame(rows)
X_cols = ['snow0','rain0','gust0','snow1','rain1','gust1','snowA','rainA','gustA']
def fit(df, cols):
    X = np.column_stack([np.ones(len(df))] + [df[c] for c in cols]); y = df.r.values
    b, *_ = np.linalg.lstsq(X, y, rcond=None); res = y - X@b
    r2 = 1 - res.var()/y.var(); return b, r2, res
for name, df in [('all non-holiday days', D[~D.hol]), ('Fri-Sun non-holiday', D[(~D.hol) & D.dow.isin([4,5,6])])]:
    b, r2, _ = fit(df, X_cols)
    print(f"\n{name}: n={len(df)}, daily miss sd={df.r.std()*100:.2f}%, R2 from weather={r2:.3f}")
    for c, v in zip(['const']+X_cols, b): print(f"   {c:6s} {v*100:+.3f} % per 1% of hub traffic")
# how many big-weather days, and the average miss on them
big = D[(D.snow0 >= 10) | (D.rain0 >= 20) | (D.gust0 >= 15)]
print(f"\nBig-weather days: {len(big)}; avg daily miss {big.r.mean()*100:+.2f}% vs {D.r.mean()*100:+.2f}% overall")
print(big.sort_values('r').head(8)[['d','r','snow0','rain0','gust0']].assign(r=lambda x:(x.r*100).round(1)).to_string(index=False))
