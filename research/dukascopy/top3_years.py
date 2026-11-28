# -*- coding: utf-8 -*-
"""The 3 strategies of research/TOP3_STRATEGIES.md on Dukascopy XAUUSD, per year.

  A  v2 + 1-minute first-close entry          (live_trade_m1.py)
  B  v2 + FVG at the OB + 1-minute entry       (live_trade_fvg_m1.py)
  C  v2, M5-close entry                        (live_trade.py)

NY session, real costs (spread 0.30 on M5, slippage 0.05, 5 USD/lot), 1 % risk
compounded - exactly as the broker-data results. The rules were built on
broker data from 2025-06, so 2024 and 2025-H1 are data they have never seen.

Dukascopy has 1-minute candles, not ticks. The 1-minute entry (research/
entry_inside/m1_confirm.py, unchanged) is fed 4 price points per minute:
open, low, high, close for an up candle, open, high, low, close for a down
candle (at +0/15/30/59 s); ask = bid + that minute's Dukascopy spread.
Checks:
  method  broker M5 + broker M1 candles (same pseudo ticks) vs the real-tick
          result for A, 2026-08-10 .. 2026-11-18
  data    C on Dukascopy vs C on broker data, 2025-07 .. 2025-12

    python research/dukascopy/top3_years.py 2025 [2024 ...]
"""
from __future__ import annotations

import os
import sys
from dataclasses import replace

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from research import engine as E  # noqa: E402
from research.entry.entry_lab import VERSIONS, Liq  # noqa: E402
from research.entry_inside import m1_confirm as M1  # noqa: E402
from research.entry_inside import tick_lab as T  # noqa: E402
from research.entry_inside.run_inside import load as load_broker  # noqa: E402
from research.ob_rules.run_ob_rules import stats  # noqa: E402
from research.v2 import params_from_config  # noqa: E402

OUT = os.path.join(ROOT, "reports", "dukascopy")
os.makedirs(OUT, exist_ok=True)
V2 = VERSIONS["v2"]
STRATS = {"F final: A + BE 1.5R to entry": (V2, True, dict(be_r=1.5, be_cost_pips=0.0)),
          "A v2 + 1m entry": (V2, True), "B v2 + FVG + 1m entry": (replace(V2, ob_require_fvg=True), True),
          "C v2 (M5 close)": (V2, False)}


def read(path, cols=("open", "high", "low", "close", "spread_px")):
    df = pd.read_csv(path)
    df["time"] = pd.to_datetime(df.time, utc=True)
    df = df.set_index("time").sort_index()
    return df[~df.index.duplicated(keep="last")][list(cols)]


