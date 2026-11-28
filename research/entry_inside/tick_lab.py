# -*- coding: utf-8 -*-
"""
research/entry_inside/tick_lab.py - inside-OB entry with intrabar price checks
from real broker ticks (MT5 bid/ask history, read-only).

For every setup the ORIGINAL strategy selects (research/engine select, v1/v2
rules untouched) the bot monitors the market while the setup is valid and
executes AT MARKET the first time the executable price is inside the OB:

  monitoring starts
    v1  when the setup is complete in real time: the touch candle's open if the
        liquidity sweep was already in closed candles, otherwise the first tick of
        the touch candle that trades through the liquidity level
    v2  at the close of the confirmation candle (v2 requires that close)
  monitoring stops (original rules only)
    a M5 close beyond the OB's far side, or age since the BOS > ob_valid_bars
  price checks
    every `poll` seconds (10, 20) or every tick (poll=0); executable price =
    last tick at/before the check: ask for a buy, bid for a sell, + slippage
  gates at the check moment: inside the NY session, Friday cut-off, one position
    at a time, daily cap, 4-150 pip stop band, broker stop level
  exits: ticks until the end of the entry candle, then research/engine's M5 exit
    rules (fixed 0.30 spread) from the next candle on
"""
from __future__ import annotations

import os
import sys
import time as _time
from datetime import timezone

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from research import engine as E  # noqa: E402
from research.v2 import params_from_config  # noqa: E402
from research.entry.entry_lab import VERSIONS, Liq  # noqa: E402

CACHE = os.path.join(ROOT, "data", "ticks_cache")
NS5 = 5 * 60 * 10**9


# --------------------------------------------------------------------------- #
# ticks (read-only MT5 history, cached per hour)
# --------------------------------------------------------------------------- #
def hour_path(h: pd.Timestamp) -> str:
    return os.path.join(CACHE, f"{h:%Y-%m-%d_%H}.npz")


def fetch_hours(hours, log_every=50):
    import MetaTrader5 as mt5
    os.makedirs(CACHE, exist_ok=True)
    todo = [h for h in hours if not os.path.exists(hour_path(h))]
    print(f"{len(hours)} hours needed, {len(todo)} to download", flush=True)
    if not todo:
        return
    if not mt5.initialize():
        raise SystemExit(f"MT5: {mt5.last_error()}")
    try:
        for k, h in enumerate(todo, 1):
            a = h.to_pydatetime().replace(tzinfo=timezone.utc)
            b = (h + pd.Timedelta(hours=1)).to_pydatetime().replace(tzinfo=timezone.utc)
            t = None
            for _ in range(5):
                t = mt5.copy_ticks_range("XAUUSD", a, b, mt5.COPY_TICKS_INFO)
                if t is not None:
                    break
                _time.sleep(1)
            if t is None:
                print("failed", h, mt5.last_error(), flush=True)
                continue
            np.savez_compressed(hour_path(h), t=np.asarray(t["time_msc"], np.int64),
                                bid=np.asarray(t["bid"], float), ask=np.asarray(t["ask"], float))
            if k % log_every == 0 or k == len(todo):
                print(f"  {k}/{len(todo)} hours", flush=True)
    finally:
        mt5.shutdown()


_H = {}


def ticks_between(a_ns: int, b_ns: int):
    """(time_ns, bid, ask) for a_ns <= t < b_ns from the hourly cache."""
    out_t, out_b, out_a = [], [], []
    h = pd.Timestamp(a_ns, tz="UTC").floor("h")
    while h.value < b_ns:
        if h not in _H:
            p = hour_path(h)
            if os.path.exists(p):
                z = np.load(p)
                _H[h] = (z["t"] * 10**6, z["bid"], z["ask"])
            else:
                _H[h] = None
        v = _H[h]
        if v is not None:
            t, bi, ak = v
            s = (t >= a_ns) & (t < b_ns)
            out_t.append(t[s]); out_b.append(bi[s]); out_a.append(ak[s])
        h += pd.Timedelta(hours=1)
    if not out_t:
        return np.zeros(0, np.int64), np.zeros(0), np.zeros(0)
    return np.concatenate(out_t), np.concatenate(out_b), np.concatenate(out_a)


