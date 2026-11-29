# -*- coding: utf-8 -*-
"""
test_rules.py - unit tests for the rules added in v2 (no MT5 needed).

    python -m pytest tests/test_rules.py -q

  * Friday cut-off and the "carried over a weekend" rule
  * the higher-timeframe trend has no look-ahead and the live path (broker H1
    candles) equals the backtest path (H1 resampled from M5)
  * position state: the live bot rebuilds risk / break-even / trail state of an
    open position after a restart, and does not depend on Config.rr
  * the step trail and break-even, live (tick price) vs backtest (candle range)
  * gap fills: a candle opening beyond the stop fills at the open
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from dataclasses import replace
from datetime import datetime, time, timezone
from types import SimpleNamespace

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import backtest  # noqa: E402
import live_trade  # noqa: E402
import smc_core as core  # noqa: E402


def ts(s):
    return pd.Timestamp(s, tz="America/New_York").tz_convert("UTC")


# --------------------------------------------------------------------------- #
def test_friday_cutoff():
    cfg = replace(core.Config(), friday_close=time(16, 0))
    assert not core.friday_cutoff(ts("2026-11-13 15:55"), cfg)        # Friday before
    assert core.friday_cutoff(ts("2026-11-13 16:00"), cfg)            # Friday at
    assert core.friday_cutoff(ts("2026-11-14 10:00"), cfg)            # Saturday
    assert not core.friday_cutoff(ts("2026-11-16 08:00"), cfg)        # Monday, no entry info
    # a position from Thursday still open on Monday was carried over the weekend
    assert core.friday_cutoff(ts("2026-11-16 08:00"), cfg, entry_ts=ts("2026-11-12 10:00"))
    # Monday -> Thursday of the same week is not
    assert not core.friday_cutoff(ts("2026-11-19 10:00"), cfg, entry_ts=ts("2026-11-16 10:00"))
    off = core.Config()
    off.friday_close = None
    assert not core.friday_cutoff(ts("2026-11-13 16:30"), off)


def _m5(n=3000, seed=3):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2026-01-05 00:00", periods=n, freq="5min", tz="UTC")
    c = 2000 + np.cumsum(rng.normal(0, 1, n))
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) + rng.random(n)
    l = np.minimum(o, c) - rng.random(n)
    return pd.DataFrame(dict(open=o, high=h, low=l, close=c), index=idx)


def test_trend_live_equals_backtest_and_no_lookahead():
    df = _m5()
    cfg = replace(core.Config(), trend_filter="H1")
    full = core.trend_series(df.index, df.close.to_numpy(), cfg)
    # live: broker H1 candles = the M5 candles resampled, only CLOSED ones
    h1 = df.close.resample("1h", label="left", closed="left").last().dropna()
    for k in (400, 1234, 2999):
        now_open = df.index[k]
        closed = h1[h1.index + pd.Timedelta("1h") <= df.index[-1]]
        live = core.trend_from_htf(closed.index, closed.to_numpy(), df.index[:k + 1], cfg)
        assert live[-1] == full[k]
        # no look-ahead: changing everything after candle k leaves trend[k] alone
        df2 = df.copy()
        df2.iloc[k + 1:, :] = df2.iloc[k + 1:, :] * 1.5
        again = core.trend_series(df2.index, df2.close.to_numpy(), cfg)
        assert again[k] == full[k], now_open


# --------------------------------------------------------------------------- #
def _position(**kw):
    base = dict(ticket=11, type=0, price_open=2000.0, sl=1995.0, tp=2020.0,
                comment="smc r=5.00", time=0, symbol="XAUUSD", volume=0.1, magic=1)
    base.update(kw)
    return SimpleNamespace(**base)


def test_position_state_survives_restart_and_rr_change():
    live_trade.mt5 = SimpleNamespace(POSITION_TYPE_BUY=0)
    cfg = core.Config()
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "state.json")
        st = live_trade.PositionState(path)
        st.remember(11, 5.0, 4.0, 2000.0)
        st2 = live_trade.PositionState(path)            # "restart"
        pos = _position(sl=2000.2, tp=2020.0)           # already at break-even
        assert st2.risk(pos, cfg) == 5.0
        cfg.rr = 6.0                                    # TP-based guess would now say 3.33
        assert st2.risk(pos, cfg) == 5.0
        # no file entry -> the order comment
        st3 = live_trade.PositionState(os.path.join(d, "none.json"))
        assert st3.risk(_position(ticket=99, comment="smc r=2.50"), cfg) == 2.5
        # neither -> legacy TP / rr
        assert abs(st3.risk(_position(ticket=98, comment="smc"), cfg) - 20.0 / 6.0) < 1e-9
        st2.forget_except([])
        assert json.load(open(path)) == {}


def test_trade_from_position_reads_be_and_trail():
    cfg = replace(core.Config(), trail_steps=True)
    risk = 5.0
    fresh = live_trade.trade_from_position(1, 2000.0, 1995.0, 2020.0, risk, cfg)
    assert not fresh.be_done and fresh.trail_r == 0
    be = live_trade.trade_from_position(1, 2000.0, 2000.2, 2020.0, risk, cfg)
    assert be.be_done and be.trail_r == 0
    tr = live_trade.trade_from_position(1, 2000.0, 2005.0, 2020.0, risk, cfg)
    assert tr.be_done and abs(tr.trail_r - 1.0) < 1e-9
    # price at +2.5R on a restarted position at break-even -> trail to +1R
    assert core.apply_trailing(be, high=2012.5, low=2012.5, cfg=cfg)
    assert abs(be.sl - 2005.0) < 1e-9
    # and nothing moves again at the same price
    assert not core.apply_trailing(be, high=2012.5, low=2012.5, cfg=cfg)
    # sell side
    s = live_trade.trade_from_position(-1, 2000.0, 2004.0, 1980.0, 4.0, cfg)
    assert not core.apply_breakeven(s, high=1996.0, low=1996.0)   # +1R: not yet (BE at 2R)
    assert core.apply_breakeven(s, high=1992.0, low=1992.0)       # +2R
    assert abs(s.sl - (2000.0 - 0.2)) < 1e-9


def _forced_signal_run(df, cfg, at, sl, monkeypatch, **kw):
    """backtest.run() with the tracker replaced by one that fires a BUY at candle `at`."""
    t_at = df.index[at]

    def fake_update(self, bars, require_session=True, trend=0):
        if bars.time[-1] != t_at:
            return None
        ob = core.OrderBlock(1, len(bars) - 2, sl + 0.4, sl + 0.1, 1)
        bos = core.Bos(1, len(bars) - 3, sl + 1, len(bars) - 3)
        lq = core.Liquidity(sl + 0.5, 2, len(bars) - 4, "pullback")
        return core.Signal(time=t_at, direction=1, touch_price=sl + 0.4, sl=sl, ob=ob, bos=bos,
                           lq=lq, impulse_bars=1, pullback_bars=5, ob_time=df.index[at - 1])
    monkeypatch.setattr(core.SetupTracker, "update", fake_update)
    trades, _, _ = backtest.run(df, cfg, spread=0.0, balance=10000, require_session=False, **kw)
    return trades


def test_gap_fill_in_backtest(monkeypatch):
    """A long whose stop is jumped over by the next candle's open exits at that open."""
    n = 400
    idx = pd.date_range("2026-01-05 13:00", periods=n, freq="5min", tz="UTC")
    c = np.full(n, 100.0)
    df = pd.DataFrame(dict(open=c, high=c + 0.05, low=c - 0.05, close=c), index=idx)
    at = 300
    df.iloc[at + 2] = [97.0, 97.1, 96.9, 97.0]           # gaps 2.0 below a 98.0 stop
    cfg = core.Config()
    cfg.min_sl_pips = 1.0
    gap = _forced_signal_run(df, cfg, at, 98.0, monkeypatch)
    assert len(gap) == 1 and gap[0].exit == 97.0 and abs(gap[0].r + 1.5) < 1e-9
    old = _forced_signal_run(df, cfg, at, 98.0, monkeypatch, gap_fill=False)
    assert old[0].exit == 98.0 and abs(old[0].r + 1.0) < 1e-9


