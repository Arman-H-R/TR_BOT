# -*- coding: utf-8 -*-
"""
research/entry/entry_lab.py - isolated test bench for Order-Block ENTRY mechanisms.

Nothing here changes smc_core.py, backtest.py, live_trade.py or the baselines.
The setups (swing / BOS / OB / liquidity / pullback / quality) come unchanged
from research/engine.py (verified 1:1 against backtest.run). Only the ENTRY is
replaced; stop (OB far edge + sl_buffer), RR, break-even, daily cap, one
position at a time, one trade per OB, Friday rule and the 4-150 pip stop band
are the version's own rules.

Entry mechanisms (one order per setup, at its first eligible visit):
  close     market at the close of the touch candle (the bot today; baseline)
  touch     resting LIMIT at the OB entry edge, placed when the setup is ARMED
            before the touch candle opens (pullback age, session, quality and the
            liquidity sweep all known from closed candles). If the sweep happens
            inside the touch candle itself nothing could have been placed:
            touch      -> falls back to `close` for those
            touch_only -> skips them
  deep25 / deep50  limit 25 % / 50 % into the zone (armed the same way), kept
            for `wait` candles after the touch, cancelled if a candle closes
            beyond the OB's far side
  retest    the version's own confirmation on the touch candle (v2: close back
            outside the zone), then a LIMIT at the OB edge for `wait` candles
  hybrid    market at the close if the stop is <= 1.5 x the at-the-edge stop,
            otherwise the retest limit

Fill model (M5 BID candles, fixed spread s):
  buy limit L fills when ask low (low + s) <= L, at L, or at the open's ask if
  the candle opened below L; sell limit L fills when bid high >= L.
  `strict` = price must trade 0.05 THROUGH the limit (queue / partial-fill risk).
  Limits pay no slippage, market orders pay `slip`. Commission on both.
  Same-candle ambiguity after a limit fill: if the stop is inside the fill
  candle's range the trade is a full loss (worst case); no TP / BE in that candle.
"""
from __future__ import annotations

import bisect
import os
import sys
from dataclasses import replace

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import smc_core as core  # noqa: E402
from research import engine as E  # noqa: E402
from research.v2 import params_from_config  # noqa: E402
from research.final import V1_CHANGES  # noqa: E402

VERSIONS = {"v1": replace(core.Config(), **V1_CHANGES), "v2": core.Config()}


# --------------------------------------------------------------------------- #
# armed before the touch? (liquidity with closed candles only)
# --------------------------------------------------------------------------- #
class Liq:
    def __init__(self, df, cfg):
        self.bars = core.Bars.from_dataframe(df[["open", "high", "low", "close"]])
        self.k = cfg.swing_lookback
        self.highs, self.lows = core.find_swings(self.bars, self.k)
        self.hi_idx = [p[0] for p in self.highs]
        self.lo_idx = [p[0] for p in self.lows]
        self.cfg = cfg
        self.need = max(cfg.required_bars(), 200)
        self.time_index = {t: n for n, t in enumerate(self.bars.time.asi8)}

    def armed_liquidity(self, row) -> bool:
        """find_liquidity exactly as the tracker calls it, but with candles up to
        the one BEFORE the touch (upto = i - 1)."""
        cfg, k = self.cfg, self.k
        i = int(row.i) - 1
        oi = self.time_index.get(int(row.ob_time))
        if oi is None or i <= oi:
            return False
        wstart = i - self.need + 1
        lo_b = max(wstart, oi - cfg.lq_lookback_bars)
        top_b = i - k
        if row.d > 0:
            a, b = bisect.bisect_left(self.lo_idx, lo_b), bisect.bisect_right(self.lo_idx, top_b)
            ph, pl = [], self.lows[a:b]
        else:
            a, b = bisect.bisect_left(self.hi_idx, lo_b), bisect.bisect_right(self.hi_idx, top_b)
            ph, pl = self.highs[a:b], []
        ob = core.OrderBlock(int(row.d), oi, float(row.ob_top), float(row.ob_bottom), int(row.impulse))
        bos = core.Bos(int(row.d), int(row.i) - int(row.age), float(row.bos_level), 0)
        return core.find_liquidity(self.bars, ph, pl, ob, bos, i, cfg) is not None