# --------------------------------------------------------------------------- #
# setups and their monitoring windows
# --------------------------------------------------------------------------- #
def setups(df, version, m=None, c=None):
    cfg = VERSIONS[version]
    m = m if m is not None else E.market(df)
    c = c if c is not None else E.candidates_fast(df, cfg)
    p = params_from_config(cfg, **E.COSTS["real"])
    sig = E.select(c, E.eligible(c, m, p))
    sig = sig.assign(q=E.quality(sig, m, p))
    liq = Liq(df, cfg) if version == "v1" else None
    tns = m.time.asi8
    rows = []
    n = len(m)
    for r in sig.itertuples(index=False):
        d, i = int(r.d), int(r.i)
        bi = i - int(r.age)
        far = r.ob_bottom if d > 0 else r.ob_top
        last = min(bi + cfg.ob_valid_bars, n - 1)
        for j in range(i if version == "v1" else i + 1, last + 1):
            if (m.c[j] < far) if d > 0 else (m.c[j] > far):
                last = j                        # can still trade inside candle j, dead at its close
                break
        if version == "v1":
            start = tns[i]
            armed_closed = liq.armed_liquidity(r)
        else:
            start = tns[i] + NS5                # after the confirmation close
            armed_closed = True
        rows.append(dict(i=i, d=d, bi=bi, ob_time=r.ob_time, ob_bottom=float(r.ob_bottom),
                         ob_top=float(r.ob_top), stop_edge=float(r.stop_edge), lq_level=float(r.lq_level),
                         q=int(r.q), start=int(start), end=int(tns[last] + NS5),
                         armed_closed=bool(armed_closed)))
    return pd.DataFrame(rows), m, p, cfg


def needed_hours(*setup_frames):
    hrs = set()
    for s in setup_frames:
        for a, b in zip(s.start, s.end):
            h = pd.Timestamp(a, tz="UTC").floor("h")
            while h.value < b:
                hrs.add(h.tz_localize(None) if h.tzinfo is None else h)
                h += pd.Timedelta(hours=1)
    return sorted(hrs)