def test_friday_close_in_backtest(monkeypatch):
    """An open position is flattened at the Friday cut-off, not carried over."""
    idx = pd.date_range("2026-11-12 22:00", periods=400, freq="5min", tz="UTC")   # Thu 17:00 NY
    c = np.full(len(idx), 100.0)
    df = pd.DataFrame(dict(open=c, high=c + 0.05, low=c - 0.05, close=c), index=idx)
    cfg = core.Config()
    cfg.min_sl_pips = 1.0
    cfg.friday_close = time(16, 0)
    tr = _forced_signal_run(df, cfg, 220, 98.0, monkeypatch)                    # Fri 11:20 NY
    assert len(tr) == 1 and tr[0].outcome == "FRIDAY"
    assert tr[0].exit_time == ts("2026-11-13 16:00")


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__, "-q"]))


def test_server_offset_needs_a_live_tick(monkeypatch):
    """A frozen (stale) quote must not set the server clock; a moving one does."""
    import time as _t
    now = _t.time()
    monkeypatch.setattr(live_trade._time, "sleep", lambda s: None)
    # frozen quote, one hour old -> falls back (the 2026-11-18 start-up bug gave UTC-1)
    frozen = SimpleNamespace(time=int(now - 3600), time_msc=1)
    live_trade.mt5 = SimpleNamespace(symbol_info_tick=lambda s: frozen)
    assert live_trade.server_utc_offset("XAUUSD", fallback=0.0, wait=0.01) == 0.0
    # moving quote on a UTC+2 server
    seq = iter(range(10 ** 6))
    live_trade.mt5 = SimpleNamespace(symbol_info_tick=lambda s: SimpleNamespace(
        time=int(_t.time() + 7200), time_msc=next(seq)))
    assert live_trade.server_utc_offset("XAUUSD", wait=5) == 2.0


