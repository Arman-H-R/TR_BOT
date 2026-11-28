# -*- coding: utf-8 -*-
"""
research/setup_rev/rev_lab.py - isolated research engine for the revised setup
(OB definition), structural stop and liquidity-based take-profit. M5 only.
Nothing in smc_core.py / live_trade.py / the running bots is changed.

Signals (setup + v2 entry timing: market at the close of the confirming touch
candle) come from research/engine.py with an optional OB definition:
  ob = current      the bot's OB (last opposite candle before the BOS)
       fvg        current OB that opens a Fair Value Gap (FVG anchor)
       origin     OB = last opposite candle at the leg's extreme (ob_lab "origin")
       origin_fvg origin OB that also has an FVG in the displacement
Stop:
  S0 (current)  OB far edge -/+ 4 pips
  S1 structural the lower (buy) of the OB far edge and the leg extreme between the
                broken swing and the BOS (the low the displacement started from),
                -/+ 4 pips
Take-profit:
  T0 fixed 4R (current)
  TR range      the dealing-range extreme: highest high (buy) between the BOS candle
                and the entry candle = the liquidity that the impulse left above.
  TL liquidity  the NEAREST unswept liquidity level in the trade direction that
                gives >= MIN_RR: candidates = the range extreme, then every confirmed
                swing high (buy) above it within LIQ_LOOKBACK candles that price has
                not traded through since it formed. Rejected if none qualifies.
  TR / TL reject a trade whose target gives < MIN_RR (the "insufficient reward" rule).
Management (unchanged v2): break-even at 2R (+2 pips), Friday rule, one position,
daily cap, one trade per OB, 4-150 pip stop band, costs 0.30 + 0.05 slip + 5 USD/lot.
"""
from __future__ import annotations

import bisect
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import smc_core as core  # noqa: E402
from research import engine as E  # noqa: E402
from research.v2 import params_from_config  # noqa: E402
from research.entry.entry_lab import VERSIONS  # noqa: E402
from research.ob_definition import ob_lab as OB  # noqa: E402

MIN_RR = 2.0          # a liquidity target must pay at least 2R (fixed a priori)
LIQ_LOOKBACK = 600    # candles (~2 days of M5) searched for external liquidity


class Ctx:
    """Per-dataset arrays: market, pivots, ATR."""
    def __init__(self, df, version="v2"):
        self.df = df
        self.m = E.market(df)
        self.cfg = VERSIONS[version]
        self.p = params_from_config(self.cfg, **E.COSTS["real"])
        self.bars = core.Bars.from_dataframe(df[["open", "high", "low", "close"]])
        k = self.cfg.swing_lookback
        self.k = k
        self.highs, self.lows = core.find_swings(self.bars, k)
        self.hi_idx = np.array([q[0] for q in self.highs])
        self.hi_px = np.array([q[1] for q in self.highs])
        self.lo_idx = np.array([q[0] for q in self.lows])
        self.lo_px = np.array([q[1] for q in self.lows])
        self.atr = OB.atr14(self.bars)
        self._cand = {}

    def candidates(self, ob):
        if ob not in self._cand:
            if ob in ("origin", "origin_fvg"):
                with OB.strict_ob("origin" if ob == "origin" else "origin_fvg", self.df):
                    c = E.candidates_fast(self.df, self.cfg)
            else:
                c = E.candidates_fast(self.df, self.cfg)
            if ob == "fvg":
                m = self.m
                j = np.searchsorted(m.time.asi8, c.ob_time.to_numpy().astype(np.int64))
                b = (c.i - c.age).to_numpy()
                d = c.d.to_numpy()
                ok = np.array([(j[x] + 2 <= b[x]) and ((m.l[j[x] + 2] > m.h[j[x]]) if d[x] > 0
                                                       else (m.h[j[x] + 2] < m.l[j[x]])) for x in range(len(c))])
                c = c[ok].reset_index(drop=True)
            self._cand[ob] = c
        return self._cand[ob]

    # ---- structure helpers (only data known at the entry candle i) -------------
    def broken_swing(self, d, b, level):
        """index of the swing the BOS candle b broke (pivot with that price, before b)."""
        idx, px = (self.hi_idx, self.hi_px) if d > 0 else (self.lo_idx, self.lo_px)
        pos = np.searchsorted(idx, b) - 1
        while pos >= 0:
            if abs(px[pos] - level) < 1e-9:
                return int(idx[pos])
            pos -= 1
        return max(b - 60, 0)

    def leg_extreme(self, d, s, b):
        seg = slice(s + 1, b + 1)
        return float(self.m.l[seg].min()) if d > 0 else float(self.m.h[seg].max())

    def range_extreme(self, d, b, i):
        seg = slice(b, i + 1)
        return float(self.m.h[seg].max()) if d > 0 else float(self.m.l[seg].min())

    def liquidity_levels(self, d, b, i, beyond):
        """Unswept confirmed swing levels beyond `beyond` (in trade direction), nearest
        first. Pivot p is visible at i when p + k <= i; it is unswept if no candle in
        (p, i] traded beyond it."""
        k = self.k
        m = self.m
        if d > 0:
            idx, px = self.hi_idx, self.hi_px
        else:
            idx, px = self.lo_idx, self.lo_px
        lo = np.searchsorted(idx, i - LIQ_LOOKBACK)
        hi = np.searchsorted(idx, i - k, side="right")
        out = []
        for q in range(lo, hi):
            p, level = int(idx[q]), float(px[q])
            if (level <= beyond) if d > 0 else (level >= beyond):
                continue
            later = (m.h[p + 1:i + 1].max() if d > 0 else m.l[p + 1:i + 1].min()) if p + 1 <= i else None
            if later is not None and ((later >= level) if d > 0 else (later <= level)):
                continue                                   # already swept
            out.append(level)
        out = sorted(set(out), reverse=(d < 0))
        return out


