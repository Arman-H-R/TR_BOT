# -*- coding: utf-8 -*-
"""
research/ob_definition/ob_lab.py - a strict, deterministic Order Block definition
(research only; smc_core.py and the live bot are untouched).

Bullish OB (bearish = mirror). Given a confirmed BOS candle b that closed above
swing high s (smc_core's own swing/BOS logic, k = swing_lookback, pivot visible
only k candles after it printed):

  1 leg origin     L = the candle with the lowest low in [s+1 .. b]
                   (the low the displacement started from; leg capped at LEG_MAX)
  2 OB candle      the LAST bearish candle (close < open) in [L-ORIGIN_BACK .. b-1]
                   whose low <= low[L] + ORIGIN_TOL * ATR14[j]  -> the OB sits at the
                   origin, not somewhere inside the move
  3 displacement   at least one bullish candle in (j .. b] with
                   body >= DISP_BODY_ATR * ATR14[j] and body/range >= DISP_BODY_RANGE
  4 FVG            at least one 3-candle gap inside [j .. b]: low[a+2] > high[a]
  5 span           1 <= b - j <= cfg.max_impulse_bars (the bot's own limit)
  zone             full range of the OB candle (high .. low) - the bot's own zone
ATR14 is Wilder's ATR on M5 using candles up to j only.

Modes (what is required): origin | origin_fvg | strict (origin + displacement + FVG)
All thresholds are fixed a priori (not optimised).
"""
from __future__ import annotations

import os
import sys
from contextlib import contextmanager

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import smc_core as core  # noqa: E402

ORIGIN_BACK = 3          # candles before the leg extreme that may hold the OB
ORIGIN_TOL = 0.25        # x ATR: how close the OB low must be to the leg low
DISP_BODY_ATR = 1.0      # displacement candle body >= 1 x ATR14
DISP_BODY_RANGE = 0.6    # ... and body >= 60 % of its range
LEG_MAX = 60             # longest leg searched for the origin (M5 candles)


def atr14(bars: core.Bars) -> np.ndarray:
    h, l, c = bars.high, bars.low, bars.close
    prev = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(abs(h - prev), abs(l - prev)))
    out = np.empty(len(tr))
    a = tr[0]
    for i, x in enumerate(tr):
        a = a + (x - a) / 14.0 if i else x
        out[i] = a
    return out


def make_finder(mode: str, atr: np.ndarray, stats: dict | None = None):
    def find(bars: core.Bars, bos: core.Bos, cfg: core.Config):
        d, b, s = bos.direction, bos.break_index, bos.swing_index
        lo_i = max(s + 1, b - LEG_MAX)
        if b - lo_i < 1:
            return None
        seg_lo = bars.low[lo_i:b + 1] if d > 0 else bars.high[lo_i:b + 1]
        L = lo_i + (int(np.argmin(seg_lo)) if d > 0 else int(np.argmax(seg_lo)))
        ext = bars.low[L] if d > 0 else bars.high[L]
        j = None
        for k in range(b - 1, max(L - ORIGIN_BACK, 0) - 1, -1):
            opposite = (bars.close[k] < bars.open[k]) if d > 0 else (bars.close[k] > bars.open[k])
            if not opposite:
                continue
            near = (bars.low[k] <= ext + ORIGIN_TOL * atr[k]) if d > 0 else (bars.high[k] >= ext - ORIGIN_TOL * atr[k])
            if near:
                j = k
                break
        if j is None:
            _tick(stats, "no opposite candle at the origin")
            return None
        span = b - j
        if span < 1 or span > cfg.max_impulse_bars:
            _tick(stats, "span outside 1..max_impulse_bars")
            return None
        if mode in ("strict",):
            ok = False
            for k in range(j + 1, b + 1):
                body = (bars.close[k] - bars.open[k]) * d
                rng = bars.high[k] - bars.low[k]
                if body > 0 and body >= DISP_BODY_ATR * atr[j] and rng > 0 and body / rng >= DISP_BODY_RANGE:
                    ok = True
                    break
            if not ok:
                _tick(stats, "no displacement candle")
                return None
        if mode in ("origin_fvg", "strict"):
            gap = any(((bars.low[a + 2] > bars.high[a]) if d > 0 else (bars.high[a + 2] < bars.low[a]))
                      for a in range(j, b - 1))
            if not gap:
                _tick(stats, "no FVG in the displacement")
                return None
        _tick(stats, "valid")
        top, bot = float(bars.high[j]), float(bars.low[j])
        if top <= bot:
            return None
        return core.OrderBlock(d, j, top, bot, span, wick_top=top, wick_bottom=bot)
    return find


def _tick(stats, key):
    if stats is not None:
        stats[key] = stats.get(key, 0) + 1


@contextmanager
def strict_ob(mode: str, bars_df, stats=None):
    """Temporarily route smc_core.find_order_block (as called by research/engine)
    to the strict finder. smc_core.py itself is not modified."""
    bars = core.Bars.from_dataframe(bars_df[["open", "high", "low", "close"]])
    orig = core.find_order_block
    core.find_order_block = make_finder(mode, atr14(bars), stats)
    try:
        yield
    finally:
        core.find_order_block = orig
