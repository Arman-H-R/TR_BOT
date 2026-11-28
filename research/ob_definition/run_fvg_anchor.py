# -*- coding: utf-8 -*-
"""FVG-anchored OB: the bot's OB candle j (last opposite candle before the BOS)
is valid only if the next candle opens a Fair Value Gap against it:
bullish low[j+2] > high[j] (bearish high[j+2] < low[j]), with j+2 <= BOS candle.
Optional on top: displacement candle j+1 body >= 1 ATR14 and >= 60 % of its range;
first touch only. Research only."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
import smc_core as core
from research import engine as E
from research.v2 import params_from_config
from research.entry.entry_lab import VERSIONS
from research.entry_inside.run_inside import load
from research.ob_definition import ob_lab as OB
from research.ob_rules.run_ob_rules import stats
OUT = os.path.join(ROOT, "reports", "ob_definition")

df = load(); m = E.market(df)
bars = core.Bars.from_dataframe(df[["open", "high", "low", "close"]]); atr = OB.atr14(bars)
end = df.index[-1]; last12 = end - pd.DateOffset(months=12)
P = {"last 12 months": (last12, end + pd.Timedelta(minutes=5)),
     "earlier Jul-Nov 2025": (pd.Timestamp("2025-07-01", tz="UTC"), last12),
     "all data": (pd.Timestamp("2025-07-01", tz="UTC"), end + pd.Timedelta(minutes=5))}
rows, monthly = [], []
for v in ("v1", "v2"):
    cfg = VERSIONS[v]; c = E.candidates_fast(df, cfg); p = params_from_config(cfg, **E.COSTS["real"])
    j = np.searchsorted(m.time.asi8, c.ob_time.to_numpy().astype(np.int64)); b = (c.i - c.age).to_numpy(); d = c.d.to_numpy()
    fvg = np.array([(j[k] + 2 <= b[k]) and ((m.l[j[k] + 2] > m.h[j[k]]) if d[k] > 0 else (m.h[j[k] + 2] < m.l[j[k]])) for k in range(len(c))])
    disp = np.array([(lambda body, rng: body >= OB.DISP_BODY_ATR * atr[j[k]] and rng > 0 and body / rng >= OB.DISP_BODY_RANGE)(
        (m.c[j[k] + 1] - m.o[j[k] + 1]) * d[k], m.h[j[k] + 1] - m.l[j[k] + 1]) for k in range(len(c))])
    first = c.touch_n.to_numpy() == 1
    ok = E.eligible(c, m, p)
    for name, mask in (("current OB (bot today)", ok), ("FVG-anchored OB", ok & fvg),
                       ("FVG-anchored + displacement body", ok & fvg & disp),
                       ("FVG-anchored + first touch", ok & fvg & first)):
        sig = E.select(c, mask); t = E.simulate(sig, m, p, E.quality(sig, m, p) if len(sig) else np.zeros(0, int))
        t.to_csv(os.path.join(OUT, f"trades_{v}_{name.split(' (')[0].replace(' ', '_').replace('+', 'and')}.csv"), index=False)
        for pn, (a, bb) in P.items():
            rows.append(dict(version=v, ob_definition=name, period=pn, **stats(t[(t.entry_time >= a) & (t.entry_time < bb)])))
        tt = t[t.entry_time >= last12]
        for mo, g in tt.groupby(tt.entry_time.dt.strftime("%Y-%m")):
            monthly.append(dict(version=v, ob_definition=name, month=mo, trades=len(g), R=round(g.r.sum(), 1)))
    print(v, "share of eligible setups with an FVG-anchored OB: %.0f%%, + displacement body: %.0f%%" % (fvg[ok].mean()*100, (fvg & disp)[ok].mean()*100))
r = pd.DataFrame(rows); r.to_csv(os.path.join(OUT, "results_fvg_anchor.csv"), index=False)
pd.DataFrame(monthly).to_csv(os.path.join(OUT, "monthly_fvg_anchor.csv"), index=False)
pd.set_option("display.width", 250); print(r.to_string(index=False))
