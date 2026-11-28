# -*- coding: utf-8 -*-
"""Grid of the revised components, each evaluated alone and in combination,
v2 rules otherwise. Chronological halves A (2025-07..2026-02) and B (2026-03..11).
Writes reports/setup_rev/."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from research import engine as E  # noqa: E402
from research.entry_inside.run_inside import load  # noqa: E402
from research.ob_rules.run_ob_rules import stats  # noqa: E402
from research.setup_rev import rev_lab as R  # noqa: E402

OUT = os.path.join(ROOT, "reports", "setup_rev")
os.makedirs(OUT, exist_ok=True)
A = ("2025-07-01", "2026-03-01")
B = ("2026-03-01", "2026-11-26")
PER = {"A Jul25-Feb26": A, "B Mar26-Nov26": B, "all": ("2025-07-01", "2026-11-26")}


def cut(t, a, b):
    return t[(t.entry_time >= pd.Timestamp(a, tz="UTC")) & (t.entry_time < pd.Timestamp(b, tz="UTC"))]


def main():
    df = load()
    ctx = R.Ctx(df, "v2")
    # parity: current OB + S0 + T0 must equal the verified engine
    sig, q = R.signals(ctx, "current")
    t0, _ = R.simulate(ctx, sig, q, "S0", "T0")
    ref = E.run(ctx.candidates("current"), ctx.m, ctx.p)
    same = len(t0) == len(ref) and np.allclose(t0.r.values, ref.r.values)
    print("parity with research/engine (v2):", same, len(t0), round(t0.r.sum(), 2), flush=True)
    rows, rejs = [], []
    for ob in ("current", "fvg", "origin", "origin_fvg"):
        sig, q = R.signals(ctx, ob)
        for stop in ("S0", "S1"):
            for tgt in ("T0", "TR", "TL"):
                t, rej = R.simulate(ctx, sig, q, stop, tgt)
                name = f"{ob} | {stop} | {tgt}"
                t.to_csv(os.path.join(OUT, f"trades_{ob}_{stop}_{tgt}.csv"), index=False)
                for pn, (a, b) in PER.items():
                    tt = cut(t, a, b)
                    extra = dict(avg_planned_rr=round(tt.planned_rr.mean(), 2) if len(tt) else None,
                                 avg_sl_pips=round(tt.sl_pips.mean(), 1) if len(tt) else None,
                                 ob_at_origin_pct=round((tt.ob_to_origin_atr <= 0.5).mean() * 100, 0) if len(tt) else None)
                    rows.append(dict(ob=ob, stop=stop, target=tgt, period=pn, **stats(tt), **extra))
                rejs.append(dict(ob=ob, stop=stop, target=tgt, **rej))
                print(name, len(t), round(t.r.sum(), 1), flush=True)
    res = pd.DataFrame(rows)
    res.to_csv(os.path.join(OUT, "grid.csv"), index=False)
    pd.DataFrame(rejs).to_csv(os.path.join(OUT, "rejections.csv"), index=False)
    pd.set_option("display.width", 260)
    pd.set_option("display.max_rows", 200)
    cols = ["ob", "stop", "target", "period", "trades", "R", "avg_R", "PF", "win_pct", "max_dd_pct",
            "pos_months", "avg_planned_rr", "avg_sl_pips", "ob_at_origin_pct"]
    print(res[cols].to_string(index=False))
    print(pd.DataFrame(rejs).to_string(index=False))


if __name__ == "__main__":
    main()
