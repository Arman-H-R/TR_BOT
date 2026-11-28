# -*- coding: utf-8 -*-
"""
live_trade_fvg.py - DEMO forward test of "v2 + FVG at the order block" (v2.5.0).

Exactly live_trade.py (v2) with one config change, ob_require_fvg=True: a setup
is only kept when its order block candle is candle 1 of a fair value gap that
formed by the break (buy: low[OB+2] > high[OB]; sell: high[OB+2] < low[OB]).
Everything else - setups, liquidity, session, quality, entry confirmation,
stop, 4R target, break-even at 2R, Friday rule, daily cap - is v2.

Backtest, 17 months, real costs (research/strategy_audit/STRATEGY_AUDIT_REPORT.md):
  v2        241 trades  +74.0 R  avg 0.31 R  PF 1.48  max DD 18.6 %
  v2 + FVG   80 trades  +65.1 R  avg 0.81 R  PF 2.50  max DD  7.3 %
Better per trade in every period, but NOT statistically established and the
edge shrank in the latest period - this demo is the test.

Its own identity, so it never touches another bot's positions or files:
  magic 777003, reports/forward_trades_fvg.csv, reports/traded_setups_fvg.csv,
  reports/live_positions_fvg.json, log reports/forward_fvg.log

    python live_trade_fvg.py --demo-only --risk 1
    python live_trade_fvg.py --dry-run              # watch only
"""
from __future__ import annotations

import sys

import live_trade as LT

DEFAULTS = ["--magic", "777003", "--journal", "reports/forward_trades_fvg.csv",
            "--setups", "reports/traded_setups_fvg.csv",
            "--state", "reports/live_positions_fvg.json",
            "--log", "reports/forward_fvg.log",
            "--set", "ob_require_fvg=true"]


def main(argv=None) -> int:
    # options given on the command line come after the defaults, so they win
    return LT.main(DEFAULTS + list(sys.argv[1:] if argv is None else argv))


if __name__ == "__main__":
    raise SystemExit(main())
