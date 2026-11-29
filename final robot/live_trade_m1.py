# -*- coding: utf-8 -*-
"""
live_trade_m1.py - EXPERIMENTAL demo forward test of v2 with a 1-minute entry
confirmation. live_trade.py (v2) is not changed; this file reuses its parts.

v2 unchanged on M5: setups, OB, liquidity, filters, session, quality, stop,
RR, break-even, Friday rule, daily cap, one position, one trade per OB/setup.
The setup tracker is still fed CLOSED M5 candles only, exactly like v2.

Only the entry timing differs. At every 1-minute close inside the forming M5
candle (minutes 1-4) a throw-away COPY of the tracker is shown the partial M5
candle (open .. high/low so far .. last M1 close). If it signals - the OB was
touched and the latest M1 close is back outside the OB - the bot enters at
market immediately. The 5th minute is the M5 close itself, handled by the normal
v2 path. Backtest of this rule (last 12 months): research/entry_inside/m1_confirm.py.

Separate identity so it never touches other bots' positions:
  magic 777002, reports/forward_trades_m1.csv, reports/live_positions_m1.json,
  reports/traded_setups_m1.csv, log reports/forward_m1.log

Monthly loss stop: when this bot's closed trades in the current month have lost
7 % of the balance at the start of the month, it opens no new trade until the
1st of the next month (UTC). --month-stop 5 changes the limit, 0 turns it off.

    python live_trade_m1.py --demo-only --risk 1
"""
from __future__ import annotations

import copy
import logging
import sys
import time as _time
from datetime import datetime, timezone

import numpy as np
import pandas as pd

import live_trade as LT
import smc_core as core
from live_trade import mt5, LOG

DEFAULTS = ["--magic", "777002", "--journal", "reports/forward_trades_m1.csv",
            "--state", "reports/live_positions_m1.json",
            "--setups", "reports/traded_setups_m1.csv", "--log", "reports/forward_m1.log",
            # strategy A: break-even at TP1 = 1.5R, stop to the exact entry price
            # (last 12 months: +75.3 R / +103.5 % / DD 15.7 % vs +68.2 R at 2R)
            "--set", "be_trigger_r=1.5", "--set", "be_cost_pips=0"]
M5 = pd.Timedelta(minutes=5)
# Monthly loss stop: once this bot's closed trades in the current calendar month
# (UTC) have lost this % of the account balance at the start of the month, no
# new trade is opened until the next month (an open position is still managed
# normally). --month-stop 0 turns it off. Same rule as backtest_final.py.
MONTH_STOP_PCT = 7.0


def month_result(magic: int, offset: float, now_utc: datetime):
    """(this bot's closed P&L this month, account balance at the month start),
    in account currency, from the MT5 deal history (survives a restart)."""
    start = pd.Timestamp(now_utc).tz_convert("UTC").normalize().replace(day=1)
    deals = mt5.history_deals_get((start - pd.Timedelta(days=3)).to_pydatetime(),
                                  (pd.Timestamp(now_utc) + pd.Timedelta(days=1)).to_pydatetime())
    acc = mt5.account_info()
    if acc is None:
        raise RuntimeError("no account info")
    ours = every = 0.0
    for d in deals or ():
        # deal times are on the server clock; offset converts them to UTC
        if pd.Timestamp(d.time, unit="s", tz="UTC") - pd.Timedelta(hours=offset) < start:
            continue
        amount = d.profit + d.commission + d.swap + getattr(d, "fee", 0.0)
        every += amount                       # all deals, deposits included
        if d.magic == magic:
            ours += amount
    return ours, acc.balance - every


def month_stopped(magic: int, offset: float, now_utc: datetime, limit_pct: float) -> bool:
    if not limit_pct:
        return False
    pnl, start_balance = month_result(magic, offset, now_utc)
    if start_balance > 0 and pnl <= -limit_pct / 100 * start_balance:
        LOG.info("MONTHLY LOSS STOP: %.2f this month = %.2f%% of the month-start balance %.2f "
                 "(limit -%g%%) - no new trades until next month",
                 pnl, 100 * pnl / start_balance, start_balance, limit_pct)
        return True
    return False


