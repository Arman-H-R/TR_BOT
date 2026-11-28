# -*- coding: utf-8 -*-
"""
Research only: two Order-Block rules on top of v1 and v2 (nothing else changes).

  first  : FIRST TOUCH ONLY - a setup may only trade on price's first return to
           the OB after the BOS (candidate touch_n == 1). If that first visit is
           not tradable (too fast, no liquidity, outside session, no v2 close
           confirmation, ...), the OB counts as used and is never traded.
  fvg    : the displacement leg from the OB to the BOS must contain a Fair Value
           Gap: 3 consecutive candles (a, b, c) inside [OB .. BOS] with
           low[c] > high[a] (bullish) / high[c] < low[a] (bearish).
  fvg_adj: stricter - the FIRST gap of the leg must be the one opened right after
           the OB: candle a = the OB candle, b = the displacement candle.
Everything else is each version's own logic through research/engine.py (verified
1:1 against backtest.run). Realistic costs, 1 % risk compounded. Newest broker data.
"""
import os
import sys
from dataclasses import replace

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from research import engine as E  # noqa: E402
from research.v2 import params_from_config  # noqa: E402
from research.entry.entry_lab import VERSIONS  # noqa: E402
from research.entry_inside.run_inside import load  # noqa: E402

OUT = os.path.join(ROOT, "reports", "ob_rules")
os.makedirs(OUT, exist_ok=True)
RISK = 1.0


def fvg_masks(c, m):
    tns = m.time.asi8
    oi = np.searchsorted(tns, c.ob_time.to_numpy().astype(np.int64))
    bi = (c.i - c.age).to_numpy()
    d = c.d.to_numpy()
    any_, adj = np.zeros(len(c), bool), np.zeros(len(c), bool)
    for k in range(len(c)):
        o, b0 = oi[k], bi[k]
        # candles (a, a+1, a+2) with a+2 <= BOS candle; a = the OB candle itself is the classic case
        for a in range(o, b0 - 1):
            if (m.l[a + 2] > m.h[a]) if d[k] > 0 else (m.h[a + 2] < m.l[a]):
                any_[k] = True
                adj[k] = adj[k] or a == o
                break
    return any_, adj


def stats(t):
    r = t.r.to_numpy(float)
    if not len(r):
        return dict(trades=0)
    eq = np.cumprod(1 + RISK / 100 * r)
    pk = np.maximum.accumulate(np.r_[1.0, eq])[1:]
    mon = t.groupby(t.entry_time.dt.strftime("%Y-%m")).r.sum()
    return dict(trades=len(r), wins=int((r > 0.05).sum()), losses=int((r < -0.05).sum()),
                win_pct=round((r > 0.05).mean() * 100, 1), R=round(r.sum(), 1), avg_R=round(r.mean(), 3),
                PF=round(r[r > 0].sum() / -r[r < 0].sum(), 2), ret_pct=round((eq[-1] - 1) * 100, 1),
                max_dd_pct=round(float(((pk - eq) / pk).max() * 100), 1),
                pos_months=f"{int((mon > 0).sum())}/{len(mon)}")


def main():
    df = load()
    m = E.market(df)
    end = df.index[-1]
    last12 = end - pd.DateOffset(months=12)
    periods = {"last 12 months": (last12, end + pd.Timedelta(minutes=5)),
               "earlier Jul-Nov 2025": (pd.Timestamp("2025-07-01", tz="UTC"), last12),
               "all data": (pd.Timestamp("2025-07-01", tz="UTC"), end + pd.Timedelta(minutes=5))}
    rows, monthly = [], []
    for v in ("v1", "v2"):
        cfg = VERSIONS[v]
        c = E.candidates_fast(df, cfg)
        p = params_from_config(cfg, **E.COSTS["real"])
        f_any, f_adj = fvg_masks(c, m)
        first = c.touch_n.to_numpy() == 1
        base_ok = E.eligible(c, m, p)
        variants = {"original": base_ok, "first touch": base_ok & first, "FVG": base_ok & f_any,
                    "FVG adjacent": base_ok & f_adj, "first touch + FVG": base_ok & first & f_any,
                    "first touch + FVG adjacent": base_ok & first & f_adj}
        for name, ok in variants.items():
            sig = E.select(c, ok)
            t = E.simulate(sig, m, p, E.quality(sig, m, p) if len(sig) else np.zeros(0, int))
            t.to_csv(os.path.join(OUT, f"trades_{v}_{name.replace(' ', '_').replace('+', 'and')}.csv"), index=False)
            for pn, (a, b) in periods.items():
                tt = t[(t.entry_time >= a) & (t.entry_time < b)]
                rows.append(dict(version=v, variant=name, period=pn, **stats(tt)))
            tt = t[t.entry_time >= last12]
            for mo, g in tt.groupby(tt.entry_time.dt.strftime("%Y-%m")):
                monthly.append(dict(version=v, variant=name, month=mo, trades=len(g), R=round(g.r.sum(), 1)))
        print(v, "setups with FVG in the leg: %.0f%%, adjacent: %.0f%%, first-touch candidates: %.0f%%"
              % (f_any[base_ok].mean() * 100, f_adj[base_ok].mean() * 100, first[base_ok].mean() * 100), flush=True)
    res = pd.DataFrame(rows)
    res.to_csv(os.path.join(OUT, "ob_rules_results.csv"), index=False)
    mon = pd.DataFrame(monthly)
    mon.to_csv(os.path.join(OUT, "ob_rules_monthly.csv"), index=False)
    pd.set_option("display.width", 250)
    print(res.to_string(index=False))
    for v in ("v1", "v2"):
        print(v)
        print(mon[mon.version == v].pivot_table(index="month", columns="variant", values="R").round(1).to_string())


if __name__ == "__main__":
    main()
