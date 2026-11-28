# Image-audit ideas by session - last 12 months (v2 rules)

Window 2025-11-25 .. 2026-11-25. Real costs (spread 0.30, slip 0.05, 5 USD/lot);
1 % risk, compounded. Daily cap 3, one position, Friday 16:00 NY rule: unchanged.
Sessions in New York time:
* NY = 08-17 (v2 now);
* London = 03-11;
* London + NY = 03-17.

Script: `research/strategy_audit/run_sessions.py`. Tables:
* `reports/strategy_audit/sessions_last12_v2.csv`;
* `reports/strategy_audit/sess_trades_*.csv`.

Check: "v2 as is, NY" = 175 trades / +58.7 R, the verified v2 last-12-month figure.

## Main candidates

| Strategy | Session | Trades | /week | R | avg R | PF | Return % | Max DD % | + months | half 1 R | half 2 R |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **v2 (current)** | **NY** | 175 | 3.4 | **+58.7** | 0.34 | 1.54 | **+73.3** | 12.7 | 9/13 | +31.1 | +27.6 |
| v2 | London + NY | 249 | 4.8 | +39.9 | 0.16 | 1.25 | +42.4 | 14.3 | 8/13 | +5.9 | +34.0 |
| v2 | London | 170 | 3.3 | +11.3 | 0.07 | 1.10 | +8.6 | 15.9 | 5/13 | +1.4 | +9.9 |
| v2 + FVG (demo v2.5) | NY | 61 | 1.2 | +42.2 | **0.69** | **2.24** | +49.9 | **7.3** | 9/13 | +21.2 | +21.0 |
| v2 + FVG | London + NY | 87 | 1.7 | +21.9 | 0.25 | 1.40 | +22.3 | 11.6 | 8/13 | +10.1 | +11.8 |
| v2 + FVG | London | 56 | 1.1 | -1.6 | -0.03 | 0.96 | -2.4 | 12.5 | 3/12 | +0.8 | -2.4 |
| IM-Fc (FVG + discount) | NY | 54 | 1.0 | +41.3 | 0.77 | 2.35 | +48.9 | 6.0 | 10/13 | +16.7 | +24.6 |
| IM-Fc | London + NY | 81 | 1.6 | +21.1 | 0.26 | 1.41 | +21.4 | 10.1 | 8/13 | +5.6 | +15.5 |
| origin OB | NY | 141 | 2.7 | +36.6 | 0.26 | 1.41 | +40.1 | 11.3 | 9/13 | +25.7 | +10.9 |
| origin OB | London + NY | 200 | 3.8 | +42.9 | 0.22 | 1.34 | +47.8 | 12.2 | 10/13 | +29.5 | +13.4 |
| origin OB | London | 137 | 2.6 | +43.5 | 0.32 | 1.49 | +49.9 | 14.4 | 9/13 | +34.5 | +9.0 |
| image model A+B | NY | 153 | 2.9 | +24.4 | 0.16 | 1.23 | +23.7 | 13.2 | 7/13 | +19.2 | +5.2 |
| image model A+B | London + NY | 241 | 4.6 | -16.7 | -0.07 | 0.90 | -18.7 | 32.0 | 5/13 | +0.8 | -17.4 |

## Every idea, total R

| Idea | London | London + NY | NY (now) |
|---|---|---|---|
| **v2 as is** | +11.3 | +39.9 | **+58.7** |
| entry in discount/premium | -3.6 | +26.4 | +51.1 |
| IM-F (FVG + inducement + discount) | -12.4 | +9.1 | +44.8 |
| FVG anchored at the OB | -1.6 | +21.9 | +42.2 |
| no break-even | +9.4 | +38.2 | +41.4 |
| IM-Fc (FVG + current LQ + discount) | -3.6 | +21.1 | +41.3 |
| structural stop | +27.2 | +37.5 | +40.2 |
| FVG anywhere in the displacement | -15.1 | +7.2 | +39.6 |
| origin OB + FVG | +23.9 | +31.6 | +37.9 |
| origin OB | +43.5 | +42.9 | +36.6 |
| TP at dealing-range extreme | +4.1 | +24.3 | +33.6 |
| CHoCH/MSS only | +8.9 | +28.9 | +33.3 |
| displacement >= 1 ATR | +18.0 | +34.3 | +30.7 |
| internal equal lows after BOS | +5.6 | +3.5 | +28.1 |
| continuation BOS only | +8.2 | +17.9 | +24.4 |
| image model A+B | -26.2 | -16.7 | +24.4 |
| TP at nearest liquidity | +2.0 | +14.8 | +24.1 |
| inducement instead of current LQ | -14.4 | -39.1 | +22.5 |
| image model A (continuation) | -28.2 | -18.6 | +22.4 |
| external sweep at origin | +7.6 | +17.4 | +20.7 |
| first touch only | -15.6 | +3.4 | +15.7 |
| current OR inducement | -29.7 | -50.3 | +14.3 |
| image model B (reversal) | -16.5 | -9.6 | +3.6 |
| no liquidity condition | -65.0 | -71.6 | +1.9 |

## Reading
* **Adding London makes every main candidate worse.**
  * v2: +58.7 R becomes +39.9 R.
  * FVG: +42.2 R becomes +21.9 R.
  * In London alone, v2 earns +11.3 R and FVG -1.6 R.
  * London trades also use up the daily cap of 3 and the one-position slot. So
    London + NY is less than London plus NY added up.
* **The one exception is the origin OB**, which earns +43.5 R in London.
  * About 75 variant-session combinations were tested, so one good cell is
    expected by chance.
  * Its second half is weak: +9.0 R.
  * It is not a candidate without new data (Dukascopy).
* **v2 in New York stays the best in total R and return.**
* **FVG in New York (the v2.5 demo) is the best per trade**: PF 2.24 and drawdown
  7.3 %, with less total R. Same picture as in the 17-month audit.
