# -*- coding: utf-8 -*-
"""Inside-OB entry with intrabar price checks (real ticks), last 12 months,
v1 and v2, checks every 10 s / 20 s / every tick. Same monthly metrics as
run_inside.py (baseline numbers come from there). Writes reports/entry_inside/."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import pandas as pd  # noqa: E402
from research import engine as E  # noqa: E402
from research.entry_inside import tick_lab as T  # noqa: E402
from research.entry_inside.run_inside import load, block, OUT  # noqa: E402


def main():
    df = load()
    m = E.market(df)
    a = df.index[-1] - pd.DateOffset(months=12)
    rows, summ = [], []
    for v in ("v1", "v2"):
        S, m, p, cfg = T.setups(df, v, m=m)
        S = S[S.end >= a.value]
        for poll, name in ((10, "ticks_10s"), (20, "ticks_20s"), (0, "ticks_every")):
            t, s = T.simulate(S, m, p, cfg, poll)
            t = t[t.entry_time >= a] if len(t) else t
            s = s[s.signal_time >= a] if len(s) else s
            t.to_csv(os.path.join(OUT, f"trades_{v}_{name}.csv"), index=False)
            s.to_csv(os.path.join(OUT, f"setups_{v}_{name}.csv"), index=False)
            mt = t.entry_time.dt.strftime("%Y-%m") if len(t) else pd.Series(dtype=str)
            ms = s.signal_time.dt.strftime("%Y-%m")
            mon_r = []
            for mon in sorted(set(mt) | set(ms)):
                b = block(t[mt == mon] if len(t) else t, s[ms == mon])
                mon_r.append(b["R"])
                rows.append(dict(version=v, entry=name, month=mon, **b))
            tot = block(t, s)
            tot["positive months"] = f"{sum(x > 0 for x in mon_r)}/{len(mon_r)}"
            tot["setups (signals)"] = len(s)
            for k_, n_ in s.status.value_counts().items():
                tot[f"status: {k_}"] = int(n_)
            if len(t):
                tot["median wait to entry (min)"] = round(float(t.wait_min.median()), 1)
            summ.append(dict(version=v, entry=name, **tot))
            print(v, name, tot["trades"], tot["R"], flush=True)
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "monthly_ticks.csv"), index=False)
    pd.DataFrame(summ).to_csv(os.path.join(OUT, "summary_12m_ticks.csv"), index=False)
    pd.set_option("display.width", 300)
    pd.set_option("display.max_columns", 40)
    print(pd.DataFrame(summ).T.to_string())


if __name__ == "__main__":
    main()
