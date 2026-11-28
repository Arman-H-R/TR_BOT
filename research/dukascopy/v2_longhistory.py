# -*- coding: utf-8 -*-
"""
v2 (shipped rules, smc_core.Config() unchanged) on Dukascopy XAUUSD M5, 2015-2025.

The v2 rules were designed on broker data 2025-06 .. 2026-11, so 2015-01 ..
2025-06 is data the strategy has never seen: a true out-of-sample test across
many market regimes. Nothing is optimised here.

Costs, two variants:
  fixed : spread 0.30 + slippage 0.05 + 5 USD/lot   (same as all research)
  actual: Dukascopy's per-candle bid/ask spread + slippage 0.05 + 5 USD/lot
Engine: research/engine.py (verified 1:1 with backtest.run), plus one full
backtest.run pass (spread 0.30 only) as a cross-check.

    python research/dukascopy/v2_longhistory.py [--no-ref]
"""
from __future__ import annotations

import os
import sys
from dataclasses import replace

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import smc_core as core  # noqa: E402
from research import engine as E, metrics as M  # noqa: E402
from research.v2 import params_from_config  # noqa: E402

OUT = os.path.join(ROOT, "reports", "dukascopy")
os.makedirs(OUT, exist_ok=True)
RISK = 1.0
PERIODS = {"2015-2019": ("2015-01-01", "2020-01-01"), "2020-2022": ("2020-01-01", "2023-01-01"),
           "2023-2025H1": ("2023-01-01", "2025-07-01"),
           "unseen 2015-2025H1": ("2015-01-01", "2025-07-01"),
           "overlap 2025H2": ("2025-07-01", "2026-01-01"), "all 2015-2025": ("2015-01-01", "2026-01-01")}


def load():
    df = pd.read_csv(os.path.join(ROOT, "data", "XAUUSD_M5_dukascopy.csv"))
    df["time"] = pd.to_datetime(df.time, utc=True)
    return df.set_index("time").sort_index()[["open", "high", "low", "close", "spread_px"]]


def cut(t, a, b):
    return t[(t.entry_time >= pd.Timestamp(a, tz="UTC")) & (t.entry_time < pd.Timestamp(b, tz="UTC"))]


def summary(t, weeks, risk=RISK):
    s = M.stats(t, risk, weeks=weeks)
    r = t.r.to_numpy(float)
    return dict(trades=s["trades"], per_week=round(s["per_week"], 2), buy=s["buys"], sell=s["sells"],
                win=round(s.get("win", 0), 1), total_R=round(s.get("total_r", 0), 1),
                exp_R=round(s.get("avg_r", 0), 3), pf=round(min(s.get("pf", 0), 99), 2),
                ret_pct=round(s.get("ret", 0), 1), max_dd_pct=round(s.get("dd_pct", 0), 1),
                max_dd_R=round(s.get("dd_r", 0), 1), losing_streak=s.get("max_losses", 0),
                tp=s.get("tp", 0), sl=s.get("sl", 0), be=s.get("be", 0), other=s.get("other", 0),
                pos_months=f"{s.get('pos_months', 0)}/{s.get('months', 0)}",
                t_stat=round(s.get("t_stat", 0), 2), sharpe=round(s.get("sharpe", 0), 2))


