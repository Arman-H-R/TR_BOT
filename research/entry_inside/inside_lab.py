# -*- coding: utf-8 -*-
"""
research/entry_inside/inside_lab.py - isolated experiment: a trade may only be
EXECUTED when the actual market execution price is inside the Order Block.

Nothing in smc_core.py / backtest.py / live_trade.py / configs is changed. Setups,
confirmation, invalidation, stops, RR, break-even, daily cap, one position at a
time, one trade per OB, Friday rule and the 4-150 pip stop band are each
version's own (research/engine.py, verified 1:1 against backtest.run).

Execution moments are candle closes - exactly when the live bot evaluates
(it acts on each new closed M5 candle). Execution price = market price at that
moment: buy at the ask (close + spread) + slippage, sell at the bid (close) -
slippage. No limit orders. Only closed candles are used -> no look-ahead and no
intrabar ambiguity for the entry itself.

  baseline  market at the signal candle's close (the original strategy)
  A_signal  same moment; executed only if the execution price is inside the OB,
            otherwise the setup is rejected
  B_wait    the signal is the setup's original trigger. From that close on, the
            setup stays eligible only while the ORIGINAL validity rules hold
            (age since the BOS <= ob_valid_bars; no close beyond the OB's far
            side). At each later close inside the session the bot checks the
            market price; it executes the first time the execution price is
            inside the OB (and the version's gates allow a trade). No new
            expiry rule is introduced.
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from research import engine as E  # noqa: E402
from research.v2 import params_from_config  # noqa: E402
from research.entry.entry_lab import VERSIONS  # noqa: E402  (v1 = v2 core + V1_CHANGES, verified)


def exec_price(m, p, j, d):
    return m.c[j] + (m.spread[j] if d > 0 else 0.0) + d * p.slip


def inside(px, bottom, top):
    return bottom <= px <= top


def run(df, version, mode, m=None, c=None, costs="real"):
    cfg = VERSIONS[version]
    m = m if m is not None else E.market(df)
    c = c if c is not None else E.candidates_fast(df, cfg)
    p = params_from_config(cfg, **E.COSTS[costs])
    sig = E.select(c, E.eligible(c, m, p))
    q = E.quality(sig, m, p) if len(sig) else np.zeros(0, int)
    n = len(m)
    sess = lambda j: (p.sess_start <= m.ny_min[j] < p.sess_end)
    trades, setups = [], []
    busy, used, day_count = -1, set(), {}
    for k, r in enumerate(sig.itertuples(index=False)):
        d, i = int(r.d), int(r.i)
        bottom, top = float(r.ob_bottom), float(r.ob_top)
        edge = top if d > 0 else bottom
        far = bottom if d > 0 else top
        sl = r.stop_edge - d * p.sl_buffer_pips * p.pip
        bi = i - int(r.age)
        info = dict(sig_i=i, d=d, signal_time=m.time[i], status=None)
        if r.ob_time in used:
            info["status"] = "ob already traded"
            setups.append(info)
            continue
        # ---- choose the execution candle
        cands = [i]
        if mode == "B_wait":
            for j in range(i + 1, n):
                if j - bi > cfg.ob_valid_bars:
                    break                                        # original expiry
                if (m.c[j] < far) if d > 0 else (m.c[j] > far):
                    break                                        # original invalidation
                cands.append(j)
        fb, fill, reason = None, None, "price never inside the OB while valid"
        for j in cands:
            if j < busy:
                reason = "position open"
                continue
            if j != i and not sess(j):
                continue
            if p.friday_close and m.ny_wd[j] == 4 and m.ny_min[j] >= p.friday_close:
                reason = "friday cut-off"
                continue
            px = exec_price(m, p, j, d)
            if mode != "baseline" and not inside(px, bottom, top):
                reason = "price outside the OB at execution" if mode == "A_signal" else reason
                continue
            day = m.ny_day[j]
            cap = p.max_per_day + (p.extra_q if q[k] >= p.good_q else 0)
            if day_count.get(day, 0) >= cap:
                reason = "daily cap"
                continue
            risk = (px - sl) * d
            if risk <= 0 or not (p.min_sl_pips <= risk / p.pip <= p.max_sl_pips):
                reason = "stop outside the 4-150 pip band"
                if mode != "B_wait":
                    break
                continue
            tp = px + d * p.rr * risk
            if p.stops_level and (abs(px - sl) < p.stops_level or abs(tp - px) < p.stops_level):
                reason = "broker stop level"
                continue
            fb, fill = j, px
            break
        if fb is None:
            info["status"] = reason
            setups.append(info)
            continue
        used.add(r.ob_time)
        day_count[m.ny_day[fb]] = day_count.get(m.ny_day[fb], 0) + 1
        # ---- exits: identical to research/engine.simulate
        risk = (fill - sl) * d
        tp = fill + d * p.rr * risk
        cur_sl, be_done, lock = sl, False, 0.0
        be_trig = fill + d * p.be_r * risk if p.be_r > 0 else None
        be_px = fill + d * p.be_cost_pips * p.pip
        exit_px, why, j = None, "END", n - 1
        for j in range(fb + 1, n):
            s = m.spread[j] if d < 0 else 0.0
            hi, lo = m.h[j] + s, m.l[j] + s
            if (lo <= cur_sl) if d > 0 else (hi >= cur_sl):
                why = "BE" if be_done else "SL"
                op = m.o[j] + s
                gap = p.gap_fill and ((op < cur_sl) if d > 0 else (op > cur_sl))
                exit_px = (op if gap else cur_sl) - d * p.slip
                break
            if (hi >= tp) if d > 0 else (lo <= tp):
                exit_px, why = tp, "TP"
                break
            if be_trig is not None and not be_done and ((hi >= be_trig) if d > 0 else (lo <= be_trig)):
                if (be_px - cur_sl) * d > 0:
                    cur_sl, be_done = be_px, True
            if p.friday_close and ((m.ny_wd[j] == 4 and m.ny_min[j] >= p.friday_close)
                                   or m.ny_wd[j] >= 5
                                   or (m.ny_day[j] - m.ny_day[fb] >= 3 and m.ny_wd[j] < m.ny_wd[fb])):
                exit_px, why = m.c[j] + (m.spread[j] if d < 0 else 0.0), "FRIDAY"
                break
            if p.close_session_end and not sess(j):
                exit_px, why = m.c[j] + (m.spread[j] if d < 0 else 0.0), "SESSION"
                break
        if exit_px is None:
            exit_px = m.c[n - 1] + (m.spread[n - 1] if d < 0 else 0.0)
        r_mult = (exit_px - fill) * d / risk - p.commission / (p.contract * risk)
        trades.append(dict(sig_i=i, i=fb, j=j, d=d, entry=fill, sl=sl, tp=tp, exit=exit_px, r=r_mult,
                           outcome=why, wait_bars=fb - i, risk_pips=risk / p.pip,
                           edge_dist=(fill - edge) * d,           # >0 beyond the zone, <=0 inside
                           in_zone=inside(fill, bottom, top), ob_bottom=bottom, ob_top=top))
        info.update(status="executed", exec_time=m.time[fb])
        setups.append(info)
        busy = j
    t = pd.DataFrame(trades)
    if len(t):
        t["entry_time"] = m.time[t.i.to_numpy()]
        t["exit_time"] = m.time[t.j.to_numpy()]
    return t, pd.DataFrame(setups)
