# -*- coding: utf-8 -*-
"""Image-audit ideas (FVG, origin OB, inducement, sweep, ...) traded in different
sessions, last 12 months, v2 rules otherwise, real costs, 1 % risk compounded.

Sessions are New York local time (DST-proof):
  NY (v2 now)   08:00-17:00  = 13-22 UTC winter
  London        03:00-11:00  = 08-16 UTC winter
  London + NY   03:00-17:00  = 08-22 UTC winter
Setups are found on all candles as always; the session only decides when an
entry may fire (same as the live bot). Daily cap 3, Friday 16:00 rule: unchanged.

    python research/strategy_audit/run_sessions.py
"""
import os
import sys
from dataclasses import replace

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from research.entry_inside.run_inside import load  # noqa: E402
from research.ob_rules.run_ob_rules import stats  # noqa: E402
from research.setup_rev import rev_lab as R  # noqa: E402
from research.strategy_audit import run_audit as A  # noqa: E402
from research.strategy_audit import sa_lab as S  # noqa: E402

OUT = os.path.join(ROOT, "reports", "strategy_audit")
SESSIONS = {"NY (v2 now)": (8 * 60, 17 * 60), "London": (3 * 60, 11 * 60), "London + NY": (3 * 60, 17 * 60)}


def main(version="v2"):
    df = load()
    end = df.index[-1] + pd.Timedelta(minutes=5)
    start = end - pd.DateOffset(months=12)
    mid = start + (end - start) / 2
    ctx = R.Ctx(df, version)
    C = {mode: S.build(ctx, mode) for mode in ("current", "origin", "origin_fvg")}
    p0 = ctx.p
    rows = []
    for sname, (a, b) in SESSIONS.items():
        ctx.p = replace(p0, sess_start=a, sess_end=b)
        for grp, name, c, mask, kw in A.variants(C, version):
            kw = dict(kw)
            lq = kw.pop("lq", False)
            t, _ = S.run(ctx, c, np.asarray(mask, bool), lq_touches=A.lq_touches(c) if lq else None, **kw)
            t = t[(t.entry_time >= start) & (t.entry_time < end)] if len(t) else t
            h1 = t[t.entry_time < mid].r.sum() if len(t) else 0.0
            h2 = t[t.entry_time >= mid].r.sum() if len(t) else 0.0
            rows.append(dict(version=version, session=sname, group=grp, change=name, **stats(t),
                             half1_R=round(h1, 1), half2_R=round(h2, 1),
                             per_week=round(len(t) / ((end - start).days / 7), 1)))
            safe = "".join(ch if ch.isalnum() else "_" for ch in f"{sname}_{name}")
            t.to_csv(os.path.join(OUT, f"sess_trades_{version}_{safe}.csv"), index=False)
            print(sname, "|", name, len(t), round(t.r.sum(), 1) if len(t) else 0, flush=True)
    ctx.p = p0
    res = pd.DataFrame(rows)
    res.to_csv(os.path.join(OUT, f"sessions_last12_{version}.csv"), index=False)
    print(f"window {start:%Y-%m-%d} .. {end:%Y-%m-%d}, halves split at {mid:%Y-%m-%d}")
    pd.set_option("display.width", 300)
    pd.set_option("display.max_rows", 300)
    print(res.pivot_table(index=["group", "change"], columns="session", values="R", aggfunc="first").to_string())
    print(res[["session", "change", "trades", "per_week", "R", "avg_R", "PF", "win_pct", "ret_pct",
               "max_dd_pct", "pos_months", "half1_R", "half2_R"]].to_string(index=False))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "v2")