def monthly(t, risk=RISK):
    rows, bal = [], 100.0
    for mth, g in t.groupby(t.entry_time.dt.strftime("%Y-%m")):
        start = bal
        eq = start * np.cumprod(1 + risk / 100 * g.r.to_numpy())
        peak = np.maximum.accumulate(np.r_[start, eq])[1:]
        bal = float(eq[-1])
        gains, losses = g.r[g.r > 0].sum(), -g.r[g.r < 0].sum()
        rows.append({"month": mth, "profit %": round((bal / start - 1) * 100, 2), "trades": len(g),
                     "buy": int((g.d > 0).sum()), "sell": int((g.d < 0).sum()),
                     "trades/week": round(len(g) / 4.35, 1), "TP": int((g.outcome == "TP").sum()),
                     "SL": int((g.outcome == "SL").sum()), "BE": int((g.outcome == "BE").sum()),
                     "other": int((~g.outcome.isin(["TP", "SL", "BE"])).sum()),
                     "win %": round((g.r > 0).mean() * 100, 1), "R": round(g.r.sum(), 1),
                     "PF": round(gains / losses, 2) if losses else None,
                     "max DD %": round(((peak - eq) / peak).max() * 100, 1)})
    return pd.DataFrame(rows)


def regimes(df):
    """Per year: gold's return, average daily range, trend strength (|return| / range)."""
    d = df.close.resample("1D").last().dropna()
    rng = (df.high.resample("1D").max() - df.low.resample("1D").min()).dropna()
    rows = []
    for y in range(2015, 2026):
        dd = d[str(y)]
        if len(dd) < 50:
            continue
        ret = (dd.iloc[-1] / dd.iloc[0] - 1) * 100
        rr = rng[str(y)]
        eff = abs(dd.iloc[-1] - dd.iloc[0]) / dd.diff().abs().sum()
        rows.append(dict(year=y, gold_return_pct=round(ret, 1), avg_price=round(dd.mean(), 0),
                         avg_daily_range=round(rr.mean(), 2), daily_range_pct=round((rr / dd).mean() * 100, 2),
                         trend_efficiency=round(eff, 3),
                         regime=("trend up" if ret > 10 and eff > 0.08 else "trend down" if ret < -10
                                 else "range / mixed")))
    return pd.DataFrame(rows)


