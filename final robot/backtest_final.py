# -*- coding: utf-8 -*-
"""Backtest of the FINAL robot (strategy F) - the same rules as live_trade_m1.py.

F = v2 analysis on M5 (smc_core.Config defaults) + entry at the first 1-minute
close back outside the order block + break-even at 1.5R with the stop moved to
the exact entry price. NY session, real costs (spread 0.30, slippage 0.05,
5 USD/lot), 1 % risk compounded.

Monthly loss stop (same rule as live_trade_m1.py): once a calendar month's
closed trades have lost 7 % of the balance at the start of that month, no new
trade is opened until the next month. --no-month-stop turns it off (the
expected numbers below are without it).

Periods:
  last12   broker candles (data/XAUUSD_M5_to_2026-11-25b.csv) + real broker
           ticks (data/ticks_cache)                  -> expected 203 trades, +75.3 R
  2024     Dukascopy 1-minute candles (4 price points per minute) -> 258, -40.5 R
  2025     Dukascopy                                             -> 235, -20.1 R

    python backtest_final.py                 # last 12 months
    python backtest_final.py last12 2024 2025
    python backtest_final.py last12 --no-month-stop
Output: reports/backtest_<period>[_no_month_stop]_trades.csv and a monthly table.
"""
from __future__ import annotations

import os
import sys
from dataclasses import replace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from research import engine as E  # noqa: E402
from research.entry.entry_lab import VERSIONS, Liq  # noqa: E402
from research.entry_inside import m1_confirm as M1  # noqa: E402
from research.entry_inside import tick_lab as T  # noqa: E402
from research.entry_inside.run_inside import load as load_broker  # noqa: E402
from research.ob_rules.run_ob_rules import stats  # noqa: E402
from research.v2 import params_from_config  # noqa: E402

DATA, OUT = os.path.join(HERE, "data"), os.path.join(HERE, "reports")
# the final setup = live_trade_m1.py defaults: break-even at 1.5R, stop to the exact entry
CFG = replace(VERSIONS["v2"], be_trigger_r=1.5, be_cost_pips=0.0)
MONTH_STOP_PCT = 7.0          # monthly loss stop, % of the month-start balance
RISK_PCT = 1.0


def read(path, cols=("open", "high", "low", "close", "spread_px")):
    df = pd.read_csv(path)
    df["time"] = pd.to_datetime(df.time, utc=True)
    df = df.set_index("time").sort_index()
    return df[~df.index.duplicated(keep="last")][list(cols)]


def use_pseudo_ticks(m1):
    """Dukascopy has 1-minute candles, not ticks: open, low, high, close (up candle)
    or open, high, low, close (down candle) at +0/15/30/59 s; ask = bid + spread.
    Checked against real ticks: same 60 trades, same +20.0 R."""
    t0 = m1.index.asi8
    o, h, l, c = (m1[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    up = c >= o
    p1, p2 = np.where(up, l, h), np.where(up, h, l)
    tt = (t0[:, None] + np.array([0, 15, 30, 59], np.int64)[None, :] * 10**9).ravel()
    bid = np.stack([o, p1, p2, c], 1).ravel()
    ask = bid + np.repeat(m1.spread_px.to_numpy(float), 4)

    def ticks_between(a_ns, b_ns):
        i, j = np.searchsorted(tt, a_ns), np.searchsorted(tt, b_ns)
        return tt[i:j], bid[i:j], ask[i:j]
    T.ticks_between = ticks_between


def run(df, start, month_stop=MONTH_STOP_PCT):
    """All analysis on M5; entry on the first 1-minute close back outside the OB."""
    m = E.market(df)
    p = params_from_config(CFG, **E.COSTS["real"])
    c = E.candidates_fast(df, CFG)
    ok = E.eligible(c, m, replace(p, confirm="none")) & (m.time[c.i.to_numpy()] >= start - pd.Timedelta(days=3))
    liq = Liq(df, CFG)
    trig = {}
    for r in c[ok].itertuples(index=True):
        res, _ = M1.m1_trigger(r, m, liq.armed_liquidity(r))
        if res is not None:
            trig[r.Index] = res
    sig = E.select(c.assign(cix=c.index), ok & np.array([ix in trig for ix in c.index]))
    return M1.simulate(sig, E.quality(sig, m, p), trig, m, p,
                       month_stop_pct=month_stop, risk_pct=RISK_PCT)


def period(name):
    if name == "last12":
        br = load_broker()
        b = br.index[-1] + pd.Timedelta(minutes=5)
        a = br.index[-1] - pd.DateOffset(months=12)
        return br[br.index >= a - pd.Timedelta(days=20)], a, b
    y = int(name)
    du = read(os.path.join(DATA, "XAUUSD_M5_dukascopy.csv"))
    use_pseudo_ticks(read(os.path.join(DATA, "XAUUSD_M1_dukascopy.csv")))
    a, b = pd.Timestamp(f"{y}-01-01", tz="UTC"), pd.Timestamp(f"{y + 1}-01-01", tz="UTC")
    return du[(du.index >= a - pd.Timedelta(days=20)) & (du.index < b)].assign(spread_px=0.30), a, b


def main(names, month_stop=MONTH_STOP_PCT):
    os.makedirs(OUT, exist_ok=True)
    pd.set_option("display.width", 200)
    real_ticks = T.ticks_between
    for name in names:
        T.ticks_between = real_ticks
        df, a, b = period(name)
        t = run(df, a, month_stop)
        t = t[(t.entry_time >= a) & (t.entry_time < b)]
        tag = "" if month_stop else "_no_month_stop"
        t.to_csv(os.path.join(OUT, f"backtest_{name}{tag}_trades.csv"), index=False)
        s = stats(t)
        rule = f"monthly stop -{month_stop:g}%" if month_stop else "no monthly stop"
        print(f"\n=== F, {name}: {a:%Y-%m-%d} .. {b:%Y-%m-%d} ({rule})")
        print("  " + " | ".join(f"{k} {v}" for k, v in s.items()))
        mon = t.groupby(t.entry_time.dt.strftime("%Y-%m")).r.agg(trades="size", R="sum")
        mon["return %"] = t.groupby(t.entry_time.dt.strftime("%Y-%m")).r.apply(
            lambda r: (np.prod(1 + 0.01 * r.to_numpy()) - 1) * 100)
        print(mon.round(1).to_string())


if __name__ == "__main__":
    args = sys.argv[1:]
    off = "--no-month-stop" in args
    main([x for x in args if x != "--no-month-stop"] or ["last12"], None if off else MONTH_STOP_PCT)
