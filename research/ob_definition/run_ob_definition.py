# -*- coding: utf-8 -*-
"""Backtest the strict OB definition vs the current one, v1 and v2, newest broker
data. Entry, exits, risk, sessions, liquidity rule, quality: each version's own
(research/engine.py). Also: a look-ahead test (OBs found on truncated data must
equal those found on the full data) and how often today's OB is not the origin."""
import os
import sys
from dataclasses import replace

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from research import engine as E  # noqa: E402
from research.v2 import params_from_config  # noqa: E402
from research.entry.entry_lab import VERSIONS  # noqa: E402
from research.entry_inside.run_inside import load  # noqa: E402
from research.ob_definition import ob_lab as OB  # noqa: E402
from research.ob_rules.run_ob_rules import stats  # noqa: E402

OUT = os.path.join(ROOT, "reports", "ob_definition")
os.makedirs(OUT, exist_ok=True)


def run(df, m, v, mode, first=False, pre_ob=False):
    cfg = VERSIONS[v]
    if pre_ob:
        cfg = replace(cfg, lq_allow_pre_ob=True)
    st = {}
    if mode == "current":
        c = E.candidates_fast(df, cfg)
    else:
        with OB.strict_ob(mode, df, st):
            c = E.candidates_fast(df, cfg)
    p = params_from_config(cfg, **E.COSTS["real"])
    ok = E.eligible(c, m, p)
    if first:
        ok &= c.touch_n.to_numpy() == 1
    sig = E.select(c, ok)
    t = E.simulate(sig, m, p, E.quality(sig, m, p) if len(sig) else np.zeros(0, int))
    return t, c, st


def lookahead_check(df):
    """OBs registered before the cut must be identical with and without the
    candles after the cut."""
    cut = len(df) - 6000
    cfg = VERSIONS["v2"]
    with OB.strict_ob("strict", df):
        full = E.candidates_fast(df, cfg)
    with OB.strict_ob("strict", df.iloc[:cut]):
        part = E.candidates_fast(df.iloc[:cut], cfg)
    keyc = ["i", "d", "ob_time", "ob_top", "ob_bottom"]
    a = full[full.i < cut - 300][keyc].reset_index(drop=True)
    b = part[part.i < cut - 300][keyc].reset_index(drop=True)
    return len(a), bool(a.equals(b))


def main():
    df = load()
    m = E.market(df)
    end = df.index[-1]
    last12 = end - pd.DateOffset(months=12)
    periods = {"last 12 months": (last12, end + pd.Timedelta(minutes=5)),
               "earlier Jul-Nov 2025": (pd.Timestamp("2025-07-01", tz="UTC"), last12),
               "all data": (pd.Timestamp("2025-07-01", tz="UTC"), end + pd.Timedelta(minutes=5))}
    n, same = lookahead_check(df)
    print(f"look-ahead check: {n} candidates before the cut, identical with/without future candles: {same}", flush=True)
    variants = [("current OB (bot today)", "current", False, False),
                ("origin OB", "origin", False, False),
                ("origin + FVG", "origin_fvg", False, False),
                ("STRICT OB (origin + displacement + FVG)", "strict", False, False),
                ("STRICT OB + first touch", "strict", True, False),
                ("STRICT OB + pre-OB sweep allowed", "strict", False, True)]
    rows, funnel, monthly = [], [], []
    for v in ("v1", "v2"):
        for name, mode, first, pre in variants:
            t, c, st = run(df, m, v, mode, first, pre)
            t.to_csv(os.path.join(OUT, f"trades_{v}_{mode}{'_first' if first else ''}{'_preob' if pre else ''}.csv"), index=False)
            for pn, (a, b) in periods.items():
                tt = t[(t.entry_time >= a) & (t.entry_time < b)]
                rows.append(dict(version=v, ob_definition=name, period=pn, **stats(tt)))
            if st:
                funnel.append(dict(version=v, ob_definition=name, **st))
            tt = t[t.entry_time >= last12]
            for mo, g in tt.groupby(tt.entry_time.dt.strftime("%Y-%m")):
                monthly.append(dict(version=v, ob_definition=name, month=mo, trades=len(g), R=round(g.r.sum(), 1)))
            print(v, name, "done", flush=True)
    res = pd.DataFrame(rows)
    res.to_csv(os.path.join(OUT, "results.csv"), index=False)
    pd.DataFrame(funnel).to_csv(os.path.join(OUT, "funnel.csv"), index=False)
    pd.DataFrame(monthly).to_csv(os.path.join(OUT, "monthly.csv"), index=False)
    # how often is today's OB NOT at the origin of the leg?
    import smc_core as core
    bars = core.Bars.from_dataframe(df[["open", "high", "low", "close"]])
    atr = OB.atr14(bars)
    t, c, _ = run(df, m, "v2", "current")
    oi = np.searchsorted(m.time.asi8, c.ob_time.to_numpy().astype(np.int64))
    bi = (c.i - c.age).to_numpy()
    d = c.d.to_numpy()
    far = []
    for k in range(len(c)):
        seg = slice(max(oi[k] - 10, 0), bi[k] + 1)
        ext = bars.low[seg].min() if d[k] > 0 else bars.high[seg].max()
        obx = bars.low[oi[k]] if d[k] > 0 else bars.high[oi[k]]
        far.append(abs(obx - ext) / atr[oi[k]])
    far = np.array(far)
    print("today's OB distance from the leg origin (x ATR): median %.2f, share > 0.5 ATR: %.0f %%"
          % (np.median(far), (far > 0.5).mean() * 100))
    pd.set_option("display.width", 250)
    print(pd.DataFrame(funnel).to_string(index=False))
    print(res.to_string(index=False))


if __name__ == "__main__":
    main()
