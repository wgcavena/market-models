import math
import numpy as np
import pandas as pd
from tsa_model import load, build_errors, prob_above, past_pool

s = load()
errs = build_errors(s, start="2025-01-06")
errs.to_csv("errors.csv", index=False)

# ---- point accuracy by days known ----
errs["abs_pct"] = (errs.w_hat / errs.w_true - 1).abs() * 100
eval_e = errs[errs.monday >= "2025-01-06"]
print("Point error of weekly average (weeks from 2024), % of actual")
print(eval_e.groupby(["k"]).abs_pct.agg(["mean", "median", lambda x: x.quantile(.9)])
      .rename(columns={"<lambda_0>": "p90"}).round(2))
print("\nHoliday vs normal weeks, mean abs % error")
print(eval_e.groupby(["hol", "k"]).abs_pct.mean().unstack(0).round(2))

# naive baseline: last week's average (k=0) and known-days mean (k>=1)
def naive(row):
    m = row.monday
    if row.k == 0:
        return s[m - pd.Timedelta(days=7):m - pd.Timedelta(days=1)].mean()
    known = s[m:m + pd.Timedelta(days=row.k - 1)]
    return known.mean()
eval_e = eval_e.copy()
eval_e["naive"] = eval_e.apply(naive, axis=1)
eval_e["naive_pct"] = (eval_e.naive / eval_e.w_true - 1).abs() * 100
print("\nModel vs naive (mean abs % error)")
print(eval_e.groupby("k")[["abs_pct", "naive_pct"]].mean().round(2))

# ---- probabilistic backtest on Kalshi-style strikes (50k steps) ----
rows = []
for _, r in eval_e.iterrows():
    pool = past_pool(errs, r.monday, r.k, r.hol)
    base = round(r.w_hat / 50000) * 50000
    for K in [base + 50000 * j for j in range(-3, 4)]:
        p = prob_above(r.w_hat, K, pool)
        if np.isnan(p):
            continue
        rows.append(dict(monday=r.monday, k=r.k, hol=r.hol, strike=K, p=p,
                         y=int(r.w_true > K)))
pr = pd.DataFrame(rows)
pr.to_csv("prob_backtest.csv", index=False)
pr["brier"] = (pr.p - pr.y) ** 2
eps = 1e-4
pr["logloss"] = -(pr.y * np.log(np.clip(pr.p, eps, 1)) + (1 - pr.y) * np.log(np.clip(1 - pr.p, eps, 1)))
print("\nBrier / log loss by k (lower is better), weeks from 2024")
print(pr.groupby("k")[["brier", "logloss"]].mean().round(4))

# calibration
pr["bin"] = pd.cut(pr.p, [0, .05, .15, .3, .5, .7, .85, .95, 1], include_lowest=True)
cal = pr.groupby("bin", observed=True).agg(n=("y", "size"), mean_p=("p", "mean"), hit=("y", "mean")).round(3)
print("\nCalibration (all k)")
print(cal)
# "uncertain" contracts: model between 10% and 90%
mid = pr[(pr.p > .1) & (pr.p < .9)]
print("\nContracts the model rates 10-90%: count by k")
print(mid.groupby("k").size())