def provisional_signal(tracker: core.SetupTracker, closed: core.Bars, need: int,
                       m1: pd.DataFrame, cfg: core.Config, trend: int = 0):
    """Signal on the partial M5 candle made of the closed M1 candles `m1`
    (index = M1 open time, all inside the forming M5 candle), or None.
    `closed` = closed M5 candles up to the forming one. The real tracker is not
    touched."""
    if not len(m1):
        return None
    lo, hi = float(m1.low.min()), float(m1.high.max())
    # nothing can signal unless the partial candle reached a waiting setup's OB
    # (a setup born in this candle cannot: it needs >= 3 candles of pullback)
    if not any((lo <= s.entry_edge) if s.direction > 0 else (hi >= s.entry_edge)
               for s in tracker.waiting()):
        return None
    t0 = m1.index[0].floor("5min")
    part = pd.DataFrame({"open": [m1.open.iloc[0]], "high": [m1.high.max()],
                         "low": [m1.low.min()], "close": [m1.close.iloc[-1]]},
                        index=pd.DatetimeIndex([t0]))
    tail = closed.window(len(closed) - need + 1, len(closed))
    df = pd.DataFrame({"open": tail.open, "high": tail.high, "low": tail.low,
                       "close": tail.close}, index=tail.time)
    window = core.Bars.from_dataframe(pd.concat([df, part]))
    return clone(tracker).update(window, trend=trend)


def clone(tracker: core.SetupTracker) -> core.SetupTracker:
    """A copy the provisional update may change freely: the mutable state
    (pending setups, seen breaks, spent OBs) is copied, the ever-growing logs
    (failures, counters) are not needed and start empty."""
    c = core.SetupTracker(tracker.cfg)
    c.pending = copy.deepcopy(tracker.pending)
    c._seen_breaks = set(tracker._seen_breaks)
    c._done_obs = set(tracker._done_obs)
    return c


def closed_m1(symbol: str, offset: float, forming5: pd.Timestamp) -> pd.DataFrame:
    rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M1, 1, 10)   # 1 = skip the forming M1
    if rates is None or not len(rates):
        return pd.DataFrame()
    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s", utc=True) - pd.Timedelta(hours=offset)
    df = df.set_index("time")[["open", "high", "low", "close"]]
    return df[(df.index >= forming5) & (df.index < forming5 + M5)]


