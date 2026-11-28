# -*- coding: utf-8 -*-
"""Strategy A (v2 + 1-minute first-close entry, NY) with different break-even
rules: when price reaches TP1 (= k R), the stop moves to the entry price
(+0 pips, the user's rule) or to entry + 2 pips (v2 now). Target stays 4R.
Last 12 months, real costs, 1 % risk compounded. Same signals for every row;
only the exit management differs (ticks inside the entry candle, then M5)."""
from __future__ import annotations

import os
import sys
from dataclasses import replace

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from research import engine as E  # noqa: E402
from research.v2 import params_from_config  # noqa: E402
from research.entry.entry_lab import VERSIONS, Liq  # noqa: E402
from research.entry_inside import m1_confirm as M1  # noqa: E402
from research.entry_inside import tick_lab as T  # noqa: E402
from research.entry_inside.run_inside import load, OUT  # noqa: E402
from research.ob_rules.run_ob_rules import stats  # noqa: E402

RULES = [("no break-even", 0.0, 0.0)] + [
    (f"TP1 {k:g}R -> SL to entry{' +2 pips' if c else ''}", k, c)
    for k in (1.0, 1.5, 2.0, 2.5, 3.0) for c in (0.0, 2.0)]


def main():
    df = load()
    m = E.market(df)
    a = df.index[-1] - pd.DateOffset(months=12)
    mid = a + (df.index[-1] - a) / 2
    cfg = VERSIONS["v2"]
    p = params_from_config(cfg, **E.COSTS["real"])
    c = E.candidates_fast(df, cfg)
    ok = E.eligible(c, m, replace(p, confirm="none")) & (m.time[c.i.to_numpy()] >= a - pd.Timedelta(days=3))
    T.fetch_hours(M1.needed(c, ok, m))
    liq = Liq(df, cfg)
    trig = {}
    for r in c[ok].itertuples(index=True):
        res, _ = M1.m1_trigger(r, m, liq.armed_liquidity(r))
        if res is not None:
            trig[r.Index] = res
    m1ok = np.array([ix in trig for ix in c.index])
    sig = E.select(c.assign(cix=c.index), ok & m1ok)
    q = E.quality(sig, m, p)
    rows = []
    for name, k, cost in RULES:
        t = M1.simulate(sig, q, trig, m, replace(p, be_r=k, be_cost_pips=cost))
        t = t[t.entry_time >= a]
        oc = t.outcome.value_counts()
        rows.append(dict(rule=name, **stats(t), TP=int(oc.get("TP", 0)), SL=int(oc.get("SL", 0)),
                         BE=int(oc.get("BE", 0)), FRIDAY=int(oc.get("FRIDAY", 0)),
                         half1_R=round(t[t.entry_time < mid].r.sum(), 1),
                         half2_R=round(t[t.entry_time >= mid].r.sum(), 1)))
        safe = "".join(ch if ch.isalnum() else "_" for ch in name)
        t.to_csv(os.path.join(OUT, f"trades_A_be_{safe}.csv"), index=False)
    res = pd.DataFrame(rows)
    res.to_csv(os.path.join(OUT, "A_breakeven_last12.csv"), index=False)
    pd.set_option("display.width", 250)
    print(res.to_string(index=False))


if __name__ == "__main__":
    main()
