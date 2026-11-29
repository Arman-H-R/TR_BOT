# -*- coding: utf-8 -*-
"""
v2 with a 1-minute confirmation instead of the 5-minute one (research only).

Everything is v2 (setups, session, quality, stop, RR, break-even, Friday rule,
daily cap, one position, one trade per OB, 4-150 pip band). Only the
confirmation changes:
  original : the M5 touch candle must CLOSE back outside the OB -> market at that close
  this test: inside the M5 touch candle, the first M1 candle that closes back
             outside the OB after the touch (and after the liquidity sweep, if the
             sweep happens inside that candle) -> market at that M1 close
             (buy at ask, sell at bid, + slippage). No M1 confirmation within the
             touch candle = the visit is spent, exactly as v2 treats a failed close.
M1 candles are built from real broker ticks (bid), last 12 months.
Exits: ticks to the end of the M5 touch candle, then the engine's M5 rules.
"""
from __future__ import annotations

import os
import sys
from dataclasses import replace

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from research import engine as E  # noqa: E402
from research.v2 import params_from_config  # noqa: E402
from research.entry.entry_lab import VERSIONS, Liq  # noqa: E402
from research.entry_inside import tick_lab as T  # noqa: E402
from research.entry_inside.run_inside import load, block, OUT  # noqa: E402

NS1 = 60 * 10**9


def m1_trigger(row, m, armed_closed, single=False):
    """(entry_ns, fill) of the first M1 close back outside the zone, or a reason."""
    d = int(row.d)
    edge = row.ob_top if d > 0 else row.ob_bottom
    a = int(m.time.asi8[row.i])
    t, bid, ask = T.ticks_between(a, a + T.NS5)
    if not len(t):
        return None, "no tick data"
    touch = np.flatnonzero((bid <= edge) if d > 0 else (bid >= edge))
    if not len(touch):
        return None, "no touch on ticks"
    ready = t[touch[0]]
    if not armed_closed:
        sw = np.flatnonzero((bid < row.lq_level) if d > 0 else (bid > row.lq_level))
        if not len(sw):
            return None, "liquidity not swept"
        ready = max(ready, t[sw[0]])
    for k in range(5):
        end = a + (k + 1) * NS1
        if end <= ready:
            continue                                   # this minute closed before the setup was complete
        s = np.flatnonzero(t < end)
        if not len(s):
            continue
        last = s[-1]
        close_bid = bid[last]
        if (close_bid > edge) if d > 0 else (close_bid < edge):
            return (end, ask[last] if d > 0 else bid[last]), "ok"
        if single:
            return None, "touch-minute close not back outside the OB"
    return None, "no M1 close back outside the OB"


def simulate(sig, q, trig, m, p, month_stop_pct=None, risk_pct=1.0):
    """Trades for selected signals `sig` (column cix = key into `trig`), entering
    at the M1 trigger (entry_ns, price) and exiting on ticks, then M5 candles.

    month_stop_pct (e.g. 7.0): monthly loss stop. Once the closed trades of a
    calendar month (UTC, by entry time) have lost that % of the balance at the
    start of the month (risk_pct % risk per trade, compounded), no new trade is
    opened until the next month. None = off (the original behaviour)."""
    tns = m.time.asi8
    n = len(m)
    trades, busy_ns, used, day_count = [], -1, set(), {}
    month_eq = {}                                   # "YYYY-MM" -> equity / month-start equity
    for k_, r in enumerate(sig.itertuples(index=False)):
        d, i = int(r.d), int(r.i)
        ent_ns, px = trig[r.cix]
        if r.ob_time in used or ent_ns < busy_ns:
            continue
        month = pd.Timestamp(ent_ns, tz="UTC").strftime("%Y-%m")
        if month_stop_pct is not None and month_eq.get(month, 1.0) <= 1 - month_stop_pct / 100:
            continue                                # monthly loss stop hit: wait for next month
        if p.friday_close and m.ny_wd[i] == 4 and m.ny_min[i] >= p.friday_close:
            continue
        day = m.ny_day[i]
        cap = p.max_per_day + (p.extra_q if q[k_] >= p.good_q else 0)
        if day_count.get(day, 0) >= cap:
            continue
        buf = getattr(r, "sl_buf_pips", p.sl_buffer_pips)      # per-signal (ATR research) or fixed
        sl = r.stop_edge - d * buf * p.pip
        fill = px + d * p.slip
        risk = (fill - sl) * d
        if risk <= 0 or not (getattr(r, "min_sl", p.min_sl_pips) <= risk / p.pip <= p.max_sl_pips):
            continue
        tp = fill + d * p.rr * risk
        if p.stops_level and (risk < p.stops_level or abs(tp - fill) < p.stops_level):
            continue
        used.add(r.ob_time)
        day_count[day] = day_count.get(day, 0) + 1
        be_trig = fill + d * p.be_r * risk
        be_px = fill + d * p.be_cost_pips * p.pip
        cur_sl, be_done, exit_px, why_x, exit_ns = sl, False, None, "END", None
        tt, bb, aa = T.ticks_between(ent_ns, int(tns[i]) + T.NS5)
        for x in range(len(tt)):
            pxx = bb[x] if d > 0 else aa[x]
            if (pxx <= cur_sl) if d > 0 else (pxx >= cur_sl):
                exit_px, why_x, exit_ns = cur_sl - d * p.slip, ("BE" if be_done else "SL"), int(tt[x]); break
            if (pxx >= tp) if d > 0 else (pxx <= tp):
                exit_px, why_x, exit_ns = tp, "TP", int(tt[x]); break
            if p.be_r > 0 and not be_done and ((pxx >= be_trig) if d > 0 else (pxx <= be_trig)) and (be_px - cur_sl) * d > 0:
                cur_sl, be_done = be_px, True
        jj = i
        if exit_px is None:
            for jj in range(i + 1, n):
                s = m.spread[jj] if d < 0 else 0.0
                hi, lo = m.h[jj] + s, m.l[jj] + s
                if (lo <= cur_sl) if d > 0 else (hi >= cur_sl):
                    why_x = "BE" if be_done else "SL"
                    op = m.o[jj] + s
                    exit_px = (op if ((op < cur_sl) if d > 0 else (op > cur_sl)) else cur_sl) - d * p.slip
                    break
                if (hi >= tp) if d > 0 else (lo <= tp):
                    exit_px, why_x = tp, "TP"; break
                if p.be_r > 0 and not be_done and ((hi >= be_trig) if d > 0 else (lo <= be_trig)) and (be_px - cur_sl) * d > 0:
                    cur_sl, be_done = be_px, True
                if p.friday_close and ((m.ny_wd[jj] == 4 and m.ny_min[jj] >= p.friday_close) or m.ny_wd[jj] >= 5
                                       or (m.ny_day[jj] - m.ny_day[i] >= 3 and m.ny_wd[jj] < m.ny_wd[i])):
                    exit_px, why_x = m.c[jj] + (m.spread[jj] if d < 0 else 0.0), "FRIDAY"; break
            if exit_px is None:
                exit_px = m.c[n - 1]
            exit_ns = int(tns[jj] + T.NS5)
        r_mult = (exit_px - fill) * d / risk - p.commission / (p.contract * risk)
        edge = r.ob_top if d > 0 else r.ob_bottom
        trades.append(dict(entry_time=pd.Timestamp(ent_ns, tz="UTC"), d=d, entry=fill, sl=sl, tp=tp, exit=exit_px,
                           r=r_mult, outcome=why_x, risk_pips=risk / p.pip, edge_dist=(fill - edge) * d,
                           in_zone=bool((fill - edge) * d <= 0), m5_close_confirms=bool(
                               (m.c[i] > edge) if d > 0 else (m.c[i] < edge))))
        month_eq[month] = month_eq.get(month, 1.0) * (1 + risk_pct / 100 * r_mult)
        busy_ns = exit_ns
    return pd.DataFrame(trades)