def signals(ctx, ob):
    c = ctx.candidates(ob)
    ok = E.eligible(c, ctx.m, ctx.p)
    sig = E.select(c, ok)
    q = E.quality(sig, ctx.m, ctx.p) if len(sig) else np.zeros(0, int)
    return sig, q


def plan_trade(ctx, r, stop, target, min_rr=MIN_RR):
    """Entry / SL / TP for one signal row. Returns dict or (None, reason)."""
    m, p = ctx.m, ctx.p
    d, i = int(r.d), int(r.i)
    fill = m.c[i] + (m.spread[i] if d > 0 else 0.0) + d * p.slip
    b = i - int(r.age)
    s = ctx.broken_swing(d, b, float(r.bos_level))
    leg = ctx.leg_extreme(d, s, b)
    far = r.ob_bottom if d > 0 else r.ob_top
    if stop == "S0":
        ref = r.stop_edge
    else:
        ref = min(far, leg) if d > 0 else max(far, leg)
    sl = ref - d * p.sl_buffer_pips * p.pip
    risk = (fill - sl) * d
    if risk <= 0:
        return None, "bad risk"
    if not (p.min_sl_pips <= risk / p.pip <= p.max_sl_pips):
        return None, "stop outside the 4-150 pip band"
    rng = ctx.range_extreme(d, b, i)
    if target == "T0":
        tp, tgt_kind = fill + d * p.rr * risk, "fixed 4R"
    elif target == "TR":
        tp, tgt_kind = rng, "range extreme"
        if (tp - fill) * d < min_rr * risk:
            return None, "target < min RR"
    else:
        tp, tgt_kind = None, None
        levels = [rng] + ctx.liquidity_levels(d, b, i, rng)
        for lv in levels:
            if (lv - fill) * d >= min_rr * risk:
                tp, tgt_kind = lv, ("range extreme" if lv == rng else "external swing")
                break
        if tp is None:
            return None, "no liquidity target >= min RR"
    if p.stops_level and (risk < p.stops_level or abs(tp - fill) < p.stops_level):
        return None, "broker stop level"
    return dict(d=d, i=i, fill=fill, sl=sl, tp=tp, risk=risk, rr=(tp - fill) * d / risk,
                tgt_kind=tgt_kind, leg=leg, range_ext=rng, b=b), None


def simulate(ctx, sig, q, stop="S0", target="T0", min_rr=MIN_RR):
    m, p = ctx.m, ctx.p
    n = len(m)
    trades, rej = [], {}
    busy, used, day_count = -1, set(), {}
    for k_, r in enumerate(sig.itertuples(index=False)):
        i = int(r.i)
        if i < busy or r.ob_time in used:
            continue
        if p.friday_close and m.ny_wd[i] == 4 and m.ny_min[i] >= p.friday_close:
            continue
        day = m.ny_day[i]
        cap = p.max_per_day + (p.extra_q if q[k_] >= p.good_q else 0)
        if day_count.get(day, 0) >= cap:
            continue
        plan, why = plan_trade(ctx, r, stop, target, min_rr)
        if plan is None:
            rej[why] = rej.get(why, 0) + 1
            continue
        used.add(r.ob_time)
        day_count[day] = day_count.get(day, 0) + 1
        d, fill, sl, tp, risk = plan["d"], plan["fill"], plan["sl"], plan["tp"], plan["risk"]
        cur_sl, be_done = sl, False
        be_trig = fill + d * p.be_r * risk if p.be_r > 0 else None
        be_px = fill + d * p.be_cost_pips * p.pip
        exit_px, why_x, j = None, "END", n - 1
        for j in range(i + 1, n):
            s = m.spread[j] if d < 0 else 0.0
            hi, lo = m.h[j] + s, m.l[j] + s
            if (lo <= cur_sl) if d > 0 else (hi >= cur_sl):
                why_x = "BE" if be_done else "SL"
                op = m.o[j] + s
                gap = (op < cur_sl) if d > 0 else (op > cur_sl)
                exit_px = (op if gap else cur_sl) - d * p.slip
                break
            if (hi >= tp) if d > 0 else (lo <= tp):
                exit_px, why_x = tp, "TP"
                break
            if be_trig is not None and not be_done and ((hi >= be_trig) if d > 0 else (lo <= be_trig)):
                if (be_px - cur_sl) * d > 0:
                    cur_sl, be_done = be_px, True
            if p.friday_close and ((m.ny_wd[j] == 4 and m.ny_min[j] >= p.friday_close) or m.ny_wd[j] >= 5
                                   or (m.ny_day[j] - m.ny_day[i] >= 3 and m.ny_wd[j] < m.ny_wd[i])):
                exit_px, why_x = m.c[j] + (m.spread[j] if d < 0 else 0.0), "FRIDAY"
                break
        if exit_px is None:
            exit_px = m.c[n - 1] + (m.spread[n - 1] if d < 0 else 0.0)
        rmult = (exit_px - fill) * d / risk - p.commission / (p.contract * risk)
        trades.append(dict(entry_time=m.time[i], exit_time=m.time[j], i=i, j=j, d=d, ob_time=r.ob_time,
                           ob_bottom=r.ob_bottom, ob_top=r.ob_top, entry=fill, sl=sl, tp=tp,
                           planned_rr=round(plan["rr"], 2), tgt_kind=plan["tgt_kind"],
                           sl_pips=risk / p.pip, r=rmult, outcome=why_x,
                           ob_to_origin_atr=abs((r.ob_bottom if d > 0 else r.ob_top) - plan["leg"]) / ctx.atr[i]))
        busy = j
    return pd.DataFrame(trades), rej
