# Changelog

Every push to GitHub gets a new version: the number is in `VERSION`, the same
number is a git tag (`v1.0.0`, ...), and a short note goes here.

`MAJOR.MINOR.PATCH` - PATCH = a fix, MINOR = a new option or feature,
MAJOR = a change that alters how the bot trades by default.

## v3.1.0 - 2026-11-29

- **Monthly loss stop -7 %** (on by default): once the bot's closed trades in a
  calendar month (UTC) have lost 7 % of the balance at the start of the month,
  no new trade is opened until the 1st of the next month; an open position is
  still managed to its stop / target.
  - Live (`live_trade_m1.py`): the month's result is read from the MT5 deal
    history (this bot's magic only; the month-start balance = balance now minus
    every deal this month), so a restart does not reset it. `--month-stop 5`
    changes the limit, `--month-stop 0` turns it off.
  - Backtest (`backtest_final.py`): on by default, `--no-month-stop` gives the
    old numbers. The engine option (`m1_confirm.simulate(month_stop_pct=...)`)
    is off unless asked for.
  - Last 12 months: 196 trades / +70.4 R / +94.2 % / max DD 15.4 % (without:
    203 / +75.3 R / +103.5 % / 15.7 %). Dukascopy 2024 -36.9 R (was -40.5),
    2025 -14.8 R (was -20.1).
- 2 new tests (live month result and backtest stop); 14 tests pass.
- The Persian PDF still shows the numbers without the stop.

## v3.0.0 - 2026-11-29

- **The project is now one folder: `final robot/` = strategy F**, the final setup:
  v2 analysis on M5, entry at the first 1-minute close back outside the order
  block, break-even at 1.5R to the exact entry (`live_trade_m1.py`, magic 777002).
  - Contents: bot (`live_trade_m1.py`, `live_trade.py`, `smc_core.py`), its own
    backtest `backtest_final.py` with the minimal research engine, rule tests,
    and a Persian handbook `docs/FINAL_ROBOT_fa.pdf` (+ `docs/make_pdf_fa.py`).
  - Checked inside the folder: last 12 months 203 trades / +75.3 R / +103.5 % /
    max DD 15.7 %; Dukascopy 2024 -40.5 R, 2025 -20.1 R (same as before); 12
    tests pass.
- **Removed** (MAJOR: the v2 M5 bot and the FVG bots are gone): `live_trade_fvg.py`,
  `live_trade_fvg_m1.py`, the top-level v2 files, `research/`, `graphipy/`,
  `tests/` at the top level. They remain in git history up to v2.5.1.
- `.gitignore`: data, tick cache, logs, journals and reports are ignored in any
  folder.

## v2.5.1 - 2026-11-29

- **Research - the 3 strategies and the final setup on Dukascopy 2024-2025**
  (`research/dukascopy/top3_years.py`, report
  `research/dukascopy/TOP3_2024_2025.md`). No trading rule changed.
  - **Final setup** (A + break-even 1.5R to entry):
    - 2024 Jan-Aug: -26.6 R;
    - 2025: -18.0 R, max DD 34.5 %.
  - **B (FVG + 1-minute entry)** holds up best: 2025 +30.6 R, DD 9.1 %.
  - The profits come from mid-2025 on, the period the rules were built on.
  - **Checks:** the 1-minute-candle method equals real ticks (60 trades, +20.0
    R); Dukascopy matches the broker data (Jul-Dec 2025, v2 +22.5 R vs +23.4 R).

## v2.5.0 - 2026-11-28

- **New option - `ob_require_fvg`** (`smc_core.Config`, default **off** = v2
  unchanged: 241 trades / +74.01 R, checked). When on, an order block counts
  only if its candle is candle 1 of a fair value gap formed by the break (buy
  `low[OB+2] > high[OB]`, sell `high[OB+2] < low[OB]`). From the image audit
  (`research/strategy_audit/STRATEGY_AUDIT_REPORT.md`): 17 months, 80 trades,
  +65.1 R, PF 2.50, max DD 7.3 % (v2: 241 / +74.0 R / PF 1.48 / 18.6 %). Better
  per trade in every period, not statistically established.
  `research/strategy_audit/check_fvg_parity.py` reproduces the audit trade by
  trade and checks `backtest.run` against the research engine.
- **New - `live_trade_fvg.py`**: demo forward test of v2 + FVG. Own magic
  777003, journal `reports/forward_trades_fvg.csv`, setups ledger, state file
  and log `reports/forward_fvg.log`.
- **New option - `live_trade.py --set field=value`** (as in `backtest.py`; the
  parser moved to `Config.apply_overrides`). The start-up log shows magic,
  journal and config changes.
- **New - `live_trade_m1.py` (strategy A)**: v2 on M5, entry at the first
  1-minute close back outside the OB (magic 777002). Break-even at **TP1 =
  1.5R, stop to the exact entry price** (`be_trigger_r=1.5`, `be_cost_pips=0`).
  Last 12 months, NY: 203 trades, +75.3 R, +103.5 %, PF 1.65, max DD 15.7 %
  (2R: +68.2 R). Not confirmed on v2 over 17 months, where 2R stays best
  (`research/entry_inside/A_BREAKEVEN.md`). `live_trade.py` keeps 2R.
- **New - `live_trade_fvg_m1.py`**: v2 + FVG + 1-minute entry demo (magic
  777004, break-even 2R).
- **Research**: image audit, sessions x entry timing, top-3 strategies
  (`research/TOP3_STRATEGIES.md`, `research/strategy_audit/`).
