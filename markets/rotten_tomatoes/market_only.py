"""Market-only backtests for Kalshi Rotten Tomatoes (KXRT), from trade tapes + settlements.
Price at time T = last trade at/before T, kept only if that trade is within 12h (otherwise stale).
Execution assumption: taker buys at last price + 1c (spreads are ~1c in active books), plus Kalshi taker fee."""
import math, numpy as np, pandas as pd
B = '../../data/backfill/'
M = pd.read_csv(B + 'rt_markets.csv'); M['close_time'] = pd.to_datetime(M.close_time, format='ISO8601', utc=True).dt.tz_localize(None)
M = M[M.result.isin(['yes', 'no'])].copy(); M['y'] = (M.result == 'yes').astype(int)
M['film'] = M.title.str.replace(r'\s*Rotten Tomatoes score\??$', '', regex=True)
T = pd.read_csv(B + 'rt_trades.csv.gz'); T['created_time'] = pd.to_datetime(T.created_time, format='ISO8601', utc=True).dt.tz_localize(None)
T = T[T.ticker.isin(M.ticker)].sort_values('created_time')
G = {k: (g.created_time.values, g.yes_price.values.astype(float), g['count'].values.astype(float)) for k, g in T.groupby('ticker')}
fee = lambda P: math.ceil(7 * P * (1 - P) - 1e-9) / 100
print(f"{len(M)} settled markets, {M.event_ticker.nunique()} films, {len(T):,} trades, {T['count'].sum():,.0f} contracts")
print("final score known for", M.expiration_value.notna().sum(), "markets")

HRS = [336, 168, 96, 72, 48, 24, 12, 6, 2]
rows = []
for r in M.itertuples():
    if r.ticker not in G: continue
    ts, px, ct = G[r.ticker]
    for h in HRS:
        t = np.datetime64(r.close_time - pd.Timedelta(hours=h))
        j = np.searchsorted(ts, t, side='right') - 1
        if j < 0 or (t - ts[j]) > np.timedelta64(12, 'h'): continue
        rows.append(dict(ticker=r.ticker, film=r.film, event=r.event_ticker, close=r.close_time, strike=r.floor_strike, h=h, p=px[j], y=r.y,
                         final=pd.to_numeric(r.expiration_value, errors='coerce')))
S = pd.DataFrame(rows); S.to_csv('data/snapshots.csv', index=False)
print(f"snapshots: {len(S):,}")

print("\n== Calibration: mean price vs actual YES rate, by price bucket (all horizons) ==")
S['bucket'] = pd.cut(S.p, [0, .05, .1, .2, .35, .5, .65, .8, .9, .95, 1.0])
cal = S.groupby('bucket', observed=True).agg(n=('y', 'size'), price=('p', 'mean'), actual=('y', 'mean'), films=('film', 'nunique'))
print(cal.round(3).to_string())
print("\n== Brier by hours to close ==")
print(S.groupby('h').apply(lambda d: pd.Series(dict(n=len(d), brier=((d.p - d.y) ** 2).mean()))).round(4).T.to_string())

def strat(D, rule):
    """rule(row)-> 'yes'/'no'/None. Returns per-trade P&L at $100 per trade."""
    out = []
    for r in D.itertuples():
        side = rule(r)
        if side is None: continue
        P = min(r.p + .01, .99) if side == 'yes' else min(1 - r.p + .01, .99)
        win = r.y if side == 'yes' else 1 - r.y
        c = math.floor(100 / (P + fee(P)))
        out.append(dict(film=r.film, close=r.close, h=r.h, side=side, P=P, pnl=c * win - c * (P + fee(P))))
    return pd.DataFrame(out)

def report(name, R, B_=2000):
    if R.empty: print(f"{name:42s} no trades"); return
    f = R.groupby('film').pnl.sum(); rng = np.random.default_rng(0)
    bs = np.array([f.sample(len(f), replace=True, random_state=int(rng.integers(1e9))).sum() for _ in range(B_)])
    half = R.close.sort_values().iloc[len(R) // 2]
    a, b = R[R.close < half].pnl.sum(), R[R.close >= half].pnl.sum()
    print(f"{name:42s} trades {len(R):5d} films {f.size:3d}  P&L ${R.pnl.sum():8,.0f}  per trade ${R.pnl.mean():6.2f}  "
          f"P(loss) {np.mean(bs <= 0):.2f}  1st half ${a:,.0f} / 2nd half ${b:,.0f}")

print("\n== Simple fee-aware strategies ($100 per trade, one snapshot per market per horizon) ==")
for h in [168, 72, 24, 6]:
    D = S[S.h == h]
    report(f"h={h:3d} longshot fade: buy NO if YES<=10c", strat(D, lambda r: 'no' if r.p <= .10 else None))
    report(f"h={h:3d} favorite: buy YES if YES>=90c", strat(D, lambda r: 'yes' if r.p >= .90 else None))
    report(f"h={h:3d} buy NO if 10-30c", strat(D, lambda r: 'no' if .10 < r.p <= .30 else None))
    report(f"h={h:3d} buy YES if 70-90c", strat(D, lambda r: 'yes' if .70 <= r.p < .90 else None))
S.to_csv('data/snapshots.csv', index=False)
