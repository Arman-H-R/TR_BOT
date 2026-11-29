# TR_BOT - SMC gold robot (XAUUSD)

Everything lives in **[`final robot/`](final%20robot/)**: the final robot
(strategy F), its core, its backtest, data, logs and the Persian handbook.

| | |
|---|---|
| Strategy F | v2 analysis on M5, entry at the first 1-minute close back outside the order block, stop 4 pips behind the OB, target 4R, break-even at 1.5R to the exact entry, NY session 08:00-17:00, max 3 trades/day |
| Bot | `final robot/live_trade_m1.py` (magic 777002, demo only) |
| Backtest | `final robot/backtest_final.py` |
| Handbook (Persian PDF) | `final robot/docs/FINAL_ROBOT_fa.pdf` |

Backtest, real costs, 1 % risk compounded:

| Period | Trades | R | Return | Max DD |
|---|---|---|---|---|
| Last 12 months (2025-11-25 .. 2026-11-25, broker ticks) | 203 | +75.3 | +103.5 % | 15.7 % |
| 2024 (Dukascopy) | 258 | -40.5 | -35.5 % | 38.4 % |
| 2025 (Dukascopy) | 235 | -20.1 | -20.9 % | 34.5 % |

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
