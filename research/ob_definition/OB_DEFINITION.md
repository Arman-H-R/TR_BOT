# Order Block — a strict, testable definition for TR_BOT (XAUUSD M5)

**Status:** research only. `smc_core.py`, `live_trade.py`, v1/v2 configs and
the live bot are unchanged.
* **Code:** `research/ob_definition/` (`ob_lab.py`, `run_ob_definition.py`,
  `run_fvg_anchor.py`).
* **Results:** `reports/ob_definition/`.
* **Data:** broker M5, Jul 2025 – Nov 2026.

**What stays unchanged in every test:** entry, exits, risk (1 %, compounded),
session, liquidity rule and costs (spread 0.30 + 0.05 slippage + 5 USD/lot).

## 0. Sources and how much to trust them
Order Blocks, FVGs, displacement, BOS/CHoCH and mitigation are **practitioner
conventions** (ICT / SMC teaching material and the reference images supplied).
There is no peer-reviewed definition and no published evidence that they work.
This report keeps four things apart:
* **convention** — how SMC material describes it;
* **interpretation** — how that becomes a rule;
* **hypothesis** — a measurable rule not yet tested;
* **evidence** — what our own backtests show, with their limits.

Convention, consistent across the supplied images:
* An OB is the **last opposite candle before a displacement** that breaks
  structure.
* The displacement leaves **FVG(s)**.
* Liquidity is swept before the OB forms (image 2) or between the OB and the
  BOS (image 1, "BSL").
* Entry is when price returns to the OB, with the stop beyond it.

## 1. Definition (recommended)
> A **valid Order Block** is the last opposite-coloured M5 candle before a
> structure break, **from which the next candle opens a Fair Value Gap**. Its
> zone is that candle's full high–low range. It stays tradable until it is
> traded once, expires (80 candles) or is invalidated by a candle **closing**
> beyond its far side.

What the evidence says about this choice:
* **Kept: the "FVG anchor".** It is the measurable form of "the OB is the
  source of the displacement".
* **Rejected as mandatory: "the OB must sit at the leg's lowest point"**
  (origin). We tested it and it made results worse (§11).

## 2. Bullish OB, step by step
1. **Swing high:** a candle whose high is above the 2 candles before and the 2
   after (k = 2). It becomes known only when those 2 later candles have closed.
2. **BOS / CHoCH:** a candle **closes** above the most recent known swing high.
   That is break candle *b*; a wick through it does not count.
3. **OB candle:** walk back from *b − 1* at most 20 candles. The first
   **bearish** candle (close < open) is *j*.
4. **FVG anchor:** `low[j+2] > high[j]` and `j + 2 ≤ b`. The candle after the OB
   must displace far enough that the candle after that never trades back into
   the OB's high. If not → **no OB**.
5. **Span:** 1 ≤ b − j ≤ 20.
6. **Zone:** top = high[j], bottom = low[j]. Entry edge = top; stop = bottom −
   4 pips (unchanged).
7. **Liquidity:** v2's rule is unchanged. A pool of ≥ 2 roughly equal lows
   (within $1) sits above the OB and below the BOS level, and has been swept by
   the time of the touch.

## 3. Bearish OB, step by step
The mirror image of §2:
* **Swing low**, then a candle **closes** below it (break candle *b*).
* **OB candle:** the last **bullish** candle *j* within 20 candles before *b*.
* **FVG anchor:** `high[j+2] < low[j]` and `j + 2 ≤ b`.
* **Zone:** high[j]–low[j]. Entry edge = bottom; stop = top + 4 pips.
* **Liquidity:** a pool of ≥ 2 roughly equal highs below the OB and above the
  BOS level, swept by the time of the touch. This is image 1's "BSL".

## 4. Mandatory conditions
| # | condition | measurable rule |
|---|---|---|
| M1 | structure break | an M5 close beyond a confirmed swing (k = 2) |
| M2 | OB candle | last opposite-coloured candle before *b*, ≤ 20 candles back |
| M3 | FVG anchor (displacement) | `low[j+2] > high[j]` (bull) / `high[j+2] < low[j]` (bear), with j+2 ≤ b |
| M4 | liquidity | v2's existing rule (unchanged; see §5 on whether it should be mandatory) |
| M5 | pullback not too fast | v2's existing rule: at least max(3, span + 2) candles after the BOS |
| M6 | still valid at the touch | not invalidated, not expired, not traded (§6) |

