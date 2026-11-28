# Strategy A (v2 + 1-minute entry, NY) - break-even at TP1

Rule tested: when price reaches TP1, the stop moves to the entry price.
TP1 is tried at 1, 1.5, 2, 2.5 and 3 R. The stop goes to exactly the entry
(the user's rule) or to entry + 2 pips (v2 now). The target stays 4R.

Window: last 12 months, 2025-11-25 .. 2026-11-25. Real costs, 1 % risk
compounded. Same signals in every row. Script: `research/entry_inside/a_breakeven.py`.

| Break-even rule | Trades | TP / SL / BE | Win % | R | avg R | PF | Return % | Max DD % | + months | half 1 / half 2 R |
|---|---|---|---|---|---|---|---|---|---|---|
| none | 200 | 50 / 140 / 0 | 29.0 | +64.7 | 0.32 | 1.45 | +82.2 | 17.1 | 8/13 | +48.9 / +15.8 |
| TP1 1R -> entry | 207 | 36 / 99 / 64 | 20.8 | +46.9 | 0.23 | 1.45 | +54.5 | 13.4 | 6/13 | +37.2 / +9.7 |
| TP1 1R -> entry +2 pips | 207 | 34 / 99 / 66 | 19.8 | +41.2 | 0.20 | 1.40 | +46.2 | 13.2 | 6/13 | +34.3 / +6.9 |
| **TP1 1.5R -> entry** | 203 | 46 / 111 / 38 | 26.1 | **+75.3** | 0.37 | 1.65 | **+103.5** | 15.7 | 8/13 | +49.6 / +25.7 |
| TP1 1.5R -> entry +2 pips | 203 | 46 / 111 / 38 | 26.1 | +76.7 | 0.38 | 1.66 | +106.5 | 15.5 | 8/13 | +50.1 / +26.7 |
| TP1 2R -> entry | 202 | 46 / 121 / 26 | 26.7 | +67.2 | 0.33 | 1.53 | +87.6 | 15.0 | 8/13 | +48.5 / +18.8 |
| **TP1 2R -> entry +2 pips (A now)** | 202 | 46 / 121 / 26 | 26.7 | +68.2 | 0.34 | 1.54 | +89.5 | 14.8 | 8/13 | +48.9 / +19.4 |
| TP1 2.5R -> entry | 201 | 46 / 129 / 16 | 26.9 | +59.1 | 0.29 | 1.44 | +72.9 | 16.8 | 8/13 | +45.3 / +13.8 |
| TP1 3R -> entry | 200 | 48 / 133 / 9 | 28.0 | +63.1 | 0.32 | 1.46 | +79.7 | 16.8 | 8/13 | +43.3 / +19.8 |

## Robustness check: v2 with the M5-close entry, 17 months

| Break-even at | R | PF | DD % | Jul-Dec 25 / Jan-Jun 26 / Jul-Nov 26 |
|---|---|---|---|---|
| 1R -> entry | +50.7 | 1.40 | 17.9 | +6.1 / +30.4 / +14.3 |
| 1.5R -> entry | +65.8 | 1.44 | 17.9 | +16.8 / +28.7 / +20.3 |
| 2R -> entry +2 pips (v2) | **+74.0** | 1.48 | 18.6 | +24.3 / +28.0 / +21.7 |
| 2.5R -> entry +2 pips | +70.6 | 1.44 | 16.1 | +27.2 / +28.9 / +14.5 |

## Reading

* **TP1 = 1R is clearly worse.** It loses 21-27 R, and many trades that later
  reach 4R get stopped at entry first.
* **TP1 = 1.5R is the best for A in these 12 months:** +75-77 R against +68 R,
  better in both halves.
  * It does **not** hold for v2 over 17 months, where 2R stays best.
  * The gain is ~8 R from one of 11 rules on the same data. Treat it as a
    candidate, not a proven improvement.
* **Exactly entry vs entry + 2 pips:** less than 1.5 R difference at 1.5-3R.
  At 1R, exactly entry is better by +5.7 R.
