# -*- coding: utf-8 -*-
"""
Download Dukascopy XAUUSD 1-minute BID and ASK candles (one LZMA file per day)
into data/dukascopy_raw/<side>/<YYYY>/<YYYY-MM-DD>.bi5 (raw, untouched).

    python research/dukascopy/download.py 2015-01-01 2026-01-01

Resumable (existing files are skipped), polite (1 connection, newest year first, retries with
back-off on 503/429). Saturdays are skipped (no trading). ASK only for days 1-7 of each month
(the server throttles hard; the spread is estimated from that sample). URL months are 0-based.
"""
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "data", "dukascopy_raw")
URL = "https://datafeed.dukascopy.com/datafeed/XAUUSD/{y}/{m:02d}/{d:02d}/{side}_candles_min_1.bi5"


def fetch(job):
    day, side = job
    path = os.path.join(RAW, side, str(day.year), f"{day:%Y-%m-%d}.bi5")
    if os.path.exists(path):
        return "skip"
    url = URL.format(y=day.year, m=day.month - 1, d=day.day, side=side)
    for attempt in range(8):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "research-data-client"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read()
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path + ".tmp", "wb") as f:
                f.write(data)
            os.replace(path + ".tmp", path)
            time.sleep(0.2)
            return "ok"
        except urllib.error.HTTPError as e:
            if e.code == 404:                       # no file for that day
                os.makedirs(os.path.dirname(path), exist_ok=True)
                open(path, "wb").close()
                return "404"
            time.sleep(min(60, 2 ** attempt))
        except Exception:
            time.sleep(min(60, 2 ** attempt))
    return "fail"


def main():
    a = date.fromisoformat(sys.argv[1] if len(sys.argv) > 1 else "2015-01-01")
    b = date.fromisoformat(sys.argv[2] if len(sys.argv) > 2 else "2026-01-01")
    jobs = []
    d = a
    while d < b:
        if d.weekday() != 5:
            jobs.append((d, "BID"))
            if d.day <= 7:                     # ASK: first week of each month, for the spread
                jobs.append((d, "ASK"))
        d += timedelta(days=1)
    jobs.sort(key=lambda j: (-j[0].year, j[0]))     # newest year first, each year in order
    print(f"{len(jobs)} files", flush=True)
    counts = {}
    t0 = time.time()
    with ThreadPoolExecutor(1) as ex:
        for k, res in enumerate(ex.map(fetch, jobs), 1):
            counts[res] = counts.get(res, 0) + 1
            if k % 50 == 0 or k == len(jobs):
                print(f"{k}/{len(jobs)} {counts} {(time.time() - t0) / 60:.1f} min", flush=True)
    print("done", counts, flush=True)


if __name__ == "__main__":
    main()