def use_pseudo_ticks(m1: pd.DataFrame):
    """Route tick_lab.ticks_between to 4 points per M1 candle."""
    t0 = m1.index.asi8
    o, h, l, c = (m1[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    sp = m1.spread_px.to_numpy(float)
    up = c >= o
    p1, p2 = np.where(up, l, h), np.where(up, h, l)
    off = np.array([0, 15, 30, 59], np.int64) * 10**9
    tt = (t0[:, None] + off[None, :]).ravel()
    bid = np.stack([o, p1, p2, c], 1).ravel()
    ask = bid + np.repeat(sp, 4)

    def ticks_between(a_ns, b_ns):
        i, j = np.searchsorted(tt, a_ns), np.searchsorted(tt, b_ns)
        return tt[i:j], bid[i:j], ask[i:j]
    T.ticks_between = ticks_between


def run(df, cfg, m1_entry, start, extra=None):
    m = E.market(df)
    p = replace(params_from_config(cfg, **E.COSTS["real"]), **(extra or {}))
    c = E.candidates_fast(df, cfg)
    if not m1_entry:
        return E.run(c, m, p)
    ok = E.eligible(c, m, replace(p, confirm="none")) & (m.time[c.i.to_numpy()] >= start - pd.Timedelta(days=3))
    liq = Liq(df, cfg)
    trig = {}
    for r in c[ok].itertuples(index=True):
        res, _ = M1.m1_trigger(r, m, liq.armed_liquidity(r))
        if res is not None:
            trig[r.Index] = res
    m1ok = np.array([ix in trig for ix in c.index])
    sig = E.select(c.assign(cix=c.index), ok & m1ok)
    q = E.quality(sig, m, p)
    return M1.simulate(sig, q, trig, m, p)


def outcome_counts(t):
    col = next((k for k in ("outcome", "exit_reason", "why", "reason") if k in t), None)
    return t[col].value_counts().to_dict() if col else {}


def summarise(name, t, label):
    s = stats(t) if len(t) else dict(trades=0)
    oc = outcome_counts(t)
    return dict(period=label, strategy=name, **s, buys=int((t.d > 0).sum()) if len(t) else 0,
                sells=int((t.d < 0).sum()) if len(t) else 0, TP=oc.get("TP", 0), SL=oc.get("SL", 0),
                BE=oc.get("BE", 0), per_week=round(len(t) / 52.14, 1))


def checks():
    rows = []
    # method: broker candles, pseudo ticks from broker M1 vs the real-tick result
    br = load_broker()
    bm1 = read(os.path.join(ROOT, "data", "XAUUSD_M1.csv"), ("open", "high", "low", "close", "spread"))
    bm1["spread_px"] = bm1.spread / 100.0
    a, b = pd.Timestamp("2026-08-10", tz="UTC"), pd.Timestamp("2026-11-18", tz="UTC")
    real = pd.read_csv(os.path.join(ROOT, "reports", "strategy_audit",
                                    "m1sess_trades_M1_first_close_NY__v2_now__v2_as_is.csv"),
                       parse_dates=["entry_time"])
    real = real[(real.entry_time >= a) & (real.entry_time < b)]
    tick_fn = T.ticks_between
    use_pseudo_ticks(bm1)
    ps = run(br, V2, True, a - pd.Timedelta(days=30))
    T.ticks_between = tick_fn
    ps = ps[(ps.entry_time >= a) & (ps.entry_time < b)]
    same = len(set(ps.entry_time.dt.floor("5min")) & set(real.entry_time.dt.floor("5min")))
    rows.append(f"method A {a:%Y-%m-%d}..{b:%Y-%m-%d}: real ticks {len(real)} trades {real.r.sum():+.1f} R | "
                f"M1-candle points {len(ps)} trades {ps.r.sum():+.1f} R | same M5 candle {same}")
    # data: C on Dukascopy vs broker, 2025-07..12
    du = read(os.path.join(ROOT, "data", "XAUUSD_M5_dukascopy.csv"))
    du = du[du.index >= "2025-01-01"].assign(spread_px=0.30)
    a, b = pd.Timestamp("2025-07-07", tz="UTC"), pd.Timestamp("2026-01-01", tz="UTC")
    tb = run(br[br.index < b], V2, False, a)
    td = run(du, V2, False, a)
    tb, td = (x[(x.entry_time >= a) & (x.entry_time < b)] for x in (tb, td))
    same = len(set(tb.entry_time) & set(td.entry_time))
    rows.append(f"data C {a:%Y-%m-%d}..2025-12-31: broker {len(tb)} trades {tb.r.sum():+.1f} R | "
                f"Dukascopy {len(td)} trades {td.r.sum():+.1f} R | same entry candle {same}")
    return rows


def main(years):
    du = read(os.path.join(ROOT, "data", "XAUUSD_M5_dukascopy.csv"))
    m1 = read(os.path.join(ROOT, "data", "XAUUSD_M1_dukascopy.csv"))
    use_pseudo_ticks(m1)
    rows, monthly = [], []
    for y in years:
        a, b = pd.Timestamp(f"{y}-01-01", tz="UTC"), pd.Timestamp(f"{y + 1}-01-01", tz="UTC")
        df = du[(du.index >= a - pd.Timedelta(days=20)) & (du.index < b)].assign(spread_px=0.30)
        last = df.index[-1]
        for name, (cfg, m1e, *ex) in STRATS.items():
            t = run(df, cfg, m1e, a, ex[0] if ex else None)
            t = t[(t.entry_time >= a) & (t.entry_time < b)]
            t.to_csv(os.path.join(OUT, f"top3_{y}_{name.split()[0]}.csv"), index=False)
            rows.append(summarise(name, t, f"{y}" + ("" if last >= b - pd.Timedelta(days=3)
                                                     else f" (to {last:%Y-%m-%d})")))
            for mo, g in t.groupby(t.entry_time.dt.strftime("%Y-%m")):
                monthly.append(dict(strategy=name, month=mo, trades=len(g), R=round(g.r.sum(), 1),
                                    ret_pct=round((np.prod(1 + 0.01 * g.r.to_numpy()) - 1) * 100, 1)))
            print(y, name, len(t), round(t.r.sum(), 1), flush=True)
    res = pd.DataFrame(rows)
    mon = pd.DataFrame(monthly)
    tag = "_".join(str(y) for y in years)
    res.to_csv(os.path.join(OUT, f"top3_years_{tag}.csv"), index=False)
    mon.to_csv(os.path.join(OUT, f"top3_monthly_{tag}.csv"), index=False)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 200)
    print(res.to_string(index=False))
    print(mon.pivot_table(index="month", columns="strategy", values=["R", "ret_pct"], aggfunc="first").to_string())


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--check"]
    if "--check" in sys.argv:
        for line in checks():
            print(line, flush=True)
    if args:
        main([int(a) for a in args])
