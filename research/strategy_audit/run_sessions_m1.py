# -*- coding: utf-8 -*-
"""Image-audit ideas x sessions, last 12 months, with the 1-minute entry
(research/entry_inside/m1_confirm.py) instead of the 5-minute close.

Setups, OB, liquidity, filters, quality, stop, 4R, break-even, Friday rule,
daily cap: v2 on M5. Only the entry timing changes:
  M1 first close   first M1 close back outside the OB inside the M5 touch candle
                   (what live_trade_m1.py trades)
  M1 touch minute  only the M1 candle of the touch may confirm (strict)
M1 candles from real broker ticks. Variants that change the stop or target
(SL / TP groups) are left out: the M1 simulator uses the v2 stop and 4R only.
Sessions in New York time: NY 08-17 (now), London 03-11, London + NY 03-17.

    python research/strategy_audit/run_sessions_m1.py
"""
import os
import sys
from dataclasses import replace

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from research import engine as E  # noqa: E402
from research.entry.entry_lab import Liq  # noqa: E402
from research.entry_inside import m1_confirm as M1  # noqa: E402
from research.entry_inside import tick_lab as T  # noqa: E402
from research.entry_inside.run_inside import load  # noqa: E402
from research.ob_definition import ob_lab as OB  # noqa: E402
from research.ob_rules.run_ob_rules import stats  # noqa: E402
from research.setup_rev import rev_lab as R  # noqa: E402
from research.strategy_audit import run_audit as A  # noqa: E402
from research.strategy_audit import sa_lab as S  # noqa: E402
from research.strategy_audit.run_sessions import SESSIONS  # noqa: E402

OUT = os.path.join(ROOT, "reports", "strategy_audit")
MODES = {"M1 first close": False, "M1 touch minute": True}


def gated(df, cfg, mode):
    if mode in ("origin", "origin_fvg"):
        with OB.strict_ob(mode, df):
            return E.candidates_fast(df, cfg)
    return E.candidates_fast(df, cfg)


def main():
    df = load()
    m = E.market(df)
    a = df.index[-1] - pd.DateOffset(months=12)
    mid = a + (df.index[-1] - a) / 2
    ctx = R.Ctx(df, "v2")
    cfg, p_real = ctx.cfg, ctx.p
    C = {mode: S.build(ctx, mode) for mode in ("current", "origin", "origin_fvg")}
    for mode, c in C.items():                       # liquidity level the tracker found
        g = gated(df, cfg, mode)
        lv = dict(zip(zip(g.ob_time.astype("int64"), g.i), g.lq_level))
        c["lq_level"] = [lv.get(k, np.nan) for k in zip(c.ob_time.astype("int64"), c.i)]
    mode_of = {id(c): k for k, c in C.items()}
    recent = m.time >= a - pd.Timedelta(days=3)
    V = [v for v in A.variants(C, "v2") if v[0] not in ("SL", "TP")]
    jobs = []
    for sname, (s0, s1) in SESSIONS.items():
        ps = replace(p_real, sess_start=s0, sess_end=s1)
        for grp, name, c, mask, kw in V:
            lq = kw.get("lq", False)
            c2 = c.assign(lq_touches=A.lq_touches(c) if lq else c.lq_touches_cur.to_numpy())
            ok = (E.eligible(c2, m, replace(ps, confirm="none")) & np.asarray(mask, bool)
                  & recent[c2.i.to_numpy()])
            p_run = replace(ps, be_r=0.0) if kw.get("be") is False else ps
            jobs.append((sname, grp, name, c2, ok, lq, p_run, mode_of[id(c)]))
    hrs = set()
    for *_, c2, ok, _, _, _ in jobs:
        hrs.update(M1.needed(c2, ok, m))
    print("tick hours needed:", len(hrs), flush=True)
    T.fetch_hours(sorted(hrs))
    liq = Liq(df, cfg)
    cache, armed_cache = {}, {}
    rows = []
    for sname, grp, name, c2, ok, lq, p_run, mode in jobs:
        for ename, single in MODES.items():
            trig = {}
            for r in c2[ok].itertuples(index=True):
                key = (mode, int(r.ob_time), int(r.i), single, lq)
                if key not in cache:
                    if lq or np.isnan(r.lq_level):          # inducement / no-LQ: ready at the touch
                        armed = True
                    else:
                        ak = (mode, int(r.ob_time), int(r.i))
                        if ak not in armed_cache:
                            armed_cache[ak] = liq.armed_liquidity(r)
                        armed = armed_cache[ak]
                    cache[key] = M1.m1_trigger(r, m, armed, single=single)[0]
                if cache[key] is not None:
                    trig[r.Index] = cache[key]
            m1ok = np.array([ix in trig for ix in c2.index])
            sig = E.select(c2.assign(cix=c2.index), ok & m1ok)
            q = E.quality(sig, m, p_run) if len(sig) else np.zeros(0, int)
            t = M1.simulate(sig, q, trig, m, p_run) if len(sig) else pd.DataFrame(columns=["entry_time", "r"])
            t = t[t.entry_time >= a] if len(t) else t
            h1 = t[t.entry_time < mid].r.sum() if len(t) else 0.0
            rows.append(dict(entry=ename, session=sname, group=grp, change=name, **stats(t),
                             half1_R=round(h1, 1), half2_R=round((t.r.sum() if len(t) else 0.0) - h1, 1),
                             per_week=round(len(t) / 52.2, 1)))
            safe = "".join(ch if ch.isalnum() else "_" for ch in f"{ename}_{sname}_{name}")
            t.to_csv(os.path.join(OUT, f"m1sess_trades_{safe}.csv"), index=False)
            print(ename, "|", sname, "|", name, len(t), round(t.r.sum(), 1) if len(t) else 0, flush=True)
    res = pd.DataFrame(rows)
    res.to_csv(os.path.join(OUT, "sessions_last12_v2_m1.csv"), index=False)
    pd.set_option("display.width", 300)
    pd.set_option("display.max_rows", 400)
    print(res.pivot_table(index=["group", "change"], columns=["entry", "session"], values="R",
                          aggfunc="first").to_string())
    print(res[["entry", "session", "change", "trades", "per_week", "R", "avg_R", "PF", "win_pct", "ret_pct",
               "max_dd_pct", "pos_months", "half1_R", "half2_R"]].to_string(index=False))


if __name__ == "__main__":
    main()
