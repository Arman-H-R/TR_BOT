# TR_BOT setup review against the reference images (research only)

**Scope:** M5 only, no M1. `smc_core.py`, `live_trade.py`, the running bots and
the entry timing are unchanged.
* **Code:** `research/setup_rev/rev_lab.py`, `run_rev.py`; the OB definitions
  are in `research/ob_definition/`.
* **Data:** broker XAUUSD M5, 2025-07 → 2026-11.
* **Costs:** 0.30 spread, 0.05 slippage, 5 USD/lot commission.
* **Risk:** 1 %, compounded.
* **Parity:** the unchanged combination reproduces the verified engine exactly
  (241 trades, +74.01 R).

## 1. The reference images
| # | image | structure before | OB | liquidity | entry / SL | target |
|---|---|---|---|---|---|---|
| 1 | Simple sell setup | uptrend, then a **displacement** down with an **FVG** → BOS | last up-candle(s) at the top of the drop (origin) | **BSL** (internal highs) builds during the retracement and is swept just under the OB | entry at the OB's lower edge (proximal); SL above the OB top | the BOS low and beyond, RR 1:5; a later BOS confirms |
| 2 | POI (Vicenti) | rally from a low breaks the left high (BOS) | demand zone = the rally's **origin** | range highs ("target") hold BSL; an internal low just above the POI is swept on entry | entry at the POI top | the **range high** (external liquidity) |
| 3 | SMC reversal | trend change: a wick grabs liquidity above the high, then a sharp drop (CHoCH) | candles at the high where the drop began | the high's liquidity is taken by the wick | entry on the return to the OB at the high | take-profit zones at the lows |
| 4 | Displacement / FVG | **SSL swept**, then displacement candles → CHoCH → BOS | the candle **at the sweep low** | sweep **before** the OB | — | — |
| 5 | Big bull | impulsive move up from a big bullish origin → BOS | the zone at the **origin** of the impulse | channel BSL/SSL; SSL swept into the OB | entry at the OB top, SL below the OB | **BSL above the impulse high**, 6:1 |

## 2. What the images have in common
1. **The OB is where the displacement starts.** The displacement is strong, its
   candles leave **FVGs**, and it **breaks structure**.
2. **The retracement builds liquidity** on its way back (equal highs/lows,
   trendline liquidity). That liquidity is **swept just before or as price
   enters the OB**. In image 4 the sweep comes before the OB instead.
3. **Entry and stop:** entry at the OB's proximal edge, in discount for a buy
   (premium for a sell); the stop goes beyond the OB.
4. **The target is liquidity:** the impulse extreme (range high/low) or the
   swing beyond it. That is why the drawn RRs are 5–6.

**Not determinable from the images:**
* swing size (k);
* how far back an OB may be;
* how "equal" equal highs must be;
* minimum displacement strength;
* how long the retracement may take;
* exact stop buffers.

These stay as the bot's current values. No new thresholds were invented.

## 3. Current TR_BOT vs the images (verified in code)
| topic | images | current bot (`smc_core.py`) | gap |
|---|---|---|---|
| OB candle | origin of the displacement | first opposite candle walking back from the BOS (≤ 20 candles), `find_order_block` | in 54 % of setups that candle sits > 0.5 ATR from the leg's extreme, i.e. a small pullback candle inside the move |
| displacement / FVG | mandatory visually (FVG drawn next to the OB) | **not checked** | missing |
| BOS / MSS | candle close beyond a swing | close beyond a confirmed k=2 pivot; BOS and CHoCH are not distinguished | matches; CHoCH label not used |
| liquidity | inducement swept on the retracement (images 1, 2, 5) or a sweep before the OB (image 4) | equal lows/highs between the OB and the BOS level, swept before the touch; pre-OB sweep optional (off) | matches images 1/2/5; the sweep test is loose (a wick below the pool **average**) |
| OB zone | full candle range | full range (`ob_use_body=False`) | matches |
| mitigation / invalidation | fresh OB, broken OB invalid | revisits allowed; invalid on a close beyond the far edge; one trade per OB | partly: no freshness preference |
| location (discount/premium) | entry in discount/premium of the range | not computed | missing (automatic when the OB is the origin) |
| stop | beyond the OB | OB far edge ± 4 pips | matches |
| target | the liquidity pool (impulse extreme / beyond) | fixed **4R** | different |
| reject on poor reward | implied | none (fixed 4R always "fits") | missing |

## 4. Proposed algorithmic definition (bullish; bearish mirrored)
1. **Structure break:** an M5 candle *b* **closes** above the latest confirmed
   swing high (k = 2; a pivot is usable 2 candles after it prints).
2. **OB candle:** the last bearish candle *j* in [b−20, b−1].
3. **Displacement / FVG anchor (new):** the candle after the OB opens a gap
   against it, `low[j+2] > high[j]`, and the gap is complete by the BOS
   (j+2 ≤ b). This is the measurable form of "the OB is the source of the
   displacement" and "the FVG is attached to the OB".
4. **Zone:** high[j]–low[j].
5. **Liquidity:** the current rule (equal lows above the OB, below the BOS level,
   swept by the touch).
