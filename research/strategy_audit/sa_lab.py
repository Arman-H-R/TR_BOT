# -*- coding: utf-8 -*-
"""
research/strategy_audit/sa_lab.py - isolated engine for the image-driven audit.
M5 only. smc_core.py / live_trade.py / running bots are not modified: smc_core
functions are only *wrapped* inside this process while candidates are built.

Every touch candidate is generated WITHOUT the built-in liquidity requirement
(find_liquidity temporarily answers "found"), and for each candidate the
following structural facts are computed from data known at that candle:

  lq_cur      the bot's own liquidity rule (smc_core.find_liquidity, same pivot
              window as the engine, sticky per setup like the tracker) -> parity
  ind_n       inducement: confirmed swing lows (buy) formed AFTER the BOS candle,
              above the OB, before the touch (= internal liquidity of the
              retracement, image "Inducement"); swept by construction at the touch
  ind_eq      >= 2 of those within lq_tolerance (internal equal lows)
  pre_sweep   the leg's extreme (origin of the displacement) traded through an
              older, still-unswept confirmed swing low (buy) -> external liquidity
              taken before the move (images 1, 5, 7)
  choch       the break is against the previous break's direction (MSS/CHoCH)
  discount    entry price (touch-candle close) in the discount half of the
              dealing range [leg extreme .. range extreme since the BOS]
  disp        a candle in (OB .. BOS] with body >= 1 ATR14 and >= 60 % of its range
  fvg_anchor  low[j+2] > high[j] (buy) with j+2 <= BOS candle
  fvg_any     any 3-candle gap inside [OB .. BOS]
"""
from __future__ import annotations

import bisect
import os
import sys
from contextlib import contextmanager

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import smc_core as core  # noqa: E402
from research import engine as E  # noqa: E402
from research.ob_definition import ob_lab as OB  # noqa: E402
from research.setup_rev import rev_lab as R  # noqa: E402

PRE_LOOKBACK = 288       # candles (1 day) searched for the swing the origin swept


@contextmanager
def no_liquidity_gate():
    orig = core.find_liquidity
    core.find_liquidity = lambda *a, **k: core.Liquidity(np.nan, 0, 0, "gate-off")
    try:
        yield orig
    finally:
        core.find_liquidity = orig


