# -*- coding: utf-8 -*-
"""Run every entry mechanism for v1 and v2 on broker M5 data.

Design period (looked at while building the mechanisms): 2025-07 .. 2025-12.
Unseen: 2026-01 .. 2026-11 (also split Jan-May / Jun-Nov). Nothing is tuned:
each mechanism has fixed, round settings (wait 6 candles = 30 min; retest also
3 and 12 for sensitivity). Writes reports/entry/*.csv.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from research import engine as E, metrics as M  # noqa: E402
from research.entry import entry_lab as L  # noqa: E402

OUT = os.path.join(ROOT, "reports", "entry")
os.makedirs(OUT, exist_ok=True)
PERIODS = {"design 2025H2": ("2025-07-01", "2026-01-01"), "unseen 2026": ("2026-01-01", "2026-11-19"),
           "unseen Jan-May": ("2026-01-01", "2026-06-01"), "unseen Jun-Nov": ("2026-06-01", "2026-11-19"),
           "all": ("2025-07-01", "2026-11-19")}
MECHS = [("close", 6, False), ("touch", 6, False), ("touch_only", 6, False), ("deep25", 6, False),
         ("deep50", 6, False), ("retest", 3, False), ("retest", 6, False), ("retest", 12, False),
         ("hybrid", 6, False), ("touch", 6, True), ("retest", 6, True), ("hybrid", 6, True)]
RISK = 1.0


def cut(t, a, b):
    if not len(t):
        return t
    et = t.entry_time
    return t[(et >= pd.Timestamp(a, tz="UTC")) & (et < pd.Timestamp(b, tz="UTC"))]


def summ(t, weeks):
    if not len(t):
        return dict(trades=0)
    s = M.stats(t, RISK, weeks=weeks)
    return dict(trades=s["trades"], per_week=round(s["per_week"], 2), total_R=round(s["total_r"], 1),
                avg_R=round(s["avg_r"], 3), pf=round(min(s["pf"], 99), 2), win_pct=round(s["win"], 1),
                ret_pct=round(s["ret"], 1), max_dd_pct=round(s["dd_pct"], 1), t_stat=round(s["t_stat"], 2),
                tp=s["tp"], sl=s["sl"], be=s["be"],
                edge_dist_usd=round(float(t.edge_dist.mean()), 2),
                in_zone_pct=round(float(t.in_zone.mean() * 100), 1),
                sl_pips=round(float(t.risk_pips.mean()), 1),
                sl_vs_edge=round(float((t.risk_pips / t.at_edge_risk_pips).mean()), 2),
                fallback_pct=round(float(t.fallback.mean() * 100), 1))


def main():
    df = E.load("M5")
    m = E.market(df)
    cache = {}
    rows, allt = [], {}
    for v in ("v1", "v2"):
        for mech, wait, strict in MECHS:
            name = f"{mech}" + (f"/{wait}" if mech in ("retest", "hybrid", "deep25", "deep50") else "") \
                   + (" strict" if strict else "")
            t, st = L.run_version(df, v, mech, wait=wait, strict=strict, m=m, cache=cache)
            t = t.assign(d=t.d) if len(t) else t
            allt[(v, name)] = t
            for pn, (a, b) in PERIODS.items():
                weeks = (pd.Timestamp(b) - pd.Timestamp(a)).days / 7
                rows.append(dict(version=v, mechanism=name, period=pn, **summ(cut(t, a, b), weeks),
                                 **({k: st.get(k) for k in ("setups", "filled", "not_filled", "cancelled_invalid",
                                                            "skipped_band", "same_bar_sl", "armed_share")}
                                    if pn == "all" else {})))
            print(v, name, "all:", rows[-1].get("trades"), rows[-1].get("total_R"), flush=True)
    res = pd.DataFrame(rows)
    res.to_csv(os.path.join(OUT, "entry_results.csv"), index=False)
    # sessions / conditions on the unseen period
    sess = []
    for (v, name), t in allt.items():
        tt = cut(t, *PERIODS["unseen 2026"])
        if not len(tt):
            continue
        h = tt.entry_time.dt.tz_convert("America/New_York").dt.hour
        tt = tt.assign(sess=pd.cut(h, [0, 9, 11, 13, 24], right=False,
                                   labels=["08-09 open", "09-11", "11-13", "13-17"]))
        mh = m.h1_trend[tt.i.to_numpy()]
        tt = tt.assign(trend=np.where(mh == tt.d.to_numpy(), "with H1 trend", "against H1 trend"))
        for col in ("sess", "trend"):
            for g, x in tt.groupby(col, observed=True):
                sess.append(dict(version=v, mechanism=name, split=col, group=g, trades=len(x),
                                 total_R=round(x.r.sum(), 1), avg_R=round(x.r.mean(), 3)))
    pd.DataFrame(sess).to_csv(os.path.join(OUT, "entry_sessions_unseen.csv"), index=False)
    for (v, name), t in allt.items():
        if len(t):
            t.to_csv(os.path.join(OUT, f"trades_{v}_{name.replace('/', '_').replace(' ', '_')}.csv"), index=False)
    pd.set_option("display.width", 260)
    pd.set_option("display.max_rows", 400)
    cols = ["version", "mechanism", "period", "trades", "total_R", "avg_R", "pf", "win_pct", "ret_pct",
            "max_dd_pct", "edge_dist_usd", "in_zone_pct", "sl_pips", "sl_vs_edge", "fallback_pct"]
    print(res[res.period.isin(["design 2025H2", "unseen 2026"])][cols].to_string(index=False))
    print(res[res.period == "all"][["version", "mechanism", "setups", "filled", "not_filled",
                                    "cancelled_invalid", "skipped_band", "same_bar_sl", "armed_share"]].to_string(index=False))


if __name__ == "__main__":
    main()