def main():
    ref = "--no-ref" not in sys.argv
    df = load()
    print("candles", len(df), df.index[0], "..", df.index[-1], flush=True)
    cfg = core.Config()                                     # v2, unchanged
    c = E.candidates_fast(df[["open", "high", "low", "close"]].assign(spread_px=df.spread_px), cfg)
    print("candidates", len(c), flush=True)
    res = {}
    for name, spread in (("fixed", None), ("actual", "dukascopy")):
        d2 = df.copy()
        if spread is None:
            d2["spread_px"] = 0.30
        m = E.market(d2)
        p = params_from_config(cfg, **E.COSTS["real"])
        res[name] = E.run(c, m, p)
        print(name, "trades", len(res[name]), "R", round(res[name].r.sum(), 1), flush=True)
    rows = []
    for name, t in res.items():
        for pname, (a, b) in PERIODS.items():
            tt = cut(t, a, b)
            weeks = (pd.Timestamp(b) - pd.Timestamp(a)).days / 7
            rows.append(dict(costs=name, period=pname, **summary(tt, weeks)))
            if pname == "all 2015-2025":
                rows.append(dict(costs=name + " @0.5%", period=pname, **summary(tt, weeks, 0.5)))
    per = pd.DataFrame(rows)
    yrs = []
    for name, t in res.items():
        for y in range(2015, 2026):
            tt = cut(t, f"{y}-01-01", f"{y + 1}-01-01")
            yrs.append(dict(costs=name, year=y, **summary(tt, 52.18)))
    yrs = pd.DataFrame(yrs)
    reg = regimes(df)
    t = cut(res["fixed"], "2015-01-01", "2026-01-01")
    mon = monthly(t)
    mon_a = monthly(cut(res["actual"], "2015-01-01", "2026-01-01"))
    mc = []
    for test, blk in (("shuffle", 0), ("bootstrap", 1), ("block20", 20)):
        rng = np.random.default_rng(3)
        r = t.r.to_numpy()
        n = len(r)
        rets, dds, streak = [], [], []
        for _ in range(3000):
            if test == "shuffle":
                s = rng.permutation(r)
            elif blk == 1:
                s = r[rng.integers(0, n, n)]
            else:
                st = rng.integers(0, n - blk, n // blk + 1)
                s = np.concatenate([r[x:x + blk] for x in st])[:n]
            eq = np.cumprod(1 + RISK / 100 * s)
            pk = np.maximum.accumulate(np.r_[1.0, eq])[1:]
            rets.append((eq[-1] - 1) * 100)
            dds.append(((pk - eq) / pk).max() * 100)
            streak.append(M.max_streak(s < 0))
        rets, dds = np.array(rets), np.array(dds)
        mc.append(dict(test=test, trades=n, ret_p5=np.percentile(rets, 5), ret_p50=np.percentile(rets, 50),
                       p_loss=(rets < 0).mean() * 100, dd_p50=np.percentile(dds, 50),
                       dd_p95=np.percentile(dds, 95), dd_p99=np.percentile(dds, 99),
                       streak_p50=np.percentile(streak, 50), streak_p95=np.percentile(streak, 95)))
    mc = pd.DataFrame(mc).round(1)
    # yearly rolling: share of 12-month windows that made money
    mr = t.groupby(t.entry_time.dt.to_period("M")).r.sum()
    roll = mr.rolling(12).sum().dropna()
    roll_share = float((roll > 0).mean() * 100)
    # overlap check: Dukascopy vs broker candles and v2 trades, 2025-06-23 .. 2025-12-31
    br = E.load("M5")
    j = df.index.intersection(br.index)
    j = j[j < pd.Timestamp("2026-01-01", tz="UTC")]
    diff = (df.loc[j, "close"] - br.loc[j, "close"]).abs()
    cb = E.candidates_fast(br, cfg)
    tb = E.run(cb, E.market(br), params_from_config(cfg, **E.COSTS["real"]))
    a, b = "2025-07-01", "2026-01-01"
    tb2, td2 = cut(tb, a, b), cut(res["fixed"], a, b)
    same = len(set(tb2.entry_time.dt.floor("5min")) & set(td2.entry_time.dt.floor("5min")))
    overlap = dict(candles_overlap=len(j), median_abs_close_diff=round(float(diff.median()), 3),
                   p95_abs_close_diff=round(float(diff.quantile(0.95)), 3),
                   broker_trades=len(tb2), broker_R=round(tb2.r.sum(), 1),
                   dukascopy_trades=len(td2), dukascopy_R=round(td2.r.sum(), 1),
                   same_entry_candle=same)
    refrow = {}
    if ref:
        import backtest
        rr, _, _ = backtest.run(df[["open", "high", "low", "close"]], cfg, 0.30, balance=10000.0,
                                spec=dict(stops_level=5, point=0.01))
        rt = pd.DataFrame([x.__dict__ for x in rr])
        base = E.run(c, E.market(df.assign(spread_px=0.30)), params_from_config(cfg, **E.COSTS["base"]))
        refrow = dict(backtest_run_trades=len(rt), backtest_run_R=round(rt.r.sum(), 1),
                      engine_spread_only_trades=len(base), engine_spread_only_R=round(base.r.sum(), 1))
    for name, x in (("periods", per), ("years", yrs), ("regimes", reg), ("monthly_fixed", mon),
                    ("monthly_actual_spread", mon_a), ("montecarlo", mc)):
        x.to_csv(os.path.join(OUT, f"v2_{name}.csv"), index=False)
    pd.Series({**overlap, **refrow, "rolling_12m_positive_pct": round(roll_share, 1),
               "median_dukascopy_spread": round(float(df.spread_px.median()), 3)}).to_csv(
        os.path.join(OUT, "v2_checks.csv"))
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 300)
    print(per.to_string(index=False)); print(yrs.to_string(index=False)); print(reg.to_string(index=False))
    print(mc.to_string(index=False)); print(overlap, refrow, "rolling 12m positive %", round(roll_share, 1))


if __name__ == "__main__":
    main()
