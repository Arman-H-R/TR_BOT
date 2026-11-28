# TR_BOT — image-driven strategy audit and research report

**Status: research only.**
* **Untouched:** `smc_core.py`, `live_trade.py`, configs, journals, state and log
  files, and the running bots. Nothing was deployed.
* **Timeframe:** all analysis on M5. M1 is not used anywhere.
* **Code:**
  * `research/strategy_audit/sa_lab.py` and `run_audit.py` (this study);
  * `research/setup_rev/` (stop and target engine);
  * `research/ob_definition/` (OB variants).
* **Results:** `reports/strategy_audit/` (`results_v2.csv`, `results_v1.csv`,
  and every variant's trade list).
* **Data:** broker XAUUSD M5, 2025-07-01 → 2026-11-25 (17 months). This is the
  only M5 history available.
* **Execution model:**
  * spread 0.30, slippage 0.05, 5 USD/lot commission;
  * risk 1 % per trade, compounded;
  * v2 entry timing: market at the close of the confirming touch candle.

---

## PART 1 — The reference images

**Images available:** all 8 reference images were in front of me while writing
this. Images 3 and 6 are the same "Simple Sell Setup" in two crops, so there are
**7 distinct setups**.

### Image 1 — "Supply & Demand / SMC Setup" (SELL, reversal type)
* **Preceding move:** a strong rally from a demand base (grey box, bottom left)
  into a top.
* **Liquidity grab:** at the top, price exceeds an earlier high marked **"$"**,
  taking the buy-side liquidity resting above it. The double-headed arrow marks
  the topping range.
* **Order block:** the **bearish OB / supply zone** is the cluster of candles at
  the highs where the drop began: a *multi-candle zone*, not one candle.
* **Displacement:** a strong bearish leg. It first breaks the higher low of the
  topping range (**CHoCH**, a change of character). It then breaks the demand
  base the rally came from (**BOS**). No FVG is labelled.
* **Retracement:**
  * price rallies and leaves a lower high marked **BSL** (internal buy-side
    liquidity);
  * drops to a new low (a second **BOS**);
  * then rallies again, **sweeps the BSL high** and taps the supply zone's lower
    edge.
* **Entry, stop, target:**
  * entry at the zone's lower (proximal) edge;
  * stop just above the zone (red box);
  * target **1.5 RR**, around the latest BOS low (sell-side liquidity).
* **Logic:** external liquidity taken, then MSS by displacement, then the
  retracement sweeps internal liquidity into the supply origin. Entry at the
  proximal edge, invalidation above the zone, a modest target at the next
  liquidity.

### Image 2 — "Inducement" (BUY, continuation schematic)
* **Structure:** an uptrend with two BOS.
* **Order block:** the **swing low that launched the leg** which broke the
  latest high. This is the origin of the displacement.
* **Inducement:** after that BOS, the pullback forms a rising series of minor
  lows (red trendline). That is **inducement**: internal liquidity built
  *during* the retracement.
* **Into the OB:** price breaks through those minor lows (the sweep) straight
  into the OB, then reverses through the high.
* **Entry:** at the OB *after* the inducement is taken. Stop and target are not
  drawn; the move continues above the high.
* **Logic:** an OB is only "ripe" once the internal liquidity above it has been
  swept.

### Images 3 and 6 — "Simple Sell Setup" (SELL, continuation)
* **Order block:** a down-trend displacement from a small group of last up-candles
  (the **order block**, drawn as a thin box at the origin).
* **FVG:** created by the first displacement candle, **directly adjacent to the
  OB**.
* **Break:** the move breaks the prior low (**BOS**) and makes a deeper low (a
  second **BOS**).
* **Retracement:** price rallies, leaving a lower high marked **BSL** inside the
  retracement. The final push takes that BSL and reaches the OB.
* **Entry, stop, target:** entry at the OB's lower edge, stop above the OB, and
  a target at the next structural low and beyond (**RR 1:5**). Later, an "FVG
  fill-up" and a new BOS continue the move.
* **Logic:** displacement + FVG from the OB, inducement (BSL) swept on the
  return, a deep target.

### Image 4 — "Point of Interest" (BUY, continuation)
* **Origin:** price falls to a low, then rallies strongly and breaks the earlier
  high (**BOS**, top left).
* **POI:** the **point of interest (demand zone)** is the multi-candle base at
  that origin.
* **Liquidity at the top:** the highs form a **target** (external liquidity
  above the range high), with a "liquidity" line connecting the highs.
* **Retracement:** a long multi-swing pullback ends with a **liquidity sweep** of
  the internal low just above the POI. Price then enters the POI.
* **Entry, stop, target:** entry at the POI top, stop below the POI, target **at
  the range high**.

### Image 5 — "SMC Reversals – the ideal example" (SELL, reversal)
* **Change of trend:** an uptrend ends with a wick spike above the high (circled),
  i.e. liquidity taken. A **huge bearish displacement candle** follows, breaking
  the prior swing low (**CHoCH**).
* **Retracement:** a long one from the low, with a ranging structure.
* **Order block:** the band of candles at the very top where the drop
  originated.
* **Entry:** price returns into the band with wicks (circled) and drops.
* **Target:** "take-profit zones" at the lows; no level is drawn.
* **Listed steps:** change of trend → retracement from the high → appropriate OB
  → take-profit zones.

### Image 7 — "Displacement candles / FVG / OB" (BUY, reversal)
* **Sweep:** a down-move **sweeps the sell-side liquidity** (horizontal line under
  earlier lows) with wicks.
* **Order block:** the **last bearish candle at that sweep low**.
* **Displacement:** several large bullish candles (**displacement candles**) with
  **two FVGs** between them. They break the swing high (**CHoCH**), then the next
  high (**BOS**).
* **Not shown:** entry, stop and target. Entry would be implied on a return to the
  FVG/OB.

### Image 8 — "Big bull" (BUY, continuation)
* **Order block:** a large base at the origin — a big bearish candle followed by
  a big bullish candle (the "Bullish OB / Demand Zone" box spanning the base
  candles).
* **Impulse:** an impulsive move up breaks the prior high (**BOS**).
* **Retracement:** a **descending channel**, with **BSL** on its upper trendline
  (lower highs) and **SSL** on its lower trendline (lower lows).
* **Into the OB:** the final leg **sweeps the SSL** (circled) into the OB top.
* **Entry, stop, target:** entry at the OB top, stop below the OB, target **6:1
  at the sweep of the BSL above the impulse high**.

## PART 2 — The strategy logic in the images

### Common to all 7
1. **A strong directional move (displacement) breaks structure.** The order block
   is the **origin** of that move: the last opposite candle or small base where
   it began.
2. **Price returns to the origin** after a retracement.
3. **Entry** at the zone's proximal edge.
4. **Stop** beyond the zone's far edge.
5. **Target** at liquidity or structure in the trade direction.

### Two setup types
| | Type A — continuation (images 2, 3/6, 4, 8) | Type B — reversal (images 1, 5, 7) |
|---|---|---|
| break | BOS in the existing trend | CHoCH / MSS against the prior trend |
| liquidity before the OB | not required | **external** liquidity (prior high/low) taken by the origin's wick |
| liquidity on the retracement | **inducement**: internal swings / trendline liquidity formed after the BOS, swept into the OB | image 1: BSL swept into the zone; images 5/7: not emphasised |
| FVG | images 3/6 (adjacent to the OB) | image 7 (two FVGs) |
| target | external liquidity at / beyond the impulse extreme (5–6 R) | the next swing / old lows (image 1: 1.5 R) |

### Subjective or not fixed by the images
These are not inferable and **not invented** here; the bot's existing values are
kept:
* the zone extent (one candle vs a base of 2–4 candles);
* what counts as "strong" displacement;
* which swing is "significant";
* how equal "equal highs" must be;
* how long a retracement may last;
* the exact stop buffer;
* **the target choice** — the images use 1.5 R, 5 R and 6 R with no single rule.

### What can be made deterministic
* break by candle close;
* OB = last opposite candle before the break;
* the origin = the leg's extreme;
* an FVG 3-candle gap;
* swings formed after the BOS (inducement);
* an older swing taken by the origin's extreme (external sweep);
* CHoCH by structure sequence;
* the dealing-range midpoint (premium/discount);
* unswept swing levels as targets.

## PART 3 — Audit of the current algorithm, verified in code

| area | what the code really does (`smc_core.py`) | matches the images? |
|---|---|---|
| swings | `find_swings`: fractal pivot with k=2 on both sides; usable only 2 candles later (no repaint) | yes |
| BOS / CHoCH | `find_bos_events`: close beyond the latest visible swing; each swing breaks once; BOS and CHoCH treated alike; no trend context | partly — no MSS/CHoCH distinction, no type A/B |
| OB | `find_order_block`: the **first** opposite candle walking back ≤ 20 candles from the break (`ob_pick=last`); zone = full candle range | **no** — in 54 % of setups this candle sits > 0.5 ATR from the move's origin (a mid-move pullback candle); single candle only |
| displacement / FVG | not computed | **no** |
| liquidity | `find_liquidity`: ≥ 2 pivots within $1 (`lq_tolerance_pips` 10), level **between the OB and the BOS level**, pivots from `ob.index − 80` (can be **older than the OB**), "swept" if any later low < the pool **average** | partly — similar to image 1/3/6 inducement, but not restricted to the retracement, needs *equal* swings, and the sweep test is loose |
| external sweep before the OB | `lq_allow_pre_ob` (off) | type B images rely on it |
| location | none | images enter in discount/premium (automatic when the OB is at the origin) |
| setup life | valid ≤ 80 candles after the BOS; dead on a **close** beyond the OB far side; pullback ≥ impulse + 2 candles; one trade per OB | consistent |
| freshness | revisits allowed; the first candle of each visit decides | the images show first returns; not enforced |
| entry | v2: the touch candle must close back outside the zone → market at that close | the images enter *at* the zone (proximal edge); v2 enters ~$2 beyond it |
| stop | OB far edge ± 4 pips | yes |
| target | fixed 4 R | the images use liquidity (1.5–6 R) |
| reward check | none | implied |
| management | break-even at 2 R (+2 pips); Friday 16:00 NY close; ≤ 3 trades/day (+2 if quality ≥ 5); one position | not in the images (neutral) |
| quality score | small OB +2, ≥ 3-touch pool +2, impulse ≤ 2 candles +1, slow pullback +1, first NY hour +2; min 1 | not image-based |

**Verified defects or dead code (from the code audit):**
* `entry_on_retouch` and `bos_max_age` have no effect on trading.
* `max_impulse_bars`, `min_pullback_bars`, `sl_use_wick` and `ob_max_body_ratio`
  are inert at the defaults.
* `utc_start` / `utc_end` are fallbacks only.
* The liquidity sweep test accepts a wick just under the pool *average*.
* Live sets `risk_percent` and `close_at_session_end` from the command line.

## PART 4 — Parameter inventory (all 71)
Verdict codes:

| code | meaning |
|---|---|
| K | keep |
| R | revise / test |
| X | unused or inert — candidate for removal or a documentation fix |
| J | must be evaluated jointly with another parameter |

Tested results are in Part 7.

| parameter | value | implementation (verified) | role vs images | verdict |
|---|---|---|---|---|
| symbol | XAUUSD | instrument | — | K |
| timeframe | M5 | analysis TF | images are TF-agnostic; M5 kept by mandate | K |
| pip_size | 0.10 | unit for all *_pips | — | K |
| contract_size | 100 | lot math; live uses the broker value | — | K |
| swing_lookback | 2 | fractal pivot, k-candle delay | defines "swing"; images cannot fix k | K (stage-1 tests: k=1 not robust) |
| bos_max_age | 80 | **only the window length** | — | X (doc/rename) J with ob_valid_bars |
| ob_search_bars | 20 | OB search depth | must reach the origin; the images' origins are within ~10 candles | K |
| ob_pick | last | first opposite candle from the break | images: the origin | R (origin tested: worse) |
| ob_use_body | False | full range | images draw the full range or a base | K |
| sl_use_wick | True | inert unless body zone | — | X |
| ob_require_small_body | False | off | not in images | K |
| ob_max_body_ratio | 1.0 | inert | — | X |
| ob_valid_bars | 80 | setup life | images: long retracements (img 4/5 ≫ 80 candles on M5?) — unknown TF | K, J with bos_max_age |
| max_impulse_bars | 20 | inert (≤ ob_search_bars) | — | X |
| min_pullback_bars | 3 | inert (impulse + 2 ≥ 3) | — | X |
| pullback_extra_bars | 2 | retracement ≥ impulse + 2 | images: retracements take time | K |
| entry_on_retouch | True | **dead code** | — | X |
| fail_on_touch | False | if True, a failed first touch kills the setup | freshness proxy | K (first-touch tested: worse) |
| cancel_on_opposite_break | False | off | — | K |
| lq_tolerance_pips | 10 | equal-level tolerance ($1) | images: equal highs/lows | K |
| lq_min_touches | 2 | ≥ 2 equal pivots | images 2/8: single swings or a trendline also count | R (single swing = inducement: tested worse) |
| lq_lookback_bars | 80 | pivots from OB − 80 | images: liquidity *after* the BOS | R (post-BOS only: tested worse) |
| lq_require_between_bos | True | pool between the OB and the BOS level | matches images 1/3 | K |
| lq_max_distance_pips | 0 (off) | — | — | K |
| lq_sweep_within_bars | 0 (off) | — | — | K |
| lq_allow_pre_ob | False | allows a pool swept before the OB | type B (img 7) | K (allowing: worse); see `pre_sweep` |
| sl_buffer_pips | 4 | stop beyond the OB | images: just beyond the zone | K |
| rr | 4 | fixed target | images: liquidity targets | K (liquidity targets tested: worse) |
| be_trigger_r | 2 | break-even at 2 R | not in images | K (no BE: ≈ same for v2) |
| be_cost_pips | 2 | BE + 2 pips | — | K |
| trail_steps / trail_start_r / trail_gap_r | off / 2 / 1 | off | not in images | K |
| min_sl_pips / max_sl_pips | 4 / 150 | stop band | — | K |
| risk_percent | 0.5 (live 1 %) | sizing | account level | K (not part of research) |
| session_tz / start / end | NY 08–17 | session | not in images | K |
| utc_start / utc_end | 13/21 | fallback only | — | X |
| trade_weekends | False | — | — | K |
| close_at_session_end | False | — | — | K |
| quality_* (5 weights), ob_small_pips, lq_strong_touches, sharp_impulse_bars, slow_return_ratio, first_hour_* | see Config | additive score | not image-based; min_quality=1 barely filters | K (a natural home for image confluences as *scores*) J |
| second_open_* | −1 | off | — | X |
| min_quality | 1 | score gate | — | K |
| amd_* (7) | off | AMD bias | not in images | K (off) |
| trend_filter / trend_ema | off / 50 | HTF EMA | not in images | K (off) |
| entry_confirm_close | True (v2) | close back outside the zone | images enter at the zone | K (M1 / inside-zone entries tested separately: worse) |
| friday_close | 16:00 NY | flatten Friday | — | K |
| max_trades_per_day / extra / good_quality | 3 / 2 / 5 | daily cap | — | K |

**Missing mechanisms** (proposed in Part 5, tested in Part 7):
* displacement;
* FVG–OB association;
* origin OB;
* inducement after the BOS;
* external sweep at the origin;
* CHoCH flag;
* premium/discount;
* structural stop;
* liquidity targets with a minimum RR;
* a multi-candle base OB (not tested).

## PART 5 — New mechanisms (definitions; all computed from closed M5 candles only)
| mechanism | images | definition | interactions |
|---|---|---|---|
| origin OB | all | last opposite candle within 3 candles of the leg's extreme, whose far edge is ≤ 0.25 ATR from the extreme | replaces `ob_pick` |
| FVG anchor | 3/6 | `low[j+2] > high[j]` (buy), j+2 ≤ BOS candle | with any OB choice |
| FVG anywhere | 3/6, 7 | a 3-candle gap anywhere in [OB, BOS] | — |
| displacement | all | a candle in (OB, BOS] with body ≥ 1.0 ATR14 and ≥ 60 % of range | thresholds fixed a priori |
| inducement | 2, 3/6, 8, 1 | ≥ 1 confirmed swing low (buy) formed **after** the BOS candle, above the OB, before the touch (swept by the touch itself) | replaces / augments `lq_*` |
| internal equal lows | 2 | ≥ 2 such swings within `lq_tolerance` | — |
| external sweep at origin | 1, 5, 7 | the leg extreme traded through an older, still-unswept confirmed swing (≤ 288 candles back) | type B |
| CHoCH | 1, 5, 7 | the break's direction ≠ the previous break's direction | type B |
| discount / premium | all | entry ≤ midpoint of [leg extreme, range extreme since the BOS] (buy) | — |
| structural stop | 1, 3, 8 | beyond min(OB far edge, leg extreme) + 4 pips | — |
| liquidity target | 3, 4, 8 | the nearest **unswept** level (range extreme, then unswept swings ≤ 600 candles) giving ≥ 2 R; otherwise reject | — |
| range target | 4 | the dealing-range extreme, ≥ 2 R | — |

**Look-ahead test:** all flags computed on data cut 8 000 candles early are
**identical** for 9 055 of 9 055 earlier candidates.

## PART 6 — The intended strategy (image model, deterministic)
* **Mandatory:**
  * a close-based break of a confirmed swing;
  * an OB at the origin of that leg;
  * displacement with an FVG;
  * for type A, inducement (internal swing after the BOS) taken by the return;
  * for type B, external liquidity taken by the origin and a CHoCH;
  * entry in discount/premium.
* **Optional:** first touch, equal (≥ 2) internal swings, FVG adjacency,
  displacement strength, quality score.
* **Invalidation:**
  * a close beyond the OB far side;
  * 80 candles since the BOS;
  * one trade per OB.
* **Entry:** v2's (unchanged by mandate).
* **Stop:** beyond the OB far edge (+ 4 pips).
* **Target:** fixed 4 R vs liquidity ≥ 2 R (tested).
* **Management:** unchanged.

These are the predefined models IM-A, IM-B and IM-AB (Part 7). They were
written down **before** the results were seen.

## PART 7 — Results (v2 unless noted)
Each change is applied alone to v2. Periods: P1 Jul–Dec 2025, P2 Jan–Jun 2026,
P3 Jul–Nov 2026.

Glossary for the table:
* **IM-A** — continuation model (origin OB + FVG + inducement + discount).
* **IM-B** — reversal model (origin OB + external sweep + CHoCH + FVG +
  discount).
* **IM-F** — bot's OB + FVG anchor + inducement + discount.
* **IM-Fc** — bot's OB + FVG anchor + current liquidity rule + discount.

| group | change | P1 R | P2 R | P3 R | all R | trades | avg R | PF | max DD | removed (R) | added (R) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| — | **v2 as is** | +24.3 | +28.0 | +21.7 | **+74.0** | 241 | 0.31 | 1.48 | 18.6 % | — | — |
| OB | FVG anchored at the OB | +32.8 | +21.2 | +11.0 | +65.1 | 80 | **0.81** | **2.50** | **7.3 %** | 164 (+5.8) | 3 (−3.1) |
| OB | FVG anywhere in the displacement | +27.5 | +14.5 | +14.3 | +56.3 | 149 | 0.38 | 1.60 | 10.1 % | 100 (+14.5) | 8 (−3.2) |
| OB | origin OB | +5.4 | +24.3 | +8.9 | +38.6 | 211 | 0.18 | 1.28 | 25.7 % | 99 (+39.5) | 69 (+4.1) |
| OB | origin OB + FVG | +2.8 | +27.7 | +10.4 | +40.9 | 136 | 0.30 | 1.48 | 17.7 % | 160 (+31.7) | 55 (−1.5) |
| LIQ | inducement instead of the current rule | +34.2 | +13.5 | +0.5 | +48.2 | 488 | 0.10 | 1.15 | 25.4 % | 72 (+14.7) | 319 (−3.4) |
| LIQ | internal equal lows/highs | +3.8 | +23.7 | −0.7 | +26.8 | 283 | 0.10 | 1.14 | 16.9 % | 103 (+42.2) | 145 (−4.0) |
| LIQ | current OR inducement | +35.1 | +12.3 | −6.5 | +41.0 | 511 | 0.08 | 1.12 | 23.3 % | 44 (+25.0) | 314 (−4.3) |
| LIQ | no liquidity condition | +6.4 | +20.3 | −21.5 | +5.2 | 707 | 0.01 | 1.01 | 31.1 % | 66 (+12.7) | 533 (−35.4) |
| TYPE | external sweep at the origin | +6.9 | +23.8 | +2.2 | +32.8 | 63 | 0.52 | 2.03 | 7.6 % | 179 (+45.2) | 1 (+4.0) |
| TYPE | CHoCH only | +1.5 | +14.7 | +15.8 | +32.0 | 170 | 0.19 | 1.29 | 15.3 % | 77 (+35.9) | 6 (−6.1) |
| TYPE | continuation BOS only | +16.7 | +17.5 | +1.8 | +36.0 | 84 | 0.43 | 1.65 | 9.7 % | 164 (+38.1) | 7 (+0.1) |
| LOC | entry in discount/premium | +14.9 | +16.5 | +22.9 | +54.4 | 213 | 0.26 | 1.39 | 21.7 % | 32 (+15.5) | 4 (−4.1) |
| DISP | displacement candle ≥ 1 ATR | +8.3 | +20.7 | +1.4 | +30.3 | 137 | 0.22 | 1.33 | 14.1 % | 111 (+42.6) | 7 (−1.1) |
| FRESH | first touch only | +12.4 | −4.7 | +24.0 | +31.7 | 75 | 0.42 | 1.70 | 17.2 % | 169 (+39.2) | 3 (−3.1) |
| SL | structural stop | +17.8 | +7.3 | +27.9 | +52.9 | 218 | 0.24 | 1.37 | 20.7 % | 25 (+22.3) | 2 (+8.0) |
| TP | nearest unswept liquidity ≥ 2 R | +4.9 | +10.5 | +5.5 | +20.9 | 233 | 0.09 | 1.14 | 21.0 % | — | — |
| TP | dealing-range extreme ≥ 2 R | +5.9 | +12.9 | +9.8 | +28.7 | 158 | 0.18 | 1.29 | 15.1 % | — | — |
| MGMT | no break-even | +35.9 | +29.3 | +7.3 | +72.6 | 240 | 0.30 | 1.42 | 16.4 % | — | — |
| MODEL | **IM-A continuation** | −5.6 | +30.9 | −0.3 | +24.9 | 213 | 0.12 | 1.17 | 28.9 % | 175 (+37.8) | 147 (−15.2) |
| MODEL | **IM-B reversal** | −1.9 | +1.6 | +2.9 | +2.6 | 48 | 0.06 | 1.09 | 6.9 % | 224 (+65.8) | 31 (−9.5) |
| MODEL | **IM-AB (A or B)** | −6.6 | +33.8 | −1.3 | +25.9 | 217 | 0.12 | 1.17 | 28.9 % | — | — |
| MODEL | **IM-F** | +10.6 | +30.6 | +9.4 | +50.5 | 120 | 0.42 | 1.65 | 6.2 % | 180 (+22.5) | 59 (−1.0) |
| MODEL | **IM-Fc** | +21.9 | +16.8 | +14.7 | +53.3 | 69 | 0.77 | 2.37 | 6.0 % | 174 (+18.6) | 2 (−2.1) |

**Per-trade view by period** (average R; v2 → change):
* FVG anchor: 0.28 → **1.31**, 0.35 → **0.66**, 0.29 → **0.48**. PF and drawdown
  better in all three periods. The advantage **decays** and the total R is lower
  in P2 and P3, because only a third of the trades remain.
* IM-Fc: 1.04 / 0.62 / 0.70 average R, positive in all periods, max DD 3–6 %.

**v1** (`results_v1.csv`): v1 as is +7.9 R (−33.9 / +14.4 / +27.4), PF 1.03,
max DD 34 %.
* **FVG anchor:** +35.6 R (+3.4 / +20.5 / +11.7), PF 1.55.
* **External sweep at the origin:** +32.9 R, PF 1.64.
* **No break-even:** +37.7 R.
* **Image models:** IM-A −36.3 R, IM-B −13.7 R.
* **Inducement:** −68.5 R.
* **No liquidity condition:** −113.8 R.

## PART 8 — Re-assessment of earlier research
| earlier claim | still valid? |
|---|---|
| "FVG-anchored OB improves v2 and v1" | **Partly.** Better per trade and in drawdown in every period for both versions. But its total R is below v2 in P2 and P3, and the advantage decays. The earlier single-test p = 0.004 does **not** survive correction for ~35 variants tried (≈ 0.16). **Not established.** |
| "origin OB is worse" | confirmed, in both versions and all periods but P2 |
| "structural stop ≈ neutral / worse" | confirmed (v2 −21 R; v1 −9 R) |
| "liquidity targets are worse than 4 R" | confirmed for both targets in all periods. Diagnosis: the same hit rate, a smaller reward, and price runs *through* the liquidity |
| "first touch only is worse" | confirmed for totals (v2 −42 R) |
| "displacement-strength filter is worse" | confirmed |
| baseline parity | the no-gate engine + the re-applied rule reproduces v2 exactly (241 trades, +74.01 R) |
| look-ahead | all flags identical on truncated data |

**New findings in this study:**
1. **The current "equal lows between OB and BOS" rule carries most of the edge.**
   Removing it takes v2 to +5 R and v1 to −114 R. Replacing it with the images'
   inducement definition is clearly worse.
2. **The faithful image models (IM-A, IM-B, IM-AB) underperform v2 in both
   versions.** Read as literal rules, the images describe setups that occur often
   on M5 gold and carry little edge there. The bot's narrower definition is
   better.
3. **The setups v2 trades are mostly in discount/premium already (83 %),** so a
   location filter adds little.

## PART 9 — Constraints honoured
* M5 only; no M1.
* No changes to `smc_core.py` or `live_trade.py`; no bot interrupted; nothing
  deployed.
* smc_core functions were wrapped only inside the research process.
* No existing journal, state, config or log file was written.

## PART 10 — Conclusions and recommendation
### Data limitation (decisive)
* 17 months of M5, about 240 v2 trades; per-variant samples of 50–250 trades.
* Every period-level difference below ~15 R is within noise.
* **There is no independent out-of-sample data yet.** The Dukascopy 2015–2025 M5
  download has been restarted (resumable, tab "dukascopy download"). It is
  throttled by the server and needs many hours.

### What to do
1. **Keep v2 as it is for now.** No tested change, nor the literal image model,
   beats v2's total result in all periods. The best per-trade candidates are not
   statistically established after the multiple-testing correction.
2. **Candidate for a separate demo test:** **v2 + FVG anchor at the OB**
   (option `ob_require_fvg`).
   * About a third of the trades.
   * 2–4× the average R per trade.
   * Drawdown roughly halved, in every period, for both versions.
   * Expected total R similar or lower.
   * Risk: the advantage shrank in the latest period.
3. **Second candidate (more image-faithful, type B):** "external sweep at the
   origin" required. v2 PF 2.03 / avg 0.52 R; v1 +32.9 R. It is volatile across
   periods, so it should only be tested **after** the Dukascopy data.
4. **Do not adopt:**
   * liquidity-based TP;
   * structural stop;
   * origin OB;
   * inducement in place of the current liquidity rule;
   * a displacement threshold;
   * first touch only;
   * a discount filter;
   * the literal image models.

   Each was measurably worse, in both versions.
5. **Code hygiene:** remove or document the dead and inert parameters (Part 4,
   code X) in a separate PATCH release, with no change in behaviour.

### Implementation plan for an isolated demo version (not done; needs your approval)
1. **Code:**
   * Add `Config.ob_require_fvg: bool = False` and, optionally,
     `require_origin_sweep: bool = False` to `smc_core.py`. Defaults keep v2
     byte-for-byte.
   * Implement both exactly as in `sa_lab.py`.
   * Add tests:
     * parity with this research;
     * truncation (no look-ahead);
     * the bull/bear FVG cases.
2. **Version:** v2.5.0 (MINOR, options default off). Tag and push only after your
   approval.
3. **Run as a separate demo instance:**
   * `--set ob_require_fvg=true`;
   * its own magic number;
   * its own journal, setups ledger, state and log;
   * on an account the old v1 copy does not trade.
4. **Re-run this audit on Dukascopy 2015–2025** (`research/dukascopy/`) before
   any default change.
5. **Compare demo against backtest after ≥ 40 trades or 3 months.**
