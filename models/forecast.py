"""Forecast a week as of a data cutoff: uses only TSA days <= cutoff."""
import sys, pandas as pd, numpy as np
from tsa_model import load, week_forecast, prob_above, past_pool
s_all = load()
errs = pd.read_csv('errors.csv', parse_dates=['monday'])

def forecast(monday, cutoff, strikes):
    monday, cutoff = pd.Timestamp(monday), pd.Timestamp(cutoff)
    s = s_all[:cutoff]
    k = max(0, min(7, (cutoff - monday).days + 1))
    w_hat, g, hol = week_forecast(s, monday, k)
    # errors only from weeks finished before the cutoff
    pool = past_pool(errs[errs.monday + pd.Timedelta(days=7) <= cutoff + pd.Timedelta(days=1)], monday, k, hol)
    probs = {K: prob_above(w_hat, K, pool) for K in strikes}
    sd = np.std(pool) * w_hat
    return k, w_hat, g, hol, sd, probs

cases = [
  ("Dec 7-13 as of Sun Dec 13 7:33am (Mon-Fri known)", "2026-12-07", "2026-12-11",
   {2200000: .98, 2250000: .63, 2300000: .02}),
  ("Dec 14-20 as of Tue Dec 15 7:33am (nothing known)", "2026-12-14", "2026-12-13",
   {2300000: .88, 2350000: .65, 2400000: .36}),
]
for name, m, c, mkt in cases:
    k, w, g, hol, sd, pr = forecast(m, c, list(mkt))
    true = s_all[m:pd.Timestamp(m) + pd.Timedelta(days=6)]
    print(f"\n{name}\n  days known={k}  forecast avg={w:,.0f} (±{sd:,.0f} 1sd)  growth vs last yr={g:.3f}  holiday week={hol}")
    for K, mp in mkt.items():
        print(f"   above {K/1e6:.2f}M: model {pr[K]*100:5.1f}%   market {mp*100:4.0f}%")
    if len(true) == 7:
        print(f"  ACTUAL avg = {true.mean():,.0f}")