def needed(c, ok, m):
    hrs = set()
    for i in c.i[ok]:
        h = pd.Timestamp(int(m.time.asi8[i]), tz="UTC").floor("h")
        hrs.add(h)
        hrs.add((pd.Timestamp(int(m.time.asi8[i]) + T.NS5, tz="UTC")).floor("h"))
    return sorted(hrs)


SINGLE = "single" in sys.argv
TAG = "m1_touch_minute" if SINGLE else "m1_confirm"


def main():
    df = load()
    m = E.market(df)
    a = df.index[-1] - pd.DateOffset(months=12)
    cfg = VERSIONS["v2"]
    p = params_from_config(cfg, **E.COSTS["real"])
    c = E.candidates_fast(df, cfg)
    base_ok = E.eligible(c, m, replace(p, confirm="none")) & (m.time[c.i.to_numpy()] >= a - pd.Timedelta(days=3))
    T.fetch_hours(needed(c, base_ok, m))
    liq = Liq(df, cfg)
    trig, why = {}, {}
    for r in c[base_ok].itertuples(index=True):
        armed = liq.armed_liquidity(r)
        res, reason = m1_trigger(r, m, armed, single=SINGLE)
        why[r.Index] = reason
        if res is not None:
            trig[r.Index] = res
    m1ok = np.array([ix in trig for ix in c.index])
    sig = E.select(c.assign(cix=c.index), base_ok & m1ok)
    q = E.quality(sig, m, p)
    t = simulate(sig, q, trig, m, p)
    t = t[t.entry_time >= a]
    t.to_csv(os.path.join(OUT, f"trades_v2_{TAG}.csv"), index=False)
    s = pd.DataFrame({"status": pd.Series(why)})
    base = pd.read_csv(os.path.join(OUT, "trades_v2_baseline.csv"), parse_dates=["entry_time"])
    rows = []
    for name, tt_ in (("v2 original (M5 close)", base), ("v2 " + TAG, t)):
        tt_ = tt_.assign(in_zone=tt_.get("in_zone", False))
        mon = tt_.entry_time.dt.strftime("%Y-%m")
        for mo in sorted(mon.unique()):
            b = block(tt_[mon == mo], pd.DataFrame({"status": []}))
            rows.append(dict(version=name, month=mo, **{k: b[k] for k in ("trades", "wins", "losses", "win %", "R",
                                                                           "avg R", "PF", "return %", "max DD %",
                                                                           "avg entry dist $", "avg SL pips")}))
        b = block(tt_, pd.DataFrame({"status": []}))
        rows.append(dict(version=name, month="TOTAL 12m", **{k: b[k] for k in ("trades", "wins", "losses", "win %", "R",
                                                                               "avg R", "PF", "return %", "max DD %",
                                                                               "avg entry dist $", "avg SL pips")}))
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(OUT, f"v2_{TAG}_monthly.csv"), index=False)
    pd.set_option("display.width", 250)
    print(out.to_string(index=False))
    print("touch candles checked:", int(base_ok.sum()), "| outcome:", s.status.value_counts().to_dict())
    print("M1 trades where the M5 close would ALSO have confirmed:", int(t.m5_close_confirms.sum()), "of", len(t))


if __name__ == "__main__":
    main()