6. **Retracement:** at least max(3, b − j + 2) candles. The setup stays valid
   ≤ 80 candles. It is invalidated by a close below low[j] and used after one
   trade.
7. **Entry:** the version's own rule (v2: the touch candle closes back above
   the OB).
8. **Stop:** low[j] − 4 pips (unchanged); see §9.
9. **Target:** fixed 4R (unchanged); see §10 for why the liquidity target was
   not adopted.

## 5. Mandatory conditions
Items 1, 2, 3, 5, 6 and 7 of §4. Only **item 3 is new**.

## 6. Optional confluences (score, not filter)
| confluence | why it is optional | evidence |
|---|---|---|
| OB at the leg's extreme ("origin") | images show it, but as a hard rule it removed good setups | origin OB: +38.6 R vs +74.0 (v2) |
| first touch / fresh OB | images show a first return | as a filter: v2 +26.6 R vs +65.1 |
| strong displacement candle (body ≥ 1 ATR, ≥ 60 % of range) | in the images, but no threshold is visible | as a filter: +17.8 R vs +65.1 |
| sweep before the OB (image 4) | an alternative liquidity story | allowed in addition: worse |
| CHoCH vs BOS, discount position, several FVGs | visually present | not tested; hypotheses for scoring |

## 7. OB identification rules
* **Changed:** §4 items 2–4. The OB must be FVG-anchored.
* **Unchanged:** `ob_search_bars` = 20, `ob_pick` = last, full-range zone,
  `max_impulse_bars` = 20.

## 8. Liquidity detection and target selection (implemented and tested)
* **Range extreme:** for a buy, the highest high between the BOS candle and the
  entry candle. This is the impulse top, where BSL rests.
* **External liquidity:** every confirmed swing high within 600 candles that is
  **still unswept** (no later candle traded above it) and lies above the range
  extreme. Equal highs fall in here naturally.
* **Target selection:** the **nearest** of these levels that still pays
  **≥ 2R**. If none qualifies, the trade is **rejected**.
* **No look-ahead:** only pivots visible at the entry candle are used, and
  sweeps are checked up to the entry candle.

## 9. Stop-loss rules
| rule | definition |
|---|---|
| S0 (current) | OB far edge ± 4 pips |
| S1 (structural) | the lower (buy) of the OB far edge and the leg's extreme between the broken swing and the BOS, ± 4 pips |

**Result:**
* With the current OB, S1 is worse: +52.9 vs +74.0 R. It widens stops and
  pushes 19 more trades out of the 150-pip band.
* With the FVG-anchored OB, S1 is **equal**: +63.8 vs +65.1 R, PF 2.74 vs 2.50,
  max DD 7.0 vs 7.3 %, half B better, half A worse.

**Recommendation:** keep S0 (no change needed). S1 is a valid, image-faithful
alternative for a demo comparison.

## 10. Take-profit rules
| rule | v2 R (all data) | half A | half B | TP hit rate |
|---|---|---|---|---|
| T0 fixed 4R (current) | **+74.0** | +38.1 | +36.0 | 23 % |
| TR range extreme, ≥ 2R | +28.7 | +15.5 | +13.2 | — |
| TL nearest unswept liquidity, ≥ 2R | +20.9 | +13.0 | +7.9 | 23 % |

With the FVG-anchored OB the picture is the same: +65.1 (4R) vs +30.4 (TL) vs
+25.2 (TR).

**Why it fails:**
* Liquidity targets are reached **no more often** than 4R, and pay less
  (average planned 3.6R).
* On the same 229 setups, **40 trades that reached 4R were cut short** by the
  liquidity target, and **0** losing 4R trades were saved.
* Price usually **runs through** the obvious pool instead of stopping at it.

**Recommendation:**
* Keep a fixed 4R.
* Not tested (for later): "liquidity + overshoot" and a partial exit at the
  pool with the rest at 4R.
* The minimum-RR rejection only matters with liquidity targets, so it is not
  adopted.

## 11. Parameters proposed to change
| parameter | change | reason |
|---|---|---|
| **new `ob_require_fvg`** | off → **on** in a separate demo version | images: FVG attached to the OB. Evidence: v2 PF 1.48 → 2.50, DD 18.6 → 7.3 %, both halves better per trade; v1 +7.9 → +35.6 R |

## 12. Parameters kept unchanged
| parameter(s) | reason |
|---|---|
| `swing_lookback`=2, `ob_search_bars`=20, `ob_pick`=last, `ob_use_body`=False, `max_impulse_bars`=20 | not visible in the images; the alternatives tested (origin OB, body zone) were worse |
| `min_pullback_bars`, `pullback_extra_bars`, `ob_valid_bars`=80, invalidation on close | not contradicted by the images; no evidence to change |
| `lq_*` (inducement required, pre-OB sweep off) | matches images 1/2/5; the pre-OB permission was worse |
| `sl_buffer_pips`=4 (S0) | S1 equal, not better |
| `rr`=4 | liquidity targets were clearly worse |
| `be_trigger_r`=2, Friday rule, daily cap, risk | management; not part of setup recognition |
| entry timing (v2 close confirmation) | out of scope (M1 experiment separate) |

