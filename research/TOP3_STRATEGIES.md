# The 3 best strategies - last 12 months

Window 2025-11-25 .. 2026-11-25 · XAUUSD · New York session 08:00-17:00 NY time.
Real costs: spread 0.30, slippage 0.05, commission 5 USD/lot. Risk 1 % per
trade, compounded.

## What was tested

| Area | Tested | Result |
|---|---|---|
| Setup timeframe | M1, M5, M15, M30, H1, H4 (research v3) | **M5 best.** M15 halves in validation; M30/H1/H4 have no stable edge; M1 setups lose |
| Multi-timeframe | 2-, 3- and 4-TF architectures (≈ 9 000 configs) | Confirmations mostly remove trades; none survived the pre-registered test |
| Parameters | all 71, Optuna, walk-forward, Monte Carlo | nothing beat v2 out of sample (best candidate -6 R vs v2 +30.6 R) |
| v1 vs v2 | same 12 months | v1 264 trades / +29.5 R; v2 175 / +58.7 R |
| Order block definition | FVG at OB, FVG in leg, origin OB, strict OB, first touch | **FVG at the OB best per trade**; others lower |
| Liquidity | current equal lows, inducement, internal EQL, none | **Current rule carries the edge**; without it ≈ 0 R |
| Setup type / location | CHoCH, BOS, external sweep, discount, displacement | none beat v2 in total |
| Stop / target / BE | structural stop, liquidity TP, range TP, no BE | fixed 4R + BE 2R stays best |
| Literal image models | continuation, reversal, both | +3 .. +24 R, clearly weaker |
| Session | NY, London, London + NY (+ Asia in v3) | **NY only best**; London adds losers |
| Entry timing | M5 close, M1 first close, M1 touch minute | **M1 first close best**; strict touch minute worse |

## The 3 strategies

All three share: setups on M5, NY session, the current liquidity rule, stop at
the far edge of the OB + buffer, 4R target, break-even at 2R, Friday 16:00
close, max 3 trades a day, one position, one trade per setup.

| | **A. v2 + 1-minute entry** | **B. v2 + FVG + 1-minute entry** | **C. v2 (current)** |
|---|---|---|---|
| Difference | entry at the first M1 close back outside the OB | A + the OB must start a fair value gap | entry at the M5 close back outside the OB |
| Bot | `live_trade_m1.py` (magic 777002) | `live_trade_fvg_m1.py` (777004, **running on demo**) | `live_trade.py` (777001) |
| Trades | 202 (3.9 / week) | 69 (1.3 / week) | 175 (3.4 / week) |
| Buy / Sell | 106 / 96 | 31 / 38 | 89 / 86 |
| TP / SL / BE / Friday | 46 / 121 / 26 / 9 | 23 / 38 / 7 / 1 | 40 / 103 / 23 / 9 |
| Win rate | 26.7 % | 33.3 % | 26.9 % |
| **Total R** | **+68.2** | +53.6 | +58.7 |
| Avg R / trade | 0.34 | **0.78** | 0.34 |
| Profit factor | 1.54 | **2.38** | 1.54 |
| **Return (1 % risk)** | **+89.5 %** | +67.6 % | +73.3 % |
| **Max drawdown** | 14.8 % | **7.8 %** | 12.7 % |
| Return / drawdown | 6.0 | **8.7** | 5.8 |
| Positive months | 8 / 13 | 8 / 13 | 9 / 13 |
| Half 1 / half 2 R | +48.9 / +19.4 | +31.5 / +22.1 | +31.1 / +27.6 |

### Month by month (trades / R / return %)

| Month | A. v2 + 1m | B. FVG + 1m | C. v2 |
|---|---|---|---|
| 2025-11 | 6 / -1.2 / -1.3 % | 3 / +1.9 / +1.8 % | 5 / -0.1 / -0.2 % |
| 2025-12 | 18 / +19.5 / +20.8 % | 5 / +14.9 / +15.7 % | 16 / +9.1 / +9.2 % |
| 2026-01 | 19 / +23.8 / +26.1 % | 7 / +13.9 / +14.6 % | 15 / +16.9 / +17.8 % |
| 2026-02 | 12 / -3.6 / -3.7 % | 4 / -3.0 / -3.0 % | 10 / -3.1 / -3.2 % |
| 2026-03 | 14 / -9.2 / -8.9 % | 4 / -2.0 / -2.0 % | 10 / -7.0 / -6.8 % |
| 2026-04 | 20 / +2.9 / +2.6 % | 11 / +8.9 / +8.9 % | 20 / +2.5 / +2.1 % |
| 2026-05 | 16 / +16.6 / +17.4 % | 3 / -3.1 / -3.0 % | 14 / +12.9 / +13.3 % |
| 2026-06 | 15 / +3.9 / +3.7 % | 6 / +8.9 / +9.1 % | 11 / +5.9 / +5.8 % |
| 2026-07 | 16 / +1.5 / +1.2 % | 4 / +0.9 / +0.8 % | 13 / +0.2 / -0.0 % |
| 2026-08 | 15 / -1.8 / -2.0 % | 8 / +8.3 / +8.4 % | 15 / -0.8 / -1.0 % |
| 2026-09 | 19 / +8.3 / +8.1 % | 6 / -1.1 / -1.2 % | 16 / +11.4 / +11.6 % |
| 2026-10 | 19 / +12.5 / +12.8 % | 6 / +6.0 / +6.0 % | 18 / +6.0 / +5.8 % |
| 2026-11 | 13 / -5.1 / -5.1 % | 2 / -1.0 / -1.0 % | 12 / +4.9 / +4.7 % |

## Which one for what

* **A - highest profit.** Most trades and most R. The deepest drawdown, and the
  weakest second half.
* **B - safest.** Half the drawdown and PF 2.38. Losing months are small, worst
  -3 %. Only about 1 trade a week, so it needs months to judge.
* **C - most proven.** Built before these 12 months were studied, and passed
  the pre-registered test. A and B were chosen *on* these 12 months, so their
  numbers are optimistic.

## Honest limits

* About 200 combinations were compared on the same 12 months. Differences of
  10-15 R between A, B and C are within noise.
* There is no independent out-of-sample data yet. The Dukascopy 2015-2025
  download is still running.
* The demo forward tests are the real check. Compare after about 40 trades or 3
  months.

Sources:
* `reports/strategy_audit/sessions_last12_v2_m1.csv`;
* `reports/strategy_audit/sessions_last12_v2.csv`;
* `reports/entry_inside/V2_M1_ENTRY_REPORT.md`;
* `research/v3/RESULTS_V3.md`;
* `research/strategy_audit/STRATEGY_AUDIT_REPORT.md`.
