# -*- coding: utf-8 -*-
"""Download (read-only) the broker ticks for every hour in which a v1 or v2 setup
is valid during the last 12 months. Cached in data/ticks_cache/ (resumable)."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import pandas as pd
from research import engine as E
from research.entry_inside import tick_lab as T
from research.entry_inside.run_inside import load

df = load(); m = E.market(df)
a = (df.index[-1] - pd.DateOffset(months=12)).value
frames = []
for v in ("v1", "v2"):
    S, *_ = T.setups(df, v, m=m)
    S = S[S.end >= a]
    S.to_csv(os.path.join(ROOT, "reports", "entry_inside", f"tick_windows_{v}.csv"), index=False)
    frames.append(S)
    print(v, "setups", len(S), "median window h", round(((S.end - S.start) / 3.6e12).median(), 1), flush=True)
T.fetch_hours(T.needed_hours(*frames))
