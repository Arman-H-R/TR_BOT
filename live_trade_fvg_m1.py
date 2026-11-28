# -*- coding: utf-8 -*-
"""
live_trade_fvg_m1.py - DEMO forward test of v2 + FVG at the OB + 1-minute entry.

= live_trade_m1.py (all analysis on M5, entry at the first 1-minute close back
outside the OB inside the M5 touch candle) with Config.ob_require_fvg=True.

Backtest, last 12 months, NY session, real costs, 1 % risk
(research/strategy_audit/SESSIONS_LAST12_M1.md):
  v2 (M5 close)        175 trades  +58.7 R  +73.3 %  PF 1.54  max DD 12.7 %
  v2 + FVG + M1 entry   69 trades  +53.6 R  +67.6 %  PF 2.38  max DD  7.8 %

Own identity, never touches another bot's positions or files:
  magic 777004, reports/forward_trades_fvg_m1.csv, reports/traded_setups_fvg_m1.csv,
  reports/live_positions_fvg_m1.json, log reports/forward_fvg_m1.log

    python live_trade_fvg_m1.py --demo-only --risk 1
"""
from __future__ import annotations

import sys

import live_trade_m1 as M1

DEFAULTS = ["--magic", "777004", "--journal", "reports/forward_trades_fvg_m1.csv",
            "--setups", "reports/traded_setups_fvg_m1.csv",
            "--state", "reports/live_positions_fvg_m1.json",
            "--log", "reports/forward_fvg_m1.log",
            "--set", "ob_require_fvg=true",
            # keep v2's break-even (2R, entry + 2 pips) - live_trade_m1 now uses 1.5R
            "--set", "be_trigger_r=2.0", "--set", "be_cost_pips=2.0"]


def main(argv=None) -> int:
    # live_trade_m1 puts its own defaults first; these come after, so they win
    return M1.main(DEFAULTS + list(sys.argv[1:] if argv is None else argv))


if __name__ == "__main__":
    raise SystemExit(main())