# --------------------------------------------------------------------------- #
# one trade per setup, ever (the 2026-11-23 / 11-24 double entries of an old build)
def _signal(ob_time, side=1, bottom=3625.18, top=3627.53):
    return SimpleNamespace(time=pd.Timestamp("2026-11-23 13:25", tz="UTC"), direction=side,
                           side="BUY" if side > 0 else "SELL",
                           ob=SimpleNamespace(bottom=bottom, top=top),
                           ob_time=pd.Timestamp(ob_time, tz="UTC"))


def test_setup_ledger_blocks_a_setup_after_restart():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "traded_setups.csv")
        first = _signal("2026-11-23 07:35", side=-1)
        led = live_trade.SetupLedger(path)
        assert not led.seen(first)
        led.add(first)                                     # signalled -> stopped out
        again = live_trade.SetupLedger(path)               # bot restarted
        assert again.seen(first)                           # same setup: blocked
        # same zone, but its candle time computed differently: still blocked
        assert again.seen(_signal("2026-11-23 07:40", side=-1))
        # a different order block (other candle, other zone): allowed
        assert not again.seen(_signal("2026-11-23 12:20", side=+1, bottom=3612.72, top=3615.20))
        assert not again.seen(_signal("2026-11-24 08:25", side=+1, bottom=3607.39, top=3616.72))
        # dry run: memory only, no file
        dry = live_trade.SetupLedger(None)
        dry.add(first)
        assert dry.seen(first)


def test_tracker_never_signals_the_same_order_block_twice():
    """Real broker candles through the live tracker, candle by candle: every
    order block (time and zone) produces at most one signal."""
    import pytest
    path = os.path.join(os.path.dirname(HERE), "data", "XAUUSD_M5_to_2026-11-25b.csv")
    if not os.path.exists(path):
        pytest.skip("no data/XAUUSD_M5_to_2026-11-25b.csv")
    df = pd.read_csv(path)
    df["time"] = pd.to_datetime(df.time, utc=True)
    df = df.set_index("time")[["open", "high", "low", "close"]].iloc[-25000:]
    cfg = core.Config()
    bars = core.Bars.from_dataframe(df)
    need = max(cfg.required_bars(), 200)
    tr = core.SetupTracker(cfg)
    tr.prime(bars.window(0, need))
    times, zones = [], []
    for i in range(need, len(bars)):
        s = tr.update(bars.window(i - need + 1, i + 1), require_session=False)
        if s is not None:
            times.append(str(s.ob_time))
            zones.append((s.side, round(s.ob.bottom, 2), round(s.ob.top, 2)))
    assert len(times) > 20
    assert len(times) == len(set(times))
    assert len(zones) == len(set(zones))


