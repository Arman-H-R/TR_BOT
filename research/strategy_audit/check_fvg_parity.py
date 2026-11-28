# -*- coding: utf-8 -*-
"""Config.ob_require_fvg (smc_core) must reproduce the audit's "FVG anchored at
the OB" variant, and must leave v2 unchanged when off.

  1. research engine, v2 default            -> 241 trades / +74.01 R (real costs)
  2. research engine, v2 + ob_require_fvg   -> the audit's 80 trades / +65.1 R
     (trade-by-trade against reports/strategy_audit/trades_v2_OB_FVG_anchored_at_the_OB.csv)
  3. backtest.run (the bot's own loop) with ob_require_fvg vs the engine, spread only

    python research/strategy_audit/check_fvg_parity.py
"""
import os
import sys
from dataclasses import replace

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import backtest  # noqa: E402
from research import engine as E  # noqa: E402
from research.entry.entry_lab import VERSIONS  # noqa: E402
from research.entry_inside.run_inside import load  # noqa: E402
from research.v2 import params_from_config  # noqa: E402

AUDIT = os.path.join(ROOT, "reports", "strategy_audit", "trades_v2_OB_FVG_anchored_at_the_OB.csv")


def main():
    df = load()
    m = E.market(df)
    ok = True
    base = VERSIONS["v2"]
    fvg = replace(base, ob_require_fvg=True)
    p = params_from_config(base, **E.COSTS["real"])
    t0 = E.run(E.candidates_fast(df, base), m, p)
    print(f"1. v2 default          {len(t0):>4} trades {t0.r.sum():+.2f} R", flush=True)
    ok &= len(t0) == 241 and abs(t0.r.sum() - 74.01) < 0.01
    t1 = E.run(E.candidates_fast(df, fvg), m, p)
    a = pd.read_csv(AUDIT)
    a_t = set(pd.to_datetime(a.entry_time, utc=True))
    same = a_t == set(t1.entry_time)
    dr = float(np.abs(np.sort(a.r.to_numpy()) - np.sort(t1.r.to_numpy())).max()) if same else np.nan
    print(f"2. v2 + ob_require_fvg {len(t1):>4} trades {t1.r.sum():+.2f} R | audit {len(a)} trades "
          f"{a.r.sum():+.2f} R | same entries {same} max|dR| {dr:.1e}", flush=True)
    ok &= bool(same) and dr < 1e-6
    p0 = params_from_config(fvg)
    g = E.run(E.candidates_fast(df, fvg), m, p0)
    ref, _, _ = backtest.run(df[["open", "high", "low", "close"]], fvg, 0.30, balance=4700,
                             spec=dict(stops_level=5, point=0.01))
    ref = pd.DataFrame([x.__dict__ for x in ref])
    rt = set(pd.to_datetime(ref.entry_time, utc=True))
    same3 = rt == set(g.entry_time)
    print(f"3. backtest.run        {len(ref):>4} trades {ref.r.sum():+.2f} R | engine {len(g)} "
          f"{g.r.sum():+.2f} R | same entries {same3}", flush=True)
    ok &= bool(same3) and abs(ref.r.sum() - g.r.sum()) < 1e-6
    print("PASS" if ok else "DIFFERS")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
