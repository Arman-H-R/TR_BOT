# -*- coding: utf-8 -*-
"""Image-driven audit experiments (v2 rules otherwise). Each change alone, then
models that were FIXED BEFORE any of these results were seen:

  IM-A  continuation (images 2 Inducement, 3/6 Simple sell, 4 POI, 8 Big bull):
        origin OB + FVG in the displacement + inducement swept + entry in discount
  IM-B  reversal (images 1 S&D, 5 SMC reversal, 7 Displacement):
        origin OB + external sweep at the origin + CHoCH + FVG + discount
  IM-AB either A or B (the images as one strategy with two entry stories)
  IM-F  bot's OB choice + FVG anchored at the OB + inducement + discount
  IM-Fc bot's OB choice + FVG anchored + current liquidity rule + discount
All: stop S0 (OB far edge + 4 pips), fixed 4R, break-even 2R, v2 entry timing.
Periods: P1 2025-07..12, P2 2026-01..06, P3 2026-07..11 (chronological)."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from research.entry_inside.run_inside import load  # noqa: E402
from research.ob_rules.run_ob_rules import stats  # noqa: E402
from research.setup_rev import rev_lab as R  # noqa: E402
from research.strategy_audit import sa_lab as S  # noqa: E402

OUT = os.path.join(ROOT, "reports", "strategy_audit")
os.makedirs(OUT, exist_ok=True)
PER = {"P1 Jul-Dec25": ("2025-07-01", "2026-01-01"), "P2 Jan-Jun26": ("2026-01-01", "2026-07-01"),
       "P3 Jul-Nov26": ("2026-07-01", "2026-11-26"), "all": ("2025-07-01", "2026-11-26")}


def cut(t, a, b):
    if not len(t):
        return t
    return t[(t.entry_time >= pd.Timestamp(a, tz="UTC")) & (t.entry_time < pd.Timestamp(b, tz="UTC"))]


def variants(C, version):
    """(group, name, candidates, mask, kwargs) for every tested change."""
    cur = C["current"]
    ind = lambda c: c.ind_n.to_numpy() >= 1
    V = []   # (group, name, candidates, mask, kwargs)
    V.append(("baseline", f"{version} as is", cur, cur.lq_cur, {}))
    # --- OB identification
    V.append(("OB", "FVG anchored at the OB", cur, cur.lq_cur & cur.fvg_anchor, {}))
    V.append(("OB", "FVG anywhere in the displacement", cur, cur.lq_cur & cur.fvg_any, {}))
    V.append(("OB", "origin OB", C["origin"], C["origin"].lq_cur, {}))
    V.append(("OB", "origin OB with FVG in the displacement", C["origin_fvg"], C["origin_fvg"].lq_cur, {}))
    # --- liquidity
    V.append(("LIQ", "inducement (retracement swing after BOS)", cur, ind(cur), dict(lq=True)))
    V.append(("LIQ", "internal equal lows/highs after BOS", cur, cur.ind_eq, dict(lq=True)))
    V.append(("LIQ", "current OR inducement", cur, cur.lq_cur | ind(cur), dict(lq=True)))
    V.append(("LIQ", "no liquidity condition", cur, np.ones(len(cur), bool), dict(lq=True)))
    # --- structure / setup type
    V.append(("TYPE", "external sweep at the origin required", cur, cur.lq_cur & cur.pre_sweep, {}))
    V.append(("TYPE", "CHoCH/MSS breaks only", cur, cur.lq_cur & cur.choch, {}))
    V.append(("TYPE", "continuation BOS only", cur, cur.lq_cur & ~cur.choch, {}))
    # --- location / displacement / freshness
    V.append(("LOC", "entry in discount/premium", cur, cur.lq_cur & cur.discount, {}))
    V.append(("DISP", "displacement candle >= 1 ATR", cur, cur.lq_cur & cur.disp, {}))
    V.append(("FRESH", "first touch only", cur, cur.lq_cur & (cur.touch_n == 1), {}))
    # --- stop / target / management
    V.append(("SL", "structural stop (beyond the leg origin)", cur, cur.lq_cur, dict(stop="S1")))
    V.append(("TP", "nearest unswept liquidity >= 2R", cur, cur.lq_cur, dict(target="TL")))
    V.append(("TP", "dealing-range extreme >= 2R", cur, cur.lq_cur, dict(target="TR")))
    V.append(("MGMT", "no break-even", cur, cur.lq_cur, dict(be=False)))
    # --- predefined models
    o, of = C["origin"], C["origin_fvg"]
    a_mask = lambda c: c.fvg_any & ind(c) & c.discount
    b_mask = lambda c: c.fvg_any & c.pre_sweep & c.choch & c.discount
    V.append(("MODEL", "IM-A continuation", o, a_mask(o), dict(lq=True)))
    V.append(("MODEL", "IM-B reversal", o, b_mask(o), dict(lq=True)))
    V.append(("MODEL", "IM-AB both", o, a_mask(o) | b_mask(o), dict(lq=True)))
    V.append(("MODEL", "IM-F bot OB + FVG anchor + inducement + discount", cur,
              cur.fvg_anchor & ind(cur) & cur.discount, dict(lq=True)))
    V.append(("MODEL", "IM-Fc bot OB + FVG anchor + current LQ + discount", cur,
              cur.fvg_anchor & cur.lq_cur & cur.discount, {}))
    return V


def lq_touches(c):
    return np.maximum(c.lq_touches_cur.to_numpy(), c.ind_n.to_numpy())


def main(version="v2"):
    df = load()
    ctx = R.Ctx(df, version)
    C = {mode: S.build(ctx, mode) for mode in ("current", "origin", "origin_fvg")}
    V = variants(C, version)
    lqt = lq_touches
    rows, trades = [], {}
    base_t = None
    for grp, name, c, mask, kw in V:
        lq = kw.pop("lq", False)
        t, rej = S.run(ctx, c, np.asarray(mask, bool), lq_touches=lqt(c) if lq else None, **kw)
        trades[name] = t
        if grp == "baseline":
            base_t = t
        for pn, (a, b) in PER.items():
            rows.append(dict(version=version, group=grp, change=name, period=pn, **stats(cut(t, a, b))))
        # trade-level diff vs baseline (same OB identity = ob_time)
        if base_t is not None and grp != "baseline":
            k_b, k_t = set(base_t.ob_time), set(t.ob_time)
            rows[-1].update(removed=len(k_b - k_t), removed_R=round(base_t[~base_t.ob_time.isin(k_t)].r.sum(), 1),
                            added=len(k_t - k_b), added_R=round(t[~t.ob_time.isin(k_b)].r.sum(), 1),
                            rejected=sum(rej.values()))
        safe = name.replace(" ", "_").replace("/", "-").replace(">=", "ge").replace("(", "").replace(")", "")
        t.to_csv(os.path.join(OUT, f"trades_{version}_{grp}_{safe}.csv"), index=False)
        print(version, grp, name, len(t), round(t.r.sum(), 1) if len(t) else 0, flush=True)
    res = pd.DataFrame(rows)
    res.to_csv(os.path.join(OUT, f"results_{version}.csv"), index=False)
    pd.set_option("display.width", 280)
    pd.set_option("display.max_rows", 300)
    pv = res.pivot_table(index=["group", "change"], columns="period", values="R", aggfunc="first")
    al = res[res.period == "all"].set_index(["group", "change"])[["trades", "avg_R", "PF", "win_pct", "max_dd_pct",
                                                                  "pos_months", "removed", "removed_R", "added", "added_R"]]
    print(pv.join(al).to_string())


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "v2")