# --------------------------------------------------------------------------- #
# v2.5.0: Config.ob_require_fvg (demo candidate, off = v2)
def _bars(rows):
    idx = pd.date_range("2026-01-05 14:00", periods=len(rows), freq="5min", tz="UTC")
    return core.Bars.from_dataframe(pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx))


# buy leg: 0 bull, 1 bearish OB (high 101), 2-4 bull, break at 4
BUY = [(99.0, 100.5, 98.8, 100.2), (100.2, 101.0, 99.5, 99.8), (99.8, 102.5, 99.7, 102.3),
       (102.3, 104.0, 102.0, 103.8), (103.8, 106.0, 103.6, 105.9)]


def test_fvg_rule_bull_and_bear():
    b = _bars(BUY)
    assert core.has_fvg_after(b, 1, 4, +1)            # low[3] 102.0 > high[1] 101.0
    assert not core.has_fvg_after(b, 1, 2, +1)        # OB+2 after the break: unknown -> no
    gap_filled = [list(r) for r in BUY]
    gap_filled[3][2] = 100.9                          # low[3] below high[1]
    assert not core.has_fvg_after(_bars(gap_filled), 1, 4, +1)
    # mirror image for a sell: high[OB+2] < low[OB]
    sell = [(-o, -lo, -hi, -c) for o, hi, lo, c in BUY]
    assert core.has_fvg_after(_bars(sell), 1, 4, -1)
    sell[3] = (sell[3][0], -100.9, sell[3][2], sell[3][3])
    assert not core.has_fvg_after(_bars(sell), 1, 4, -1)


def test_ob_require_fvg_off_is_v2_on_drops_obs_without_gap():
    bos = core.Bos(+1, 4, 104.0, 4)
    off, on = core.Config(), replace(core.Config(), ob_require_fvg=True)
    assert off.ob_require_fvg is False
    ob = core.find_order_block(_bars(BUY), bos, off)
    assert ob is not None and ob.index == 1
    same = core.find_order_block(_bars(BUY), bos, on)
    assert same is not None and (same.index, same.top, same.bottom) == (ob.index, ob.top, ob.bottom)
    no_gap = [list(r) for r in BUY]
    no_gap[3][2] = 100.9
    assert core.find_order_block(_bars(no_gap), bos, off) is not None
    assert core.find_order_block(_bars(no_gap), bos, on) is None
    # candles after the break never change the answer (no look-ahead)
    later = BUY + [(105.9, 106.0, 90.0, 91.0)] * 3
    assert core.find_order_block(_bars(later), bos, on).index == 1


def test_set_option_and_final_robot_identity():
    cfg = core.Config().apply_overrides(["ob_require_fvg=true", "rr=3", "min_quality=2",
                                         "friday_close=off", "session_tz=UTC"])
    assert cfg.ob_require_fvg is True and cfg.rr == 3.0 and cfg.min_quality == 2
    assert cfg.friday_close is None and cfg.session_tz == "UTC"
    import pytest
    with pytest.raises(SystemExit):
        core.Config().apply_overrides(["no_such_field=1"])
    # the final robot (live_trade_m1.py): own identity, break-even 1.5R to the exact entry
    import live_trade_m1
    a = live_trade.parse_args(live_trade_m1.DEFAULTS + ["--risk", "1", "--demo-only"])
    assert a.magic == 777002 and a.risk == 1.0 and a.demo_only
    f = core.Config().apply_overrides(a.set)
    assert f.be_trigger_r == 1.5 and f.be_cost_pips == 0.0 and f.ob_require_fvg is False
    v2 = live_trade.parse_args([])
    assert v2.magic == 777001
    for k in ("journal", "setups", "state", "log"):          # nothing shared with v2
        assert getattr(a, k) != getattr(v2, k)