def build(ctx: R.Ctx, ob_mode: str = "current") -> pd.DataFrame:
    """All touch candidates (no liquidity gate) + structural flags."""
    cfg, m, bars, k = ctx.cfg, ctx.m, ctx.bars, ctx.k
    with no_liquidity_gate() as orig_find_liq:
        if ob_mode in ("origin", "origin_fvg"):
            with OB.strict_ob(ob_mode, ctx.df):
                c = E.candidates_fast(ctx.df, cfg)
        else:
            c = E.candidates_fast(ctx.df, cfg)
    c = c.sort_values(["i", "sid"], kind="stable").reset_index(drop=True)
    need = max(cfg.required_bars(), 200)
    tns = m.time.asi8
    lo_idx = [q[0] for q in ctx.lows]
    hi_idx = [q[0] for q in ctx.highs]
    # previous break direction for every break candle (structure sequence)
    events = E._global_breaks(bars, ctx.highs, ctx.lows, k, need=len(bars) + 10)
    prev_dir, last = {}, 0
    for e in events:
        prev_dir[(e.break_index, e.direction)] = last
        last = e.direction
    sticky = {}
    out = {x: [] for x in ("lq_cur", "lq_touches_cur", "ind_n", "ind_eq", "pre_sweep", "choch", "discount",
                           "disp", "fvg_anchor", "fvg_any", "origin_atr", "leg_ext", "range_ext")}
    tol = cfg.pips(cfg.lq_tolerance_pips)
    for r in c.itertuples(index=False):
        d, i = int(r.d), int(r.i)
        b = i - int(r.age)
        j = int(np.searchsorted(tns, int(r.ob_time)))
        # --- the bot's own liquidity rule (sticky per setup, as the tracker caches it)
        if r.sid in sticky:
            lq = sticky[r.sid]
        else:
            wstart = i - need + 1
            lo_b = max(wstart, j - cfg.lq_lookback_bars)
            top_b = i - k
            if d > 0:
                a_, b_ = bisect.bisect_left(lo_idx, lo_b), bisect.bisect_right(lo_idx, top_b)
                ph, pl = [], ctx.lows[a_:b_]
            else:
                a_, b_ = bisect.bisect_left(hi_idx, lo_b), bisect.bisect_right(hi_idx, top_b)
                ph, pl = ctx.highs[a_:b_], []
            obj = core.OrderBlock(d, j, float(r.ob_top), float(r.ob_bottom), int(r.impulse))
            bos = core.Bos(d, b, float(r.bos_level), b)
            lq = orig_find_liq(bars, ph, pl, obj, bos, i, cfg)
            if lq is not None:
                sticky[r.sid] = lq
        out["lq_cur"].append(lq is not None)
        out["lq_touches_cur"].append(lq.touches if lq is not None else 0)
        # --- inducement: retracement pivots after the BOS, beyond the OB edge
        if d > 0:
            a_, b_ = bisect.bisect_right(lo_idx, b), bisect.bisect_right(lo_idx, i - k)
            piv = [px for _, px in ctx.lows[a_:b_] if px > r.ob_top]
        else:
            a_, b_ = bisect.bisect_right(hi_idx, b), bisect.bisect_right(hi_idx, i - k)
            piv = [px for _, px in ctx.highs[a_:b_] if px < r.ob_bottom]
        out["ind_n"].append(len(piv))
        eq = any(sum(abs(x - y) <= tol for y in piv) >= 2 for x in piv)
        out["ind_eq"].append(bool(eq))
        # --- leg / dealing range
        s = ctx.broken_swing(d, b, float(r.bos_level))
        seg = slice(s + 1, b + 1)
        if d > 0:
            L = s + 1 + int(np.argmin(m.l[seg]))
            leg = float(m.l[L])
            rng = float(m.h[b:i + 1].max())
        else:
            L = s + 1 + int(np.argmax(m.h[seg]))
            leg = float(m.h[L])
            rng = float(m.l[b:i + 1].min())
        out["leg_ext"].append(leg)
        out["range_ext"].append(rng)
        mid = (leg + rng) / 2
        entry = m.c[i]
        out["discount"].append(bool(entry <= mid) if d > 0 else bool(entry >= mid))
        # --- external liquidity swept by the origin (sweep -> displacement)
        pre = False
        idx, px = (ctx.lo_idx, ctx.lo_px) if d > 0 else (ctx.hi_idx, ctx.hi_px)
        q0 = np.searchsorted(idx, L - PRE_LOOKBACK)
        q1 = np.searchsorted(idx, L - k, side="right")
        for q in range(q0, q1):
            p_, lv = int(idx[q]), float(px[q])
            if (lv > leg) if d > 0 else (lv < leg):
                between = m.l[p_ + 1:L] if d > 0 else m.h[p_ + 1:L]
                if not len(between) or ((between.min() >= lv) if d > 0 else (between.max() <= lv)):
                    pre = True
                    break
        out["pre_sweep"].append(pre)
        out["choch"].append(prev_dir.get((b, d), 0) == -d)
        # --- displacement and FVG
        atr = ctx.atr[j]
        disp = False
        for x in range(j + 1, b + 1):
            body = (m.c[x] - m.o[x]) * d
            rr_ = m.h[x] - m.l[x]
            if body > 0 and body >= OB.DISP_BODY_ATR * atr and rr_ > 0 and body / rr_ >= OB.DISP_BODY_RANGE:
                disp = True
                break
        out["disp"].append(disp)
        gap = lambda a: (m.l[a + 2] > m.h[a]) if d > 0 else (m.h[a + 2] < m.l[a])
        out["fvg_anchor"].append(bool(j + 2 <= b and gap(j)))
        out["fvg_any"].append(any(gap(a) for a in range(j, b - 1)))
        far = r.ob_bottom if d > 0 else r.ob_top
        out["origin_atr"].append(abs(far - leg) / ctx.atr[i])
    for kx, v in out.items():
        c[kx] = v
    return c


def run(ctx: R.Ctx, c: pd.DataFrame, mask, lq_touches=None, stop="S0", target="T0", be=True):
    """Select signals among candidates passing `mask` and simulate with rev_lab."""
    from dataclasses import replace
    c = c.copy()
    c["lq_touches"] = lq_touches if lq_touches is not None else c.lq_touches_cur
    ok = E.eligible(c, ctx.m, ctx.p) & np.asarray(mask, bool)
    sig = E.select(c, ok)
    q = E.quality(sig, ctx.m, ctx.p) if len(sig) else np.zeros(0, int)
    p0 = ctx.p
    if not be:
        ctx.p = replace(p0, be_r=0.0)
    try:
        t, rej = R.simulate(ctx, sig, q, stop, target)
    finally:
        ctx.p = p0
    if len(t):
        t = t.merge(sig[["ob_time", "i", "ind_n", "pre_sweep", "choch", "discount", "fvg_anchor", "fvg_any",
                         "disp", "lq_cur", "origin_atr", "touch_n"]], on=["ob_time", "i"], how="left")
    return t, rej