- **Fix - one trade per setup across restarts** (`SetupLedger`,
  `--setups reports/traded_setups.csv`): a setup that signalled is never
  traded again, even after the bot restarts.

## v2.4.0 - 2026-11-24

- **New - research v3** (`research/v3/`, report `research/v3/RESULTS_V3.md`,
  tables in `research/v3/reports/`). No trading rule changed: the bot still
  trades v2.
  - **Scope:** 30 755 logged experiments.
    - all 71 Config parameters, one at a time;
    - Optuna searches on M5;
    - M15 / M30 / H1 / H4 re-optimised separately;
    - 2-, 3- and 4-timeframe architectures (HTF trend / BOS / sweep / OB
      confirmations, lower-TF entry confirmation);
    - multi-year runs on M15 (2022+) and H1 (2017+);
    - walk-forward, parameter stability, Monte Carlo;
    - one pre-registered test on Jun-Nov 2026.
  - **Result: nothing beat v2 out of sample.** The pre-registered best candidate
    made -6 R on the test, against +30.6 R for v2. Optimised configs fitted the
    H1-2026 regime: the rank correlation between pre-test score and test R was
    -0.80. M5 remains the best timeframe. Mandatory multi-timeframe
    confirmations cost trades and R. M1 candles lose.
  - **Audit** (`research/v3/PARAM_AUDIT.md`): `entry_on_retouch` and
    `bos_max_age` have no effect, and 9 more parameters are inert at the
    defaults. No look-ahead found.
- `research/engine.py`: session windows that cross midnight (Asia) are supported.
- `research/s11_sessions.py`: the session comparison (NY 13-22 UTC best).

## v2.3.0 - 2026-11-19

- **New option - `monthly_report.py --risk`**: the monthly table at any risk per
  trade. Last 12 months, same 174 trades: 0.5 % -> +29.6 %, max DD 5.4 %;
  1 % -> +68.7 %, max DD 11.1 %. Monte Carlo 95th-percentile drawdown 12 % vs
  23 %. The live default stays 0.5 % (`--risk 1` to change it).

## v2.2.0 - 2026-11-19

- **New - `monthly_report.py`**: the per-month table (profit %, buys/sells,
  trades per week, full TP / SL / break-even, win rate, R, profit factor,
  drawdown, balance) for the backtest (`python monthly_report.py`) or the demo
  forward test (`python monthly_report.py --forward`). v2 backtest, last 12
  months: +29.6 %, 174 trades, 3.3/week, 39 TP / 102 SL / 24 BE, max DD 5.4 %.
- Demo forward test of v2 started 2026-11-19 (`--demo-only`).

## v2.1.0 - 2026-11-19

- **New option - `--demo-only`**: the live bot refuses to start unless the MT5
  terminal is logged into a DEMO account. Used for the forward test that starts
  today (`python live_trade.py --demo-only`).

## v2.0.1 - 2026-11-19

- **Fix - server clock at start-up**: the live bot only trusts the broker's clock
  once the quote is actually moving. On the first v2 dry run a one-hour-old quote
  (terminal still syncing) made a UTC+0 server look like UTC-1, which would have
  shifted the NY session and the Friday cut-off by an hour. Without a live quote
  within 60 s it falls back to UTC+0 with a warning (`--server-offset` overrides).
  New test in `tests/test_rules.py`. Dry run on the demo account afterwards: clock
  UTC+0, every candle handled within 2 s, no errors, no orders.

## v2.0.0 - 2026-11-18

Default trading behaviour changes (hence MAJOR). Full study: `research/RESULTS.md`.

- **New default - Friday close**: no new trade from Friday 16:00 New York, open
  positions are closed then (`friday_close`). Weekend gaps went through stops.
- **New default - close-out confirmation**: the OB touch candle must close back
  outside the zone (`entry_confirm_close`).
- **New default - break-even at +2R** (was +1R, `be_trigger_r`).
- **Fix - backtest gap fills**: a candle opening beyond the stop now fills at its
  open (v1 results were ~16 R too optimistic over 17 months). `gap_fill=False`
  restores the old way.
- **Fix - live position management**: the risk of each position is saved
  (state file + order comment), so break-even/trailing survive restarts and `rr`
  changes; the live bot can now run the step trail (`trail_steps`, still off).
- **New option** (off): higher-timeframe trend filter (`trend_filter` H1/H4),
  live bot reads the broker's own H1/H4 candles.
- Result (17 months, realistic costs): v1 +5.9 R, DD 18.5 % -> v2 +77 R, DD 9.7 %,
  positive in-sample and out-of-sample. Caveat: the logic lost on 2022-24 M15.
- Research toolkit in `research/`, new tests `tests/test_rules.py`.
- v1.0.0 stays available: tag `v1.0.0`, branch `v1-baseline`.

## v1.0.0 - 2026-11-18

First version on GitHub.

- **Strategy** (`smc_core.py`): SMC on XAUUSD M5, New York session only -
  BOS, order block, fast impulse / slow pullback, liquidity sweep, entry at the
  OB touch, SL behind the OB, TP 4R, break-even at +1R.
- **Fix - live = backtest**: the live bot now feeds EVERY closed candle to the
  setup tracker (also with a position open, outside the session or after the
  daily cap), replays ~200 candles at start-up and catches up after a stall.
  Checked by `tests/test_live_parity.py`: 233/233 trades identical over 65,000
  candles (the old loop differed on 28).
- **New option - step trailing stop** (`trail_steps`, off by default): +2R ->
  SL to +1R, +3R -> SL to +2R. Backtest and core only, the live bot does not
  trail yet. 12-month comparison: `tests/compare_trailing.py`.