# --------------------------------------------------------------------------- #
def test_monthly_loss_stop_live(monkeypatch):
    """live_trade_m1: the month's closed P&L of OUR magic vs the month-start
    balance (balance now minus every deal this month, deposits and other bots
    included); deals before the 1st (server clock -> UTC) do not count."""
    import live_trade_m1 as LM
    srv = 2.0                                                  # server clock = UTC+2

    def deal(utc, magic, profit, comm=0.0):
        t = int((pd.Timestamp(utc, tz="UTC") + pd.Timedelta(hours=srv)).timestamp())
        return SimpleNamespace(time=t, magic=magic, profit=profit, commission=comm, swap=0.0, fee=0.0)

    deals = [deal("2026-10-31 23:30", 777002, -500.0),          # last month: ignored
             deal("2026-11-02 10:00", 0, 1000.0),               # deposit this month
             deal("2026-11-03 15:00", 777002, -300.0, -5.0),
             deal("2026-11-04 15:00", 777001, 200.0),           # the other bot
             deal("2026-11-05 15:00", 777002, -400.0, -5.0)]
    balance = 10000.0 + 1000 - 305 + 200 - 405                  # month started at 10,000
    monkeypatch.setattr(LM.mt5, "history_deals_get", lambda a, b: deals, raising=False)
    monkeypatch.setattr(LM.mt5, "account_info", lambda: SimpleNamespace(balance=balance), raising=False)
    now = datetime(2026, 11, 6, 12, tzinfo=timezone.utc)
    pnl, bal0 = LM.month_result(777002, srv, now)
    assert round(pnl, 2) == -710.0 and round(bal0, 2) == 10000.0
    assert LM.month_stopped(777002, srv, now, 7.0) is True      # -7.1 % <= -7 %
    assert LM.month_stopped(777002, srv, now, 8.0) is False
    assert LM.month_stopped(777002, srv, now, 0) is False       # 0 = off
    # --month-stop is taken out before live_trade's own parser sees it
    seen = {}
    monkeypatch.setattr(LM.LT, "main", lambda argv: seen.setdefault("argv", argv) and 0)
    LM.main(["--month-stop", "5", "--risk", "1"])
    assert LM.MONTH_STOP_PCT == 5.0 and "--month-stop" not in seen["argv"]
    LM.MONTH_STOP_PCT = 7.0


def test_monthly_loss_stop_backtest():
    """m1_confirm.simulate: after the month's compounded result reaches -7 %,
    later signals that month are skipped; the next month trades again."""
    from research.entry_inside import m1_confirm as M1
    from research.entry_inside import tick_lab as T
    n = 40 * 24 * 12
    idx = pd.date_range("2026-01-01", periods=n, freq="5min", tz="UTC")
    class Mkt(SimpleNamespace):
        def __len__(self):
            return n
    m = Mkt(time=idx, c=np.full(n, 2000.0), h=np.full(n, 2000.5), l=np.full(n, 1999.5),
                        o=np.full(n, 2000.0), spread=np.zeros(n), ny_wd=np.zeros(n, int), ny_min=np.zeros(n, int),
                        ny_day=np.arange(n) // 288)
    p = SimpleNamespace(friday_close=None, max_per_day=9, extra_q=0, good_q=9, sl_buffer_pips=0,
                        pip=0.1, slip=0.0, min_sl_pips=1, max_sl_pips=999, rr=2.0, stops_level=0,
                        be_r=99, be_cost_pips=0, commission=0.0, contract=100)
    # every trade: buy at 2000, stop 1999, the next candle's low 1998 hits the stop = -1R
    days = [0, 1, 2, 3, 4, 5, 6, 7, 8, 35]                       # 9 in January, 1 in February
    rows, trig = [], {}
    for k, dd in enumerate(days):
        i = dd * 288 + 150
        m.l[i + 1] = 1998.0
        rows.append(dict(d=1, i=i, cix=k, ob_time=k, stop_edge=1999.0, ob_top=2000.0, ob_bottom=1999.0))
        trig[k] = (int(idx[i].value) + 60 * 10**9, 2000.0)
    sig = pd.DataFrame(rows)
    old = T.ticks_between
    T.ticks_between = lambda a, b: (np.array([], np.int64), np.array([]), np.array([]))
    try:
        free = M1.simulate(sig, np.zeros(len(sig)), trig, m, p)
        stop = M1.simulate(sig, np.zeros(len(sig)), trig, m, p, month_stop_pct=7.0, risk_pct=1.0)
    finally:
        T.ticks_between = old
    assert len(free) == 10 and (free.r < -0.99).all()
    jan = stop[stop.entry_time < pd.Timestamp("2026-02-01", tz="UTC")]
    assert len(jan) == 8                     # 0.99^7 = -6.8 % -> 8th trade allowed; 0.99^8 = -7.7 % -> stop
    assert len(stop) == 9                    # February trades again