# --------------------------------------------------------------------------- #
# simulation
# --------------------------------------------------------------------------- #
def simulate(S, m, p, cfg, poll):
    tns = m.time.asi8
    n = len(m)
    trades, status = [], []
    busy_ns, used, day_count = -1, set(), {}
    for r in S.sort_values("start").itertuples(index=False):
        d = r.d
        st = dict(i=r.i, d=d, signal_time=m.time[r.i], status=None)
        if r.ob_time in used:
            st["status"] = "ob already traded"; status.append(st); continue
        a = max(r.start, busy_ns)
        if a >= r.end:
            st["status"] = "position open while valid"; status.append(st); continue
        t, bid, ask = ticks_between(a, r.end)
        if not len(t):
            st["status"] = "no tick data"; status.append(st); continue
        sl = r.stop_edge - d * p.sl_buffer_pips * p.pip
        # v1: the setup is only complete once liquidity is swept (closed candles or a tick in candle i)
        if not r.armed_closed:
            hit = np.flatnonzero((bid < r.lq_level) if d > 0 else (bid > r.lq_level))
            if not len(hit):
                st["status"] = "liquidity never swept in the touch candle"; status.append(st); continue
            k0 = hit[0]
            t, bid, ask = t[k0:], bid[k0:], ask[k0:]
        px_all = (ask if d > 0 else bid) + d * p.slip
        # check moments
        if poll > 0:
            step = poll * 10**9
            grid = np.arange((t[0] // step + 1) * step, t[-1] + step, step)
            idx = np.searchsorted(t, grid, side="right") - 1
            keep = idx >= 0
            idx, grid = idx[keep], grid[keep]
            first = np.r_[True, np.diff(idx) != 0]       # a check sees the latest tick before it
            cand, when = idx[first], grid[first]
        else:
            cand, when = np.arange(len(t)), t
        inside = (px_all[cand] >= r.ob_bottom) & (px_all[cand] <= r.ob_top)
        done = False
        reason = "price never inside the OB while valid"
        for kk in np.flatnonzero(inside):
            k, now = cand[kk], int(when[kk])
            j = int(np.searchsorted(tns, now, side="right") - 1)     # M5 candle of the check
            if not (p.sess_start <= m.ny_min[j] < p.sess_end):
                reason = "only inside outside the session"; continue
            if p.friday_close and m.ny_wd[j] == 4 and m.ny_min[j] >= p.friday_close:
                reason = "friday cut-off"; continue
            day = m.ny_day[j]
            cap = p.max_per_day + (p.extra_q if r.q >= p.good_q else 0)
            if day_count.get(day, 0) >= cap:
                reason = "daily cap"; continue
            fill = px_all[k]
            risk = (fill - sl) * d
            if risk <= 0 or not (p.min_sl_pips <= risk / p.pip <= p.max_sl_pips):
                reason = "stop outside the 4-150 pip band"; continue
            tp = fill + d * p.rr * risk
            if p.stops_level and (risk < p.stops_level or abs(tp - fill) < p.stops_level):
                reason = "broker stop level"; continue
            done = True
            break
        if not done:
            st["status"] = reason; status.append(st); continue
        used.add(r.ob_time)
        day_count[day] = day_count.get(day, 0) + 1
        be_trig = fill + d * p.be_r * risk if p.be_r > 0 else None
        be_px = fill + d * p.be_cost_pips * p.pip
        cur_sl, be_done = sl, False
        exit_px, why, exit_ns = None, "END", None
        # rest of the entry candle on ticks
        cend = tns[j] + NS5
        tt, bb, aa = ticks_between(int(t[k]) + 1, int(cend))
        for x in range(len(tt)):
            px = bb[x] if d > 0 else aa[x]                  # where the position would close
            if (px <= cur_sl) if d > 0 else (px >= cur_sl):
                exit_px, why, exit_ns = cur_sl - d * p.slip, ("BE" if be_done else "SL"), int(tt[x]); break
            if (px >= tp) if d > 0 else (px <= tp):
                exit_px, why, exit_ns = tp, "TP", int(tt[x]); break
            if be_trig is not None and not be_done and ((px >= be_trig) if d > 0 else (px <= be_trig)):
                if (be_px - cur_sl) * d > 0:
                    cur_sl, be_done = be_px, True
        jj = j
        if exit_px is None:                                  # then M5 candles, engine rules
            for jj in range(j + 1, n):
                s = m.spread[jj] if d < 0 else 0.0
                hi, lo = m.h[jj] + s, m.l[jj] + s
                if (lo <= cur_sl) if d > 0 else (hi >= cur_sl):
                    why = "BE" if be_done else "SL"
                    op = m.o[jj] + s
                    gap = (op < cur_sl) if d > 0 else (op > cur_sl)
                    exit_px = (op if gap else cur_sl) - d * p.slip
                    break
                if (hi >= tp) if d > 0 else (lo <= tp):
                    exit_px, why = tp, "TP"; break
                if be_trig is not None and not be_done and ((hi >= be_trig) if d > 0 else (lo <= be_trig)):
                    if (be_px - cur_sl) * d > 0:
                        cur_sl, be_done = be_px, True
                if p.friday_close and ((m.ny_wd[jj] == 4 and m.ny_min[jj] >= p.friday_close)
                                       or m.ny_wd[jj] >= 5
                                       or (m.ny_day[jj] - m.ny_day[j] >= 3 and m.ny_wd[jj] < m.ny_wd[j])):
                    exit_px, why = m.c[jj] + (m.spread[jj] if d < 0 else 0.0), "FRIDAY"; break
            if exit_px is None:
                exit_px = m.c[n - 1] + (m.spread[n - 1] if d < 0 else 0.0)
            exit_ns = int(tns[jj] + NS5)
        r_mult = (exit_px - fill) * d / risk - p.commission / (p.contract * risk)
        edge = r.ob_top if d > 0 else r.ob_bottom
        trades.append(dict(sig_i=r.i, entry_time=pd.Timestamp(int(t[k]), tz="UTC"),
                           exit_time=pd.Timestamp(exit_ns, tz="UTC"), d=d, entry=fill, sl=sl, tp=tp,
                           exit=exit_px, r=r_mult, outcome=why, risk_pips=risk / p.pip,
                           edge_dist=(fill - edge) * d, in_zone=True,
                           wait_min=(int(t[k]) - r.start) / 6e10, ob_bottom=r.ob_bottom, ob_top=r.ob_top))
        st.update(status="executed"); status.append(st)
        busy_ns = exit_ns
    return pd.DataFrame(trades), pd.DataFrame(status)