# --------------------------------------------------------------------------- #
# orders -> trades
# --------------------------------------------------------------------------- #
def make_orders(sig, m, p, cfg, mech, wait, armed):
    """One order per selected setup. Returns a list of dicts."""
    out = []
    pip = p.pip
    for k, r in enumerate(sig.itertuples(index=False)):
        d = int(r.d)
        i = int(r.i)
        edge = r.ob_top if d > 0 else r.ob_bottom
        far = r.ob_bottom if d > 0 else r.ob_top
        sl = r.stop_edge - d * p.sl_buffer_pips * pip
        base = dict(k=k, sig_i=i, d=d, sl=sl, edge=edge, far=far, ob_time=r.ob_time,
                    ob_top=r.ob_top, ob_bottom=r.ob_bottom, q=r.q)
        at_edge_risk = (edge - sl) * d
        close_px = m.c[i] + (m.spread[i] if d > 0 else 0.0)
        close_risk = (close_px - sl) * d
        if mech == "close":
            out.append(dict(base, kind="market", bar=i))
        elif mech in ("touch", "touch_only", "deep25", "deep50"):
            if not armed[k]:
                if mech == "touch":
                    out.append(dict(base, kind="market", bar=i, fallback=True))
                continue
            depth = {"touch": 0.0, "touch_only": 0.0, "deep25": 0.25, "deep50": 0.5}[mech]
            lim = edge - d * depth * (r.ob_top - r.ob_bottom)
            last = i if depth == 0 else i + wait
            out.append(dict(base, kind="limit", price=lim, first=i, last=last))
        elif mech == "retest":
            out.append(dict(base, kind="limit", price=edge, first=i + 1, last=i + wait))
        elif mech == "hybrid":
            if close_risk <= 1.5 * at_edge_risk:
                out.append(dict(base, kind="market", bar=i))
            else:
                out.append(dict(base, kind="limit", price=edge, first=i + 1, last=i + wait))
        else:
            raise ValueError(mech)
    return out


def fill_of(o, m, p, j, strict):
    """Fill price if order o fills in candle j, else None."""
    d, L, s = o["d"], o["price"], m.spread[j]
    thr = 0.05 if strict else 0.0
    if d > 0:
        if m.o[j] + s <= L - thr:
            return m.o[j] + s
        return L if m.l[j] + s <= L - thr else None
    if m.o[j] >= L + thr:
        return m.o[j]
    return L if m.h[j] >= L + thr else None