## 13–14. Results: each component alone and combined (v2, 17 months)
| OB | stop | target | trades | R | avg R | PF | max DD | A (Jul25–Feb26) | B (Mar–Nov26) |
|---|---|---|---|---|---|---|---|---|---|
| current | S0 | 4R | 241 | +74.0 | 0.31 | 1.48 | 18.6 % | +38.1 | +36.0 |
| current | S1 | 4R | 218 | +52.9 | 0.24 | 1.37 | 20.7 % | +27.6 | +25.3 |
| current | S0 | liquidity | 233 | +20.9 | 0.09 | 1.14 | 21.0 % | +13.0 | +7.9 |
| **FVG** | **S0** | **4R** | **80** | **+65.1** | **0.81** | **2.50** | **7.3 %** | **+40.3** | **+24.8** |
| FVG | S1 | 4R | 69 | +63.8 | 0.92 | 2.74 | 7.0 % | +34.9 | +28.9 |
| FVG | S0 | liquidity | 77 | +30.4 | 0.40 | 1.70 | 7.3 % | +22.1 | +8.2 |
| origin | S0 | 4R | 211 | +38.6 | 0.18 | 1.28 | 25.7 % | +16.2 | +22.4 |
| origin + FVG | S0 | 4R | 136 | +40.9 | 0.30 | 1.48 | 17.7 % | +18.7 | +22.2 |

* **Full grid:** 24 combinations in `reports/setup_rev/grid.csv`; rejection
  counts in `rejections.csv`.
* **v1:**
  * current: +7.9 R, PF 1.03, max DD 34 %, halves −20.2 / +28.1;
  * **FVG OB: +35.6 R, PF 1.55, max DD 10 %, halves +14.2 / +21.4.**

## 15. Validation
* **Chronological:** both halves improve per trade.
  * Average R, A: 0.34 → 1.18. B: 0.28 → 0.54.
  * Total R in half B is lower (+24.8 vs +36.0) because there are 64 % fewer
    trades.
  * Month by month the FVG version is better in 8 of 17 months; its gain is in
    risk and quality, not in every month.
* **Random-selection test** (from the OB study): random trade subsets of the
  same size reach this average R only 0.4 % (v2) and 2.3 % (v1) of the time.
* **Independent out-of-sample: not available yet.** The Dukascopy 2015–2025 M5
  download is incomplete (30 of ~4 200 files).

## 16. Risks
* **Overfitting:**
  * About 35 variants were evaluated across the OB study and this grid.
  * The recommendation was chosen by three principles: (a) motivated by the
    images, (b) consistent in both halves for both versions, (c) the smallest
    change (one boolean, no new threshold).
  * Still only 80 trades and one market regime.
* **Look-ahead:**
  * The FVG anchor needs j+2 ≤ b (complete at the BOS).
  * Pivots are used only after k candles.
  * The range extreme and the liquidity sweeps use data up to the entry candle.
  * OBs detected on truncated data are identical to those on full data (764/764).
* **Repainting:** none. All structure comes from closed M5 candles.

## 17. Trade-by-trade comparison (v2 current vs FVG OB)
File: `reports/setup_rev/trade_by_trade_v2_current_vs_fvg.csv`.
* **Kept:** 77 trades, identical entry, SL and TP, +68.2 R.
* **Removed:** 164 trades, **+5.8 R in total** (avg +0.04): 108 SL, 28 TP,
  20 BE, 8 Friday. Near-zero edge, and most of the drawdown.
* **Added:** 3 trades (different position timing), −3.1 R.
* **Example:** the May 7 2026 SELL you flagged had no FVG, so it is removed.

## 18. Final recommended configuration
**v2 unchanged + `ob_require_fvg = True`.**
* **Unchanged:** entry timing, stop S0, fixed 4R, break-even 2R, and
  everything else.
* **Optional second demo variant:** + structural stop S1.

## 19. Implementation plan for a separate demo version (not deployed)
1. **Code:**
   * In `smc_core.py` add `Config.ob_require_fvg: bool = False` (v2 stays
     exactly as it is).
   * In `find_order_block`, after choosing *j*: if the flag is on and not
     (j+2 ≤ b and the FVG condition), return None.
   * The research engine, `backtest.py` and `live_trade.py` all call the same
     function, so live and backtest stay identical.
2. **Tests:**
   * FVG anchor bull and bear;
   * no FVG before j+2 closes;
   * truncation (no look-ahead);
   * `backtest.run` with the flag equals this research result (80 trades,
     +65.1 R).
3. **Version:** v2.5.0 (MINOR: a new option, default off). Push with tag only
   after your approval.
4. **Demo:** a separate run, `live_trade.py --demo-only --risk 1 --set
   ob_require_fvg=true --magic <new>`, with its own journal, ledger and log.
   * Not on the account the other v1 copy trades, unless you decide otherwise.
   * Comparison after ≥ 40 trades or 3 months, whichever is later.
5. **Before making it the default** (MAJOR):
   * the Dukascopy multi-year check;
   * the demo result consistent with the backtest.
