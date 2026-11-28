# -*- coding: utf-8 -*-
"""Last 12 months: baseline vs inside-OB entry (A_signal, B_wait), v1 and v2.
Data: data/XAUUSD_M5_to_2026-11-25b.csv (newest broker export). Writes
reports/entry_inside/*.csv. Monthly return = compounded at 1 % risk per trade:
equity_end / equity_start - 1 within the calendar month."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from research import engine as E  # noqa: E402
from research.v2 import params_from_config  # noqa: E402
from research.entry_inside import inside_lab as IL  # noqa: E402

OUT = os.path.join(ROOT, "reports", "entry_inside")
os.makedirs(OUT, exist_ok=True)
RISK = 1.0
DATA = os.path.join(ROOT, "data", "XAUUSD_M5_to_2026-11-25b.csv")


def load():
    df = pd.read_csv(DATA)
    df["time"] = pd.to_datetime(df.time, utc=True)
    df = df.set_index("time").sort_index()
    df = df[~df.index.duplicated(keep="last")]
    df["spread_px"] = 0.30
    return df[["open", "high", "low", "close", "spread_px"]]


def block(t, s):
    """metrics for one group of trades (t) and its setups (s)."""
    r = t.r.to_numpy(float) if len(t) else np.zeros(0)
    eq = np.cumprod(1 + RISK / 100 * r) if len(r) else np.ones(0)
    pk = np.maximum.accumulate(np.r_[1.0, eq])[1:] if len(r) else np.ones(0)
    wins, losses = r[r > 0.05], r[r < -0.05]
    gp, gl = r[r > 0].sum(), -r[r < 0].sum()
    return {"trades": len(r), "wins": len(wins), "losses": len(losses),
            "win %": round(len(wins) / len(r) * 100, 1) if len(r) else 0.0,
            "R": round(r.sum(), 2), "avg R": round(r.mean(), 3) if len(r) else 0.0,
            "PF": round(gp / gl, 2) if gl > 0 else (None if not len(r) else float("inf")),
            "return %": round((eq[-1] - 1) * 100, 2) if len(r) else 0.0,
            "max DD %": round(float(((pk - eq) / pk).max() * 100), 2) if len(r) else 0.0,
            "avg entry dist $": round(float(t.edge_dist.mean()), 2) if len(t) else None,
            "avg SL pips": round(float(t.risk_pips.mean()), 1) if len(t) else None,
            "rejected: outside OB": int((s.status.isin(["price outside the OB at execution",
                                                        "price never inside the OB while valid"])).sum()) if len(s) else 0,
            "executed inside OB": int(t.in_zone.sum()) if len(t) else 0}


def main():
    df = load()
    m = E.market(df)
    end = df.index[-1]
    a = end - pd.DateOffset(months=12)
    print("data", df.index[0], "..", end, "| window", a, "..", end, flush=True)
    rows, summ, chk = [], [], []
    for v in ("v1", "v2"):
        cfg = IL.VERSIONS[v]
        c = E.candidates_fast(df, cfg)
        ref = E.run(c, m, params_from_config(cfg, **E.COSTS["real"]))
        res = {}
        for mode in ("baseline", "A_signal", "B_wait"):
            t, s = IL.run(df, v, mode, m=m, c=c)
            t = t[(t.entry_time >= a)] if len(t) else t
            s = s[(s.signal_time >= a)] if len(s) else s
            res[mode] = (t, s)
            t.to_csv(os.path.join(OUT, f"trades_{v}_{mode}.csv"), index=False)
            s.to_csv(os.path.join(OUT, f"setups_{v}_{mode}.csv"), index=False)
        # baseline must reproduce the verified engine exactly
        tb = res["baseline"][0]
        rr = ref[ref.entry_time >= a]
        ok = len(tb) == len(rr) and np.allclose(tb.r.values, rr.r.values) and (tb.i.values == rr.i.values).all()
        chk.append(dict(version=v, baseline_trades=len(tb), engine_trades=len(rr),
                        baseline_R=round(tb.r.sum(), 2), engine_R=round(rr.r.sum(), 2), identical=ok))
        for mode, (t, s) in res.items():
            mt = t.entry_time.dt.strftime("%Y-%m") if len(t) else pd.Series(dtype=str)
            ms = s.signal_time.dt.strftime("%Y-%m") if len(s) else pd.Series(dtype=str)
            for mon in sorted(set(mt) | set(ms)):
                rows.append(dict(version=v, entry=mode, month=mon,
                                 **block(t[mt == mon] if len(t) else t, s[ms == mon] if len(s) else s)))
            tot = block(t, s)
            months = pd.Series([r["R"] for r in rows if r["version"] == v and r["entry"] == mode])
            tot["positive months"] = f"{int((months > 0).sum())}/{len(months)}"
            if len(s):
                tot["setups (signals)"] = len(s)
                for k_, n_ in s.status.value_counts().items():
                    tot[f"status: {k_}"] = int(n_)
            summ.append(dict(version=v, entry=mode, **tot))
    pd.DataFrame(chk).to_csv(os.path.join(OUT, "baseline_check.csv"), index=False)
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "monthly.csv"), index=False)
    pd.DataFrame(summ).to_csv(os.path.join(OUT, "summary_12m.csv"), index=False)
    pd.set_option("display.width", 300)
    pd.set_option("display.max_columns", 40)
    print(pd.DataFrame(chk).to_string(index=False))
    print(pd.DataFrame(summ).T.to_string())
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    main()