## 5. Optional confluences: scored, never filtered without evidence
| confluence | measurable rule | tested as a hard filter? | result |
|---|---|---|---|
| OB at the leg origin (lowest point of the move) | OB low within 0.25 ATR of the leg's extreme, ≤ 3 candles before it | yes | **worse** (v2 +38.6 R vs +74.0) → do not require |
| strong displacement candle | candle j+1 body ≥ 1.0×ATR14 and ≥ 60 % of its range | yes (on top of M3) | fewer trades, total R down (v2 +17.8 vs +65.1) → score only |
| first touch only (fresh OB) | touch number = 1 | yes | **worse** (v2 +26.6 vs +65.1) → score only |
| sweep before the OB (image 2) | `lq_allow_pre_ob` | yes, as an additional permission | worse → keep off |
| several FVGs / large FVG | count and size in ATR | no | hypothesis |
| premium / discount | entry in the lower 50 % (bull) of the dealing range [leg low … highest high since the BOS, known at the touch] | no | hypothesis. An OB at the origin is in discount by construction, so this mainly grades OBs made inside the move |
| CHoCH vs BOS | the break is against the previous structure direction | no | hypothesis |
| higher-timeframe trend | H1/H4 EMA side | yes, in earlier research | no robust gain |

Liquidity (M4) is a confluence in principle. In TR_BOT it stays mandatory
because removing it was never tested in isolation. Changing that is a separate
experiment.

## 6. Freshness, mitigation and invalidation (all on closed M5 candles)
Bullish shown; bearish is the mirror. Mitigation and invalidation are
**different things**:

| state | rule | consequence |
|---|---|---|
| **fresh** | since the BOS close, no candle low ≤ OB high | tradable |
| **touched (partially mitigated)** | some low ≤ OB high, no low below the OB midpoint (50 %) | tradable; touch number recorded |
| **deeply mitigated** | some low < OB midpoint, but no **close** below OB low | tradable (v2 rule); record as lower quality — hypothesis |
| **invalidated** | an M5 candle **closes** below OB low | discarded for good |
| **expired** | more than 80 candles since the BOS, or the OB left the analysis window | discarded |
| **used** | the OB produced a trade (any outcome) | never traded again (one trade per OB, three locks in v2.4.1) |

A previous touch does **not** automatically disqualify an OB. Requiring the
first touch was tested and lowered results (§11). The touch number is kept as a
quality input.

## 7. Zone boundaries
* **Full candle range high[j]–low[j]: recommended.** It is deterministic, it
  is what the bot uses today, and in the one-parameter tests (research v3,
  stage 1) the body-only zone (`ob_use_body=True`) was clearly worse.
* **Body (open–close):** tighter stop, but more stop-outs on wick retests.
  Not recommended.
* **Mean threshold (50 % of the zone):** use it as a mitigation-depth
  *measure* (§6), not as the entry or stop.
* **Multi-candle OB** (the whole run of opposite candles): not recommended.
  The zone becomes ambiguous and the stop much wider.

## 8. Pseudocode (M5 only)
```
for each closed M5 candle i:
    update confirmed swings  (pivot p visible when i >= p + 2)
    if close[i] > last_swing_high (or < last_swing_low):      # BOS at b = i
        d   = +1 (or -1)
        j   = last candle in [b-20 .. b-1] with close<open (d=+1) / close>open (d=-1)
        if j is None or not (1 <= b-j <= 20):            continue
        if j+2 > b:                                       continue   # FVG not complete yet
        if d=+1 and not low[j+2] > high[j]:               continue   # FVG anchor
        if d=-1 and not high[j+2] < low[j]:               continue
        zone = (low[j], high[j]);  register setup(b, j, zone, d)
    for each registered setup s:
        if close[i] beyond s.far_edge  or  i - s.b > 80:  s.discard()    # invalidated / expired
        elif candle i touches s.entry_edge:
            s.touch_n += 1;  record mitigation depth
            if pullback_ok and liquidity_swept and v1/v2 entry rule:  signal(s); s.used = True
```
The only change from today's v2: the two FVG-anchor lines.

## 9. Examples (real data)
* **Valid (FVG-anchored):** in 17 months, 80 v2 trades.
  * Win rate 36 %, average +0.81 R per trade.
  * Example: Nov 4 2026, the BUY that reached +4 R in the Persian PDF.
