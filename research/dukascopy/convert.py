# -*- coding: utf-8 -*-
"""
Raw Dukascopy day files -> data/XAUUSD_M5_dukascopy.csv (and _M1_).

Day file = LZMA, 24-byte big-endian records: seconds from 00:00 UTC, open,
close, low, high (int32, price x 1000), volume (float32). Dukascopy writes a
flat zero-volume candle for every minute without trading; those are dropped.
Candles are BID (like MT5); spread = ASK close - BID close of the same minute.
Columns match the broker export: time, open, high, low, close, tick_volume,
spread (points of 0.01), plus spread_px (price units).

    python -I research/dukascopy/convert.py
"""
import glob
import lzma
import os
import struct
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "data", "dukascopy_raw")


def read_day(path):
    data = open(path, "rb").read()
    if not data:
        return None
    raw = lzma.decompress(data)
    a = np.frombuffer(raw, dtype=">i4").reshape(-1, 6)
    secs = a[:, 0].astype(np.int64)
    o, c, l, h = (a[:, k].astype(float) / 1000.0 for k in (1, 2, 3, 4))
    vol = np.frombuffer(raw, dtype=">f4").reshape(-1, 6)[:, 5].astype(float)
    day = pd.Timestamp(os.path.basename(path)[:10], tz="UTC")
    t = day + pd.to_timedelta(secs, unit="s")
    df = pd.DataFrame(dict(open=o, high=h, low=l, close=c, vol=vol), index=t)
    return df[df.vol > 0]


def load_side(side):
    parts = []
    for p in sorted(glob.glob(os.path.join(RAW, side, "*", "*.bi5"))):
        d = read_day(p)
        if d is not None and len(d):
            parts.append(d)
    return pd.concat(parts).sort_index()


def main():
    bid = load_side("BID")
    ask = load_side("ASK")
    m1 = bid.copy()
    sp = (ask.close.reindex(bid.index) - bid.close).clip(lower=0)
    # ASK exists for the first week of each month: use that month's median spread
    # per UTC hour for the other days
    key = [bid.index.strftime("%Y-%m"), bid.index.hour]
    med = sp.groupby(key).transform("median")
    m1["spread_px"] = sp.fillna(med).fillna(sp.median())
    print("M1 candles", len(m1), m1.index[0], "..", m1.index[-1],
          "| median spread", round(float(m1.spread_px.median()), 3), flush=True)
    g = m1.resample("5min", label="left", closed="left")
    m5 = pd.DataFrame({"open": g.open.first(), "high": g.high.max(), "low": g.low.min(),
                       "close": g.close.last(), "tick_volume": g.vol.sum(),
                       "spread_px": g.spread_px.median()}).dropna(subset=["open"])
    for name, df in (("M5", m5), ("M1", m1.rename(columns={"vol": "tick_volume"}))):
        out = df[["open", "high", "low", "close", "tick_volume", "spread_px"]].copy()
        out["spread"] = (out.spread_px * 100).round().astype(int)
        out["real_volume"] = 0
        out.index.name = "time"
        path = os.path.join(ROOT, "data", f"XAUUSD_{name}_dukascopy.csv")
        out[["open", "high", "low", "close", "tick_volume", "spread", "real_volume", "spread_px"]].to_csv(path)
        print("wrote", path, len(out), flush=True)


if __name__ == "__main__":
    sys.exit(main())
