# Image-audit ideas x sessions x entry timing - last 12 months (v2 rules)

Window 2025-11-25 .. 2026-11-25. Real costs, 1 % risk, compounded.

All analysis is on M5: setups, OB, liquidity, filters, stop, 4R, break-even at
2R, Friday rule, daily cap 3. Only the entry differs:
* **M5 close**: v2 now; the M5 touch candle closes back outside the OB.
* **M1 first close**: the first 1-minute close back outside the OB inside the M5
  touch candle. This is what `live_trade_m1.py` trades.
* **M1 touch minute**: only the 1-minute candle of the touch may confirm.

M1 candles are built from real broker ticks.

Sessions, in New York time:
* NY = 08-17 (now);
* London = 03-11;
* London + NY = 03-17.

Script: `research/strategy_audit/run_sessions_m1.py`. Tables:
* `reports/strategy_audit/sessions_last12_v2_m1.csv`;
* `reports/strategy_audit/m1sess_trades_*.csv`.

The stop and target variants (structural stop, liquidity TPs) are not included:
the M1 simulator only knows the v2 stop and 4R.

Check: v2 NY = 202 trades / +68.2 R (M1 first close) and 152 / +32.3 R (M1 touch
minute). Both are identical to `research/entry_inside/V2_M1_ENTRY_REPORT.md`.

## Main candidates

| Strategy | Session | Entry | Trades | R | avg R | PF | Return % | Max DD % | half 1 R | half 2 R |
|---|---|---|---|---|---|---|---|---|---|---|
| v2 | NY | M5 close (now) | 175 | +58.7 | 0.34 | 1.54 | +73.3 | 12.7 | +31.1 | +27.6 |
| **v2** | **NY** | **M1 first close** | 202 | **+68.2** | 0.34 | 1.54 | **+89.5** | 14.8 | +48.9 | +19.4 |
| v2 | NY | M1 touch minute | 152 | +32.3 | 0.21 | 1.32 | +34.0 | 20.8 | +8.6 | +23.7 |
| v2 | London + NY | M1 first close | 295 | +32.9 | 0.11 | 1.17 | +31.8 | 18.8 | +9.1 | +23.7 |
| v2 | London | M1 first close | 207 | -1.7 | -0.01 | 0.99 | -5.0 | 20.2 | -4.4 | +2.7 |
| v2 + FVG | NY | M5 close | 61 | +42.2 | 0.69 | 2.24 | +49.9 | 7.3 | +21.2 | +21.0 |
| **v2 + FVG** | **NY** | **M1 first close** | 69 | +53.6 | **0.78** | **2.38** | +67.6 | **7.8** | +31.5 | +22.1 |
| v2 + FVG | London + NY | M1 first close | 105 | +30.1 | 0.29 | 1.45 | +32.1 | 9.6 | +21.2 | +8.8 |
| v2 + FVG | London | M1 first close | 71 | +0.1 | 0.00 | 1.00 | -1.1 | 13.5 | +4.6 | -4.5 |
| IM-Fc (FVG + discount) | NY | M1 first close | 61 | +49.2 | 0.81 | 2.42 | +60.7 | 5.9 | +30.6 | +18.7 |
| origin OB | NY | M1 first close | 171 | +53.1 | 0.31 | 1.49 | +64.0 | 12.7 | +39.8 | +13.3 |
| origin OB | London + NY | M1 first close | 253 | +55.9 | 0.22 | 1.34 | +66.5 | 14.3 | +40.3 | +15.6 |
| no break-even | NY | M1 first close | 200 | +64.7 | 0.32 | 1.45 | +82.2 | 17.1 | +48.9 | +15.8 |
| image models A+B | NY | M1 first close | 195 | +23.1 | 0.12 | 1.18 | +21.4 | 10.7 | +15.2 | +7.8 |
| image models A+B | London + NY | M1 first close | 302 | -9.5 | -0.03 | 0.96 | -13.5 | 25.5 | +2.7 | -12.2 |

## Every idea, total R

The three column groups are London, London + NY, and NY (now). In each group the
entries are M5 close / M1 first close / M1 touch minute.