* **Weak — the trade you flagged (SELL, May 7 2026):**
  * OB candle: 17:05 UTC, 4714.70–4719.46.
  * The candle two bars later had a high of 4715.82, back inside the OB, so
    **there is no FVG**.
  * Price then revisited the zone several times before entry (touch 3 for v1,
    touch 4 for v2).
  * Today's bot traded it. The FVG-anchored definition rejects it.
* **Invalid:** a candle closes beyond the OB's far side (for example
  Nov 13 2026, BUY OB 3879.73–3884.55, later broken), a BOS on a wick only,
  or an OB older than 80 candles.

## 10. Look-ahead and repainting risks
| risk | how it is handled |
|---|---|
| swing pivots repaint (a pivot needs future candles) | a pivot is used only when its 2 right-hand candles have closed |
| BOS on a forming candle | only closed candles are used |
| FVG needs candle j+2 | the OB is registered only when j+2 ≤ b, i.e. the FVG closed before or at the BOS |
| ATR | Wilder ATR uses candles ≤ j only |
| mitigation / invalidation | evaluated on closed candles |
| **test** | OBs detected on data cut 6 000 candles early are **identical** to those found on the full data (764 of 764) |

## 10b. Why the current OB is sometimes "unclear"
Today's rule takes the **first** opposite candle found walking back from the
break. In 54 % of setups that candle is more than 0.5 ATR away from the leg's
extreme: a small pullback candle in the middle of the move. The FVG anchor
keeps only OBs that really launched a displacement.

## 11. Evidence (backtests, realistic costs, 1 % risk)
| v2 variant | 17 months: trades | R | avg R | PF | max DD | last 12 m R | Jul–Nov 2025 R |
|---|---|---|---|---|---|---|---|
| current OB (v2 today) | 241 | +74.0 | 0.31 | 1.48 | 18.6 % | +58.7 | +15.3 |
| origin OB | 211 | +38.6 | 0.18 | 1.28 | 25.7 % | +36.6 | +2.0 |
| origin + FVG | 136 | +40.9 | 0.30 | 1.48 | 17.7 % | +37.9 | +2.9 |
| strict (origin + displacement + FVG) | 79 | +12.5 | 0.16 | 1.25 | 12.5 % | +13.4 | −0.9 |
| **FVG-anchored OB (recommended)** | **80** | **+65.1** | **0.81** | **2.50** | **7.3 %** | **+42.2** | **+22.9** |
| FVG-anchored + displacement body | 28 | +17.8 | 0.64 | 1.97 | 5.7 % | +15.0 | +2.8 |
| FVG-anchored + first touch | 45 | +26.6 | 0.59 | 2.02 | 9.3 % | +10.4 | +16.1 |

**v1:**
* current OB: +7.9 R, PF 1.03, max DD 34 %;
* FVG-anchored: **+35.6 R, PF 1.55, max DD 10 %**, better in both periods.

**Statistical check:** how often does a random subset of the original trades,
of the same size, reach the FVG-anchored average R?
* v2: p = 0.004.
* v1: p = 0.023.

About ten variants were tried on the same data, so treat the v1 result as
suggestive. The v2 result survives a simple multiple-testing correction.

**Limits:**
* One market regime (Jul 2025 – Nov 2026).
* 80 trades.
* The idea came from these data, so it is **not yet independently validated**.
* Month by month, v2 + FVG beat v2 in 6 of 13 months. The gain is in quality
  and drawdown, not in every month.

## 12. Implementation plan (not done)
1. **Config flag:** `ob_require_fvg: bool = False` (default off = v2 unchanged).
   In `find_order_block`, after choosing *j*, return `None` unless the FVG
   anchor holds (§2 step 4). Live and backtest share the function, so they stay
   identical.
2. **Tests:**
   * FVG anchor bull and bear;
   * no FVG before j+2 closes;
   * the truncation (look-ahead) test;
   * parity — `backtest.run` equals the research engine with the flag on.
3. **Independent validation before any default change:**
   * Dukascopy M5 2015–2025 (the download is incomplete: 30 of ~4 200 files);
   * a separate demo forward test as `v2.5-fvg` with `--set ob_require_fvg=true`.
4. **Only then** consider making it the default, as a MAJOR version
   (it changes how the bot trades).