def run_m1(cfg: core.Config, args) -> None:
    info = mt5.symbol_info(cfg.symbol)
    if info is None:
        raise SystemExit("symbol %s not found" % cfg.symbol)
    if not info.visible:
        mt5.symbol_select(cfg.symbol, True)
        info = mt5.symbol_info(cfg.symbol)
    cfg.contract_size = info.trade_contract_size or cfg.contract_size
    offset = (args.server_offset if args.server_offset is not None
              else LT.server_utc_offset(cfg.symbol))
    LOG.info("EXPERIMENT v2 + 1-minute entry confirmation | magic %d | %s %s | server clock UTC%+g",
             args.magic, cfg.symbol, cfg.timeframe, offset)
    LOG.info("session %s-%s %s | risk %.2f%% | max %d trades/day | %s",
             cfg.session_start, cfg.session_end, cfg.session_tz, cfg.risk_percent,
             cfg.max_trades_per_day, "DRY RUN (no orders)" if args.dry_run else "LIVE ORDERS")
    LOG.info("journal %s | setups %s | config changes: %s", args.journal, args.setups,
             ", ".join(args.set) if getattr(args, "set", None) else "none (v2)")
    if MONTH_STOP_PCT:
        pnl, bal0 = month_result(args.magic, offset, datetime.now(timezone.utc))
        LOG.info("monthly loss stop -%g%% | this month so far %.2f (%.2f%% of %.2f)%s",
                 MONTH_STOP_PCT, pnl, 100 * pnl / bal0 if bal0 > 0 else 0.0, bal0,
                 " -> STOPPED until next month" if bal0 > 0 and pnl <= -MONTH_STOP_PCT / 100 * bal0 else "")
    else:
        LOG.info("monthly loss stop OFF")

    need = max(cfg.required_bars(), 200)
    tracker = core.SetupTracker(cfg)
    last_seen = None
    last_m1 = None
    journal = LT.Journal(None if args.dry_run else args.journal)
    state = LT.PositionState(None if args.dry_run else args.state)
    traded_obs = journal.traded_obs()
    ledger = LT.SetupLedger(None if args.dry_run else args.setups)
    history = None

    def try_signal(signal, how):
        if month_stopped(args.magic, offset, datetime.now(timezone.utc), MONTH_STOP_PCT):
            LOG.info("skipping %s (monthly loss stop)", how)
            return
        taken = LT.trades_today(cfg.symbol, args.magic, cfg)
        cap = cfg.max_trades_per_day + (cfg.extra_trades_if_quality
                                        if signal.quality >= cfg.good_quality else 0)
        if taken >= cap:
            LOG.info("%d trades today, cap %d - skipping %s", taken, cap, how)
            return
        if str(signal.ob_time) in traded_obs or ledger.seen(signal):
            LOG.info("setup already traded (OB %s, %s %.2f-%.2f), skipping",
                     signal.ob_time, signal.side, signal.ob.bottom, signal.ob.top)
            return
        LOG.info("SIGNAL [%s] %s", how, signal.describe(cfg))
        ledger.add(signal)
        if LT.take_signal(signal, cfg, args, info, journal, state):
            traded_obs.add(str(signal.ob_time))

    while True:
        try:
            position = LT.our_position(cfg.symbol, args.magic)
            now_utc = datetime.now(timezone.utc)
            if position is not None:
                LT.manage(position, cfg, args.dry_run, journal, state)
                opened = (pd.Timestamp(position.time, unit="s", tz="UTC")
                          - pd.Timedelta(hours=offset))
                if core.friday_cutoff(now_utc, cfg, entry_ts=opened):
                    LOG.info("Friday cut-off -> flattening")
                    if not args.dry_run:
                        LT.close_position(position, args.deviation)
            else:
                for ticket in list(journal.live):
                    journal.closed(ticket, cfg)
                state.forget_except([])

            history = LT.get_bars(cfg.symbol, cfg.timeframe, 2 * need, offset)
            bars = history.window(len(history) - need, len(history))
            bar_time = pd.Timestamp(bars.time[-1])
            fresh_bar = bar_time != last_seen
            signal = None
            trend_arr = None
            if fresh_bar:
                trend_arr = LT.htf_trend(cfg.symbol, cfg, history.time, offset)
                signal, fed, stale = LT.feed_tracker(tracker, history, need, last_seen, trend_arr)
                if last_seen is None:
                    LOG.info("tracker warmed up on %d past candles (%d setup(s) waiting)",
                             fed, len(tracker.waiting()))
                for old in stale:
                    LOG.info("missed while catching up (not traded): %s %s",
                             old.time.strftime("%Y-%m-%d %H:%M"), old.describe(cfg))
            last_seen = bar_time

            if fresh_bar and position is not None:
                LOG.info("holding %s %.2f @%.2f | SL %.2f TP %.2f",
                         "BUY" if position.type == mt5.POSITION_TYPE_BUY else "SELL",
                         position.volume, position.price_open, position.sl, position.tp)
                if signal is not None:
                    LOG.info("setup while a position is open, skipped (spent): %s",
                             signal.describe(cfg))

            # ---- the normal v2 path at the M5 close (= the 5th minute)
            if fresh_bar and position is None and signal is not None:
                if core.in_session(bar_time, cfg) and not core.friday_cutoff(bar_time, cfg):
                    try_signal(signal, "M5 close")
            if fresh_bar and position is None:
                LOG.info("%s close %.2f | %s", bar_time.strftime("%H:%M UTC"),
                         bars.close[-1], tracker.state_line(bars))

            # ---- 1-minute confirmation inside the forming M5 candle (minutes 1-4)
            forming = bar_time + M5
            if position is None and core.in_session(forming, cfg) \
                    and not core.friday_cutoff(forming, cfg):
                m1 = closed_m1(cfg.symbol, offset, forming)
                if 0 < len(m1) < 5 and m1.index[-1] != last_m1:
                    last_m1 = m1.index[-1]
                    tr = 0
                    if cfg.trend_filter != "off":
                        idx = history.time.append(pd.DatetimeIndex([forming]))
                        tr = int(LT.htf_trend(cfg.symbol, cfg, idx, offset)[-1])
                    sig = provisional_signal(tracker, history, need, m1, cfg, tr)
                    if sig is not None:
                        try_signal(sig, "M1 close %s" % (last_m1 + pd.Timedelta(minutes=1)).strftime("%H:%M"))

            _time.sleep(args.poll)
        except KeyboardInterrupt:
            LOG.info("stopped by user")
            return
        except Exception as exc:
            LOG.exception("loop error: %s", exc)
            _time.sleep(max(5, args.poll))


def main(argv=None) -> int:
    global MONTH_STOP_PCT
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--month-stop" in argv:                   # not a live_trade.py option: take it out
        k = argv.index("--month-stop")
        MONTH_STOP_PCT = float(argv[k + 1])
        del argv[k:k + 2]
    LT.run = run_m1                    # main() below is live_trade.main with this loop
    return LT.main(DEFAULTS + argv)


if __name__ == "__main__":
    raise SystemExit(main())