| Idea | London M5 | London M1 first | London M1 touch | L+NY M5 | L+NY M1 first | L+NY M1 touch | NY M5 | NY M1 first | NY M1 touch |
|---|---|---|---|---|---|---|---|---|---|
| **v2 as is** | +11.3 | -1.7 | -18.2 | +39.9 | +32.9 | +14.2 | +58.7 | **+68.2** | +32.3 |
| no break-even | +9.4 | +2.2 | -10.0 | +38.2 | +42.8 | +26.6 | +41.4 | +64.7 | +33.2 |
| entry in discount/premium | -3.6 | -10.6 | -34.1 | +26.4 | +20.8 | -6.9 | +51.1 | +61.2 | +20.1 |
| IM-F (FVG + inducement + discount) | -12.4 | -18.0 | -25.4 | +9.1 | +7.6 | -7.8 | +44.8 | +54.9 | +28.2 |
| FVG anchored at the OB | -1.6 | +0.1 | -7.5 | +21.9 | +30.1 | +23.6 | +42.2 | +53.6 | +35.9 |
| origin OB | +43.5 | +44.6 | +15.1 | +42.9 | +55.9 | +46.1 | +36.6 | +53.1 | +42.1 |
| IM-Fc (FVG + current LQ + discount) | -3.6 | -1.9 | -5.5 | +21.1 | +24.7 | +22.2 | +41.3 | +49.2 | +34.5 |
| FVG anywhere in the displacement | -15.1 | -25.6 | -26.1 | +7.2 | +4.0 | +4.7 | +39.6 | +46.9 | +33.3 |
| CHoCH/MSS only | +8.9 | +6.2 | -4.4 | +28.9 | +31.9 | +18.0 | +33.3 | +46.7 | +19.6 |
| origin OB + FVG | +23.9 | +17.4 | +3.9 | +31.6 | +32.9 | +30.4 | +37.9 | +42.6 | +39.9 |
| displacement >= 1 ATR | +18.0 | +12.3 | -1.4 | +34.3 | +25.5 | +10.9 | +30.7 | +38.5 | +15.7 |
| first touch only | -15.6 | -4.0 | -0.6 | +3.4 | +14.8 | +15.4 | +15.7 | +28.4 | +18.7 |
| image model A (continuation) | -28.2 | -9.9 | -15.2 | -18.6 | -6.4 | -17.8 | +22.4 | +28.1 | +16.4 |
| image models A+B | -26.2 | -7.9 | -11.3 | -16.7 | -9.5 | -12.9 | +24.4 | +23.1 | +17.4 |
| internal equal lows after BOS | +5.6 | -7.6 | -28.1 | +3.5 | -4.7 | -22.1 | +28.1 | +22.9 | +1.5 |
| external sweep at origin | +7.6 | +1.4 | -3.5 | +17.4 | +15.6 | -1.1 | +20.7 | +21.0 | +0.2 |
| continuation BOS only | +8.2 | +4.8 | -2.1 | +17.9 | +14.6 | +8.1 | +24.4 | +20.4 | +16.7 |
| inducement instead of current LQ | -14.4 | -49.1 | -48.6 | -39.1 | -75.5 | -73.3 | +22.5 | +16.5 | +8.1 |
| image model B (reversal) | -16.5 | -9.6 | -14.5 | -9.6 | -8.7 | -14.5 | +3.6 | -3.6 | -1.3 |
| current OR inducement | -29.7 | -69.5 | -55.9 | -50.3 | -94.4 | -82.3 | +14.3 | -0.5 | -13.8 |
| no liquidity condition | -65.0 | -86.9 | -82.3 | -71.6 | -98.5 | -99.8 | +1.9 | -11.1 | -43.4 |

## Reading

* **New York only stays the best session with every entry.**
  * Adding London lowers v2 with the M1 entry: +68.2 R becomes +32.9 R.
  * It lowers FVG with the M1 entry: +53.6 R becomes +30.1 R.
  * In London alone, v2 earns -1.7 R and FVG +0.1 R.
* **The M1 first-close entry helps almost every good idea in New York.**
  * v2: +58.7 R becomes +68.2 R.
  * FVG: +42.2 R becomes +53.6 R.
  * origin OB: +36.6 R becomes +53.1 R.
* **The strict touch-minute entry is worse everywhere.**
* **Best total:** v2 + M1 first close, NY: +68.2 R / +89.5 %, DD 14.8 %.
  * Its second half is weaker than the M5-close version: +19.4 R against
    +27.6 R.
* **Best per trade and lowest drawdown:** v2 + FVG + M1 first close, NY.
  * avg 0.78 R, PF 2.38, DD 7.8 %.
  * +53.6 R / +67.6 %, positive in both halves.
* **The literal image models and inducement-based liquidity stay weak with every
  entry.**
* **Caveat:** about 200 combinations have now been tested on the same 12 months.
  Differences of ~10-15 R are within noise. The Dukascopy data is still needed
  before any default changes.
