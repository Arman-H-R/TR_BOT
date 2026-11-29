# TR_BOT - SMC gold robot (XAUUSD)

Everything lives in **[`final robot/`](final%20robot/)**: the final robot
(strategy F), its core, its backtest, data, logs and the Persian handbook.

| | |
|---|---|
| Strategy F | v2 analysis on M5, entry at the first 1-minute close back outside the order block, stop 4 pips behind the OB, target 4R, break-even at 1.5R to the exact entry, NY session 08:00-17:00, max 3 trades/day, monthly loss stop -7 % (no new trades until next month) |
| Bot | `final robot/live_trade_m1.py` (magic 777002, demo only) |
| Backtest | `final robot/backtest_final.py` |
| Handbook (Persian PDF) | `final robot/docs/FINAL_ROBOT_fa.pdf` |

Backtest, real costs, 1 % risk compounded, with the -7 % monthly loss stop
(without it in brackets, `--no-month-stop`):

| Period | Trades | R | Return | Max DD |
|---|---|---|---|---|
| Last 12 months (2025-11-25 .. 2026-11-25, broker ticks) | 196 (203) | +70.4 (+75.3) | +94.2 % (+103.5 %) | 15.4 % (15.7 %) |
| 2024 (Dukascopy) | 208 (258) | -36.9 (-40.5) | -32.7 % (-35.5 %) | 35.3 % (38.4 %) |
| 2025 (Dukascopy) | 214 (235) | -14.8 (-20.1) | -16.3 % (-20.9 %) | 31.1 % (34.5 %) |

The rules were tuned on data from mid-2025 on, so the last-12-months result is
the best case. Forward-test on demo before any real money.

```powershell
cd "final robot"
pip install -r requirements.txt
python -m pytest -q tests
python backtest_final.py last12 2024 2025
python live_trade_m1.py --demo-only --risk 1
```

Data files, tick cache, logs and journals are git-ignored. Version history:
[`CHANGELOG.md`](CHANGELOG.md).