def simulate(orders, m, p, strict=False):
    n = len(m)
    trades, busy, used, day_count = [], -1, set(), {}
    stats = dict(orders=len(orders), filled=0, not_filled=0, cancelled_invalid=0,
                 skipped_busy=0, skipped_band=0, same_bar_sl=0)
    sess = lambda j: (p.sess_start <= m.ny_min[j] < p.sess_end)
    for o in sorted(orders, key=lambda x: x.get("bar", x.get("first"))):
        d = o["d"]
        if o["ob_time"] in used:
            continue
        # ---- find the fill
        fill, fb, slip = None, None, 0.0
        if o["kind"] == "market":
            j = o["bar"]
            if j < busy:
                stats["skipped_busy"] += 1
                continue
            fill, fb, slip = m.c[j] + (m.spread[j] if d > 0 else 0.0) + d * p.slip, j, p.slip
        else:
            j0 = max(o["first"], busy)
            if j0 > o["last"]:
                stats["skipped_busy"] += 1
                continue
            for j in range(j0, min(o["last"], n - 1) + 1):
                if j > o["first"] and not sess(j):
                    break                                   # no fills outside the session
                if p.friday_close and m.ny_wd[j] == 4 and m.ny_min[j] >= p.friday_close:
                    break
                f = fill_of(o, m, p, j, strict)
                if f is not None:
                    fill, fb = f, j
                    break
                # the zone is dead once a candle closes beyond the far side
                if (m.c[j] < o["far"]) if d > 0 else (m.c[j] > o["far"]):
                    stats["cancelled_invalid"] += 1
                    break
            if fill is None:
                stats["not_filled"] += 1
                continue
        # ---- the version's own gates at the fill candle
        if p.friday_close and m.ny_wd[fb] == 4 and m.ny_min[fb] >= p.friday_close:
            continue
        day = m.ny_day[fb]
        cap = p.max_per_day + (p.extra_q if o["q"] >= p.good_q else 0)
        if day_count.get(day, 0) >= cap:
            continue
        risk = (fill - o["sl"]) * d
        if risk <= 0 or not (p.min_sl_pips <= risk / p.pip <= p.max_sl_pips):
            stats["skipped_band"] += 1
            continue
        tp = fill + d * p.rr * risk
        if p.stops_level and (abs(fill - o["sl"]) < p.stops_level or abs(tp - fill) < p.stops_level):
            continue
        used.add(o["ob_time"])
        day_count[day] = day_count.get(day, 0) + 1
        stats["filled"] += 1
        # ---- exits (same rules as research/engine.simulate)
        cur_sl, be_done, lock = o["sl"], False, 0.0
        be_trig = fill + d * p.be_r * risk if p.be_r > 0 else None
        be_px = fill + d * p.be_cost_pips * p.pip
        exit_px, why, j = None, "END", n - 1
        start = fb + 1
        if o["kind"] == "limit":                       # same-candle worst case
            s = m.spread[fb] if d < 0 else 0.0
            if (m.l[fb] + s <= cur_sl) if d > 0 else (m.h[fb] + s >= cur_sl):
                exit_px, why, j = cur_sl - d * p.slip, "SL", fb
                stats["same_bar_sl"] += 1
        if exit_px is None:
            for j in range(start, n):
                s = m.spread[j] if d < 0 else 0.0
                hi, lo = m.h[j] + s, m.l[j] + s
                if (lo <= cur_sl) if d > 0 else (hi >= cur_sl):
                    why = "BE" if be_done else "SL"
                    op = m.o[j] + s
                    gap = (op < cur_sl) if d > 0 else (op > cur_sl)
                    exit_px = (op if gap else cur_sl) - d * p.slip
                    break
                if (hi >= tp) if d > 0 else (lo <= tp):
                    exit_px, why = tp, "TP"
                    break
                if be_trig is not None and not be_done and ((hi >= be_trig) if d > 0 else (lo <= be_trig)):
                    if (be_px - cur_sl) * d > 0:
                        cur_sl, be_done = be_px, True
                if p.trail_start > 0:
                    bp = hi if d > 0 else lo
                    reached = (bp - fill) * d / risk
                    if reached >= p.trail_start:
                        lk = p.trail_start + int(reached - p.trail_start) - p.trail_gap
                        if lk > lock:
                            new = fill + d * lk * risk
                            if (new - cur_sl) * d > 0:
                                cur_sl, lock, be_done = new, lk, True
                if p.friday_close and ((m.ny_wd[j] == 4 and m.ny_min[j] >= p.friday_close)
                                       or m.ny_wd[j] >= 5
                                       or (m.ny_day[j] - m.ny_day[fb] >= 3 and m.ny_wd[j] < m.ny_wd[fb])):
                    exit_px, why = m.c[j] + (m.spread[j] if d < 0 else 0.0), "FRIDAY"
                    break
                if p.close_session_end and not (p.sess_start <= m.ny_min[j] < p.sess_end):
                    exit_px, why = m.c[j] + (m.spread[j] if d < 0 else 0.0), "SESSION"
                    break
            if exit_px is None:
                exit_px = m.c[n - 1] + (m.spread[n - 1] if d < 0 else 0.0)
        cost_r = p.commission / (p.contract * risk)
        r = (exit_px - fill) * d / risk - cost_r
        trades.append(dict(sig_i=o["sig_i"], i=fb, j=j, d=d, entry=fill, sl=o["sl"], tp=tp,
                           exit=exit_px, r=r, outcome=why, kind=o["kind"],
                           fallback=o.get("fallback", False), risk_pips=risk / p.pip,
                           edge_dist=(fill - o["edge"]) * d,     # >0: beyond the zone (late)
                           in_zone=bool(((fill - o["edge"]) * d <= 0)
                                        and ((fill - o["far"]) * d >= 0)),
                           at_edge_risk_pips=(o["edge"] - o["sl"]) * d / p.pip))
        busy = j
    t = pd.DataFrame(trades)
    if len(t):
        t["entry_time"] = m.time[t.i.to_numpy()]
        t["exit_time"] = m.time[t.j.to_numpy()]
    return t, stats


def run_version(df, name, mech, wait=6, strict=False, costs="real", m=None, cache=None):
    cfg = VERSIONS[name]
    m = m if m is not None else E.market(df)
    key = (name, len(df), str(df.index[0]))
    if cache is not None and key in cache:
        c, liq = cache[key]
    else:
        c = E.candidates_fast(df, cfg)
        liq = Liq(df, cfg)
        if cache is not None:
            cache[key] = (c, liq)
    p = params_from_config(cfg, **E.COSTS[costs])
    pe = p
    if mech in ("touch", "touch_only", "deep25", "deep50"):
        pe = replace(p, confirm="none")            # an order resting at the zone cannot wait for the close
    ok = E.eligible(c, m, pe)
    sig = E.select(c, ok)
    if not len(sig):
        return pd.DataFrame(), {}
    sig = sig.assign(q=E.quality(sig, m, p))
    armed = np.array([liq.armed_liquidity(r) for r in sig.itertuples(index=False)]) \
        if mech in ("touch", "touch_only", "deep25", "deep50") else np.ones(len(sig), bool)
    orders = make_orders(sig, m, p, cfg, mech, wait, armed)
    t, st = simulate(orders, m, p, strict=strict)
    st["setups"] = len(sig)
    st["armed_share"] = float(armed.mean())
    return t, st
