"""TSA weekly-average forecaster for Kalshi KXTSAW markets.

Settlement (per Kalshi contract terms): mean of TSA daily checkpoint counts,
Monday..Sunday, rounded to an integer. Last trade Sunday 11:59 PM ET.

Information state k = number of days of the target week already published
(k=0: Monday morning, only last Sunday known ... k=6: Sunday after ~9 AM ET,
only Sunday unknown).

Point forecast for each unknown day d:
    s_hat[d] = g * analog(d)
  analog(d): the same day one year earlier, aligned by weekday (364 days),
             except near holidays (see holiday_analog).
  g: growth = sum(last 28 known days) / sum(their analogs).

Uncertainty: walk-forward empirical distribution of past log errors
log(W_true / W_hat) for the same k (and holiday vs normal weeks),
using only weeks that finished before the decision time.
"""
import math
import datetime as dt
import numpy as np
import pandas as pd

DATA = "tsa_daily.csv"


DATA_FLOOR = "2024-01-01"   # William: ignore pre-2024 (COVID-era) data


def load(path=DATA, floor=DATA_FLOOR):
    d = pd.read_csv(path, parse_dates=["date"]).set_index("date")["screened"].astype(float)
    return d[d.index >= floor]


# ---------- holidays ----------
def nth_weekday(year, month, weekday, n):
    """n-th weekday (0=Mon) of month; n=-1 for last."""
    if n > 0:
        first = dt.date(year, month, 1)
        off = (weekday - first.weekday()) % 7
        return first + dt.timedelta(days=off + 7 * (n - 1))
    nxt = dt.date(year + (month == 12), month % 12 + 1, 1)
    last = nxt - dt.timedelta(days=1)
    return last - dt.timedelta(days=(last.weekday() - weekday) % 7)


def moving_anchors(year):
    # holidays tied to a weekday: align by offset from the holiday
    return {
        "thanksgiving": (nth_weekday(year, 11, 3, 4), 8),
        "memorial": (nth_weekday(year, 5, 0, -1), 5),
        "labor": (nth_weekday(year, 9, 0, 1), 5),
        "mlk": (nth_weekday(year, 1, 0, 3), 3),
        "presidents": (nth_weekday(year, 2, 0, 3), 3),
    }


def fixed_window(date):
    """Fixed-date holiday windows where weekday and date both matter."""
    m, day = date.month, date.day
    if (m == 12 and day >= 17) or (m == 1 and day <= 6):
        return "xmas_ny"
    if m == 7 and 1 <= day <= 7:
        return "july4"
    return None


def holiday_analog(date):
    """Return list of analog dates one year earlier (averaged), and holiday flag."""
    date = pd.Timestamp(date).date()
    y = date.year
    for name, (h, win) in moving_anchors(y).items():
        off = (date - h).days
        if abs(off) <= win:
            h0 = moving_anchors(y - 1)[name][0]
            return [h0 + dt.timedelta(days=off)], True
    fw = fixed_window(date)
    if fw == "xmas_ny" and ((date.month == 12 and date.day >= 20) or (date.month == 1 and date.day <= 2)):
        # core Christmas/New Year days follow the calendar date, not the weekday
        try:
            return [date.replace(year=y - 1)], True
        except ValueError:
            return [date - dt.timedelta(days=365)], True
    if fw:
        a1 = date - dt.timedelta(days=364)          # same weekday
        try:
            a2 = date.replace(year=y - 1)            # same calendar date
        except ValueError:
            a2 = date - dt.timedelta(days=365)
        return [a1, a2], True
    return [date - dt.timedelta(days=364)], False


def analog_value(s, date):
    ds, hol = holiday_analog(date)
    vals = [s.get(pd.Timestamp(x), np.nan) for x in ds]
    return float(np.nanmean(vals)), hol


# ---------- point forecast ----------
def week_forecast(s, monday, k, growth_days=28):
    """Forecast the Mon-Sun average for the week starting `monday`, knowing
    the first k days of that week plus everything before it."""
    monday = pd.Timestamp(monday)
    days = [monday + pd.Timedelta(days=i) for i in range(7)]
    first_unknown = monday + pd.Timedelta(days=k)
    # growth: median of daily ratios over the last `growth_days` clean (non-holiday)
    # known days, looking back up to 70 days. Median resists disrupted analog days
    # (e.g. Nov 2025 shutdown flight cuts). Tested 2025-26: beats a plain sum ratio.
    ratios = []
    for i in range(1, 71):
        d = first_unknown - pd.Timedelta(days=i)
        a, hol = analog_value(s, d)
        if hol or d not in s.index or not np.isfinite(a):
            continue
        ratios.append(s[d] / a)
        if len(ratios) >= growth_days:
            break
    g = float(np.median(ratios)) if ratios else 1.0
    # blend in this week's own known days (weight k/(k+7)); tested on 2024-26
    if k > 0:
        wn = wd = 0.0
        for d in days[:k]:
            a, _ = analog_value(s, d)
            wn += s[d]
            wd += a
        if wd:
            wt = k / (k + 7.0)
            g = (1 - wt) * g + wt * (wn / wd)
    total = 0.0
    hol_week = False
    for i, d in enumerate(days):
        a, hol = analog_value(s, d)
        hol_week |= hol
        if i < k:
            total += s[d]
        else:
            total += g * a
    return total / 7.0, g, hol_week


# ---------- walk-forward backtest ----------
def mondays(start, end):
    m = pd.Timestamp(start)
    m -= pd.Timedelta(days=m.weekday())
    while m + pd.Timedelta(days=6) <= pd.Timestamp(end):
        yield m
        m += pd.Timedelta(days=7)


def build_errors(s, start="2023-01-02", end=None):
    end = end or s.index.max()
    rows = []
    for m in mondays(start, end):
        true = s[m:m + pd.Timedelta(days=6)].mean()
        for k in range(7):
            w_hat, g, hol = week_forecast(s, m, k)
            rows.append(dict(monday=m, k=k, w_hat=w_hat, w_true=true, g=g,
                             hol=hol, logerr=math.log(true / w_hat)))
    return pd.DataFrame(rows)


def prob_above(w_hat, strike, past_errs, min_n=20):
    """P(W > strike) from past log errors, Gaussian-kernel smoothed."""
    e = np.asarray(past_errs)
    if len(e) < min_n:
        return np.nan
    sd = np.std(e)
    bw = max(0.25 * sd, 1e-4)
    # P(log W > log strike) = mean over errors of Phi((log w_hat + e - log K)/bw)
    z = (math.log(w_hat) + e - math.log(strike)) / bw
    return float(np.mean(0.5 * (1 + np.vectorize(math.erf)(z / math.sqrt(2)))))


def past_pool(errs, monday, k, hol, lookback_weeks=156):
    """Errors from weeks that ended before this decision, same k and same
    holiday/normal class. Holiday weeks fall back to all holiday weeks."""
    p = errs[(errs.k == k) & (errs.monday + pd.Timedelta(days=7) <= monday)]
    p = p[p.monday >= monday - pd.Timedelta(weeks=lookback_weeks)]
    same = p[p.hol == hol]
    return same.logerr.values if len(same) >= 12 else p.logerr.values
