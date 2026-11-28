# -*- coding: utf-8 -*-
"""Replay broker M5 + M1 candles through live_trade_m1.provisional_signal (the
function the demo bot uses) and compare the entry moments with the backtest of
the same rule (research/entry_inside/m1_confirm.py)."""
import os, sys, types
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.modules.setdefault("MetaTrader5", types.ModuleType("MetaTrader5"))
import pandas as pd
import smc_core as core
import live_trade_m1 as LM
m5 = pd.read_csv(os.path.join(ROOT, "data/XAUUSD_M5_to_2026-11-25b.csv")); m5["time"] = pd.to_datetime(m5.time, utc=True)
m5 = m5.set_index("time")[["open", "high", "low", "close"]]
m1 = pd.read_csv(os.path.join(ROOT, "data/XAUUSD_M1.csv")); m1["time"] = pd.to_datetime(m1.time, utc=True)
m1 = m1.set_index("time")[["open", "high", "low", "close"]]
A, B = pd.Timestamp("2026-08-12", tz="UTC"), pd.Timestamp("2026-11-18", tz="UTC")
cfg = core.Config(); need = max(cfg.required_bars(), 200)
allb = core.Bars.from_dataframe(m5)
i0, i1 = int(allb.time.searchsorted(A)), int(allb.time.searchsorted(B))
tr = core.SetupTracker(cfg); tr.prime(allb.window(i0 - need, i0))
for i in range(i0 - need // 2, i0):
    tr.update(allb.window(i - need + 1, i + 1))
groups = {k: v for k, v in m1.groupby(m1.index.floor("5min"))}
trig = []
for i in range(i0, i1):
    t = pd.Timestamp(allb.time[i]); closed = allb.window(i - 2 * need, i)
    mm = groups.get(t); got = False
    if mm is not None and core.in_session(t, cfg):
        for k in range(1, min(5, len(mm))):
            s = LM.provisional_signal(tr, closed, need, mm.iloc[:k], cfg)
            if s is not None:
                trig.append((t + pd.Timedelta(minutes=k), s.direction, "M1")); got = True; break
    s = tr.update(allb.window(i - need + 1, i + 1))
    if s is not None and not got:
        trig.append((t + pd.Timedelta(minutes=5), s.direction, "M5"))
T = pd.DataFrame(trig, columns=["time", "d", "how"])
bt = pd.read_csv(os.path.join(ROOT, "reports/entry_inside/trades_v2_m1_confirm.csv"))
bt["entry_time"] = pd.to_datetime(bt.entry_time, utc=True)
bt = bt[(bt.entry_time >= A) & (bt.entry_time < B)]
keys = set(zip(T.time, T.d))
hit = [(r.entry_time, r.d) in keys for r in bt.itertuples()]
print("live-function triggers:", len(T), T.how.value_counts().to_dict())
print(f"backtest trades in window: {len(bt)} | same minute and side: {sum(hit)}")
print(bt[[not h for h in hit]][["entry_time", "d", "entry"]].to_string(index=False))
