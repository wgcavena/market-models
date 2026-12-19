"""Shared helpers: polite HTTP and append-only CSV storage (one file per month)."""
import csv, datetime as dt, json, os, time
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
UA = {"User-Agent": "market-models research collector (contact: repo owner)"}


def now_utc():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def get(url, params=None, tries=3, timeout=30, **kw):
    h = {**UA, **kw.pop("headers", {})}
    for i in range(tries):
        try:
            r = requests.get(url, params=params, headers=h, timeout=timeout, **kw)
            if r.status_code == 429:
                time.sleep(5 * (i + 1)); continue
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))


def append_rows(table, rows, fields):
    """Append dict rows to data/<table>/<YYYY-MM>.csv, writing a header for new files."""
    if not rows:
        return 0
    month = now_utc().strftime("%Y-%m")
    folder = os.path.join(DATA, table)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{month}.csv")
    new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerows(rows)
    return len(rows)


def load_config(name):
    with open(os.path.join(ROOT, "config", name)) as f:
        return json.load(f)


def state(name, default=None, value=None):
    """Tiny key-value state store in data/_state.json (e.g. last trade timestamp)."""
    path = os.path.join(DATA, "_state.json")
    s = json.load(open(path)) if os.path.exists(path) else {}
    if value is None:
        return s.get(name, default)
    s[name] = value
    json.dump(s, open(path, "w"), indent=1, sort_keys=True)
