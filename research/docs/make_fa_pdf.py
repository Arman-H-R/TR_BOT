# -*- coding: utf-8 -*-
"""Builds reports/pdf/SMC_v1_v2_fa.pdf - a Persian (RTL) explainer of how v1 and
v2 trade, with diagrams and real XAUUSD examples, ending with a comparison.
All figures are SVG inside HTML; Edge prints the HTML to PDF (correct Persian
shaping). Numbers come from the research CSVs (last 12 months, real costs)."""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from research import engine as E  # noqa: E402
from research.entry.entry_lab import VERSIONS  # noqa: E402
from research.entry_inside.run_inside import load  # noqa: E402

OUT = os.path.join(ROOT, "reports", "pdf")
os.makedirs(OUT, exist_ok=True)
GREEN, RED, BLUE, ORANGE, GREY, PURPLE = "#16a34a", "#dc2626", "#2563eb", "#ea580c", "#6b7280", "#7c3aed"


# --------------------------------------------------------------------------- #
# SVG helpers
# --------------------------------------------------------------------------- #
class Chart:
    def __init__(self, w, h, lo, hi, n, pad_l=20, pad_r=120, pad_t=20, pad_b=30):
        self.w, self.h, self.lo, self.hi, self.n = w, h, lo, hi, n
        self.pl, self.pr, self.pt, self.pb = pad_l, pad_r, pad_t, pad_b
        self.parts = []

    def x(self, k):
        return self.pl + (k + 0.5) * (self.w - self.pl - self.pr) / self.n

    def y(self, p):
        return self.pt + (self.hi - p) / (self.hi - self.lo) * (self.h - self.pt - self.pb)

    def cw(self):
        return 0.62 * (self.w - self.pl - self.pr) / self.n

    def candles(self, ohlc, faded=()):
        for k, (o, h, l, c) in enumerate(ohlc):
            col = GREEN if c >= o else RED
            op = 0.35 if k in faded else 1.0
            x = self.x(k)
            self.parts.append(f'<line x1="{x:.1f}" y1="{self.y(h):.1f}" x2="{x:.1f}" y2="{self.y(l):.1f}" stroke="{col}" stroke-width="1.2" opacity="{op}"/>')
            top, bot = self.y(max(o, c)), self.y(min(o, c))
            self.parts.append(f'<rect x="{x - self.cw() / 2:.1f}" y="{top:.1f}" width="{self.cw():.1f}" height="{max(bot - top, 1):.1f}" fill="{col}" opacity="{op}"/>')

    def zone(self, k0, k1, lo, hi, col, label=None, op=0.18):
        x0, x1 = self.x(k0) - self.cw(), self.x(k1)
        self.parts.append(f'<rect x="{x0:.1f}" y="{self.y(hi):.1f}" width="{x1 - x0:.1f}" height="{self.y(lo) - self.y(hi):.1f}" fill="{col}" opacity="{op}" stroke="{col}" stroke-width="1"/>')
        if label:
            self.label(x1 + 4, (self.y(hi) + self.y(lo)) / 2 + 4, label, col, anchor="start")

    def hline(self, k0, k1, p, col, label=None, dash="5,4", width=1.4):
        x0, x1 = self.x(k0), self.x(k1)
        self.parts.append(f'<line x1="{x0:.1f}" y1="{self.y(p):.1f}" x2="{x1:.1f}" y2="{self.y(p):.1f}" stroke="{col}" stroke-width="{width}" stroke-dasharray="{dash}"/>')
        if label:
            self.label(x1 + 4, self.y(p) + 4, label, col, anchor="start")

    def marker(self, k, p, col, label=None, up=True, dy=None):
        x, y = self.x(k), self.y(p)
        self.parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{col}" stroke="white" stroke-width="1.5"/>')
        if label:
            yy = y + (dy if dy is not None else (-14 if up else 20))
            self.label(x, yy, label, col, anchor="middle", bold=True)

    def label(self, x, y, text, col="#111", anchor="middle", bold=False, size=12):
        w = "bold" if bold else "normal"
        anchor = {"start": "end", "end": "start", "middle": "middle"}[anchor]   # RTL: start = right edge
        self.parts.append(f'<text x="{x:.1f}" y="{y:.1f}" fill="{col}" font-size="{size}" font-weight="{w}" text-anchor="{anchor}" direction="rtl" unicode-bidi="plaintext" stroke="white" stroke-width="3.5" paint-order="stroke" stroke-linejoin="round">{text}</text>')

    def arrow(self, k0, p0, k1, p1, col):
        self.parts.append(f'<line x1="{self.x(k0):.1f}" y1="{self.y(p0):.1f}" x2="{self.x(k1):.1f}" y2="{self.y(p1):.1f}" stroke="{col}" stroke-width="1.6" marker-end="url(#ah)"/>')

    def svg(self):
        defs = ('<defs><marker id="ah" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">'
                '<path d="M0,0 L8,4 L0,8 z" fill="#111"/></marker></defs>')
        return (f'<svg viewBox="0 0 {self.w} {self.h}" width="100%" xmlns="http://www.w3.org/2000/svg" '
                f'style="background:#fff;border:1px solid #e5e7eb;border-radius:8px">{defs}' + "".join(self.parts) + "</svg>")


# --------------------------------------------------------------------------- #
# schematic setup (one BUY setup) - two endings: v1 and v2
# --------------------------------------------------------------------------- #
BASE = [  # o, h, l, c  - a clean bullish SMC sequence
    (100.0, 101.2, 99.6, 101.0), (101.0, 102.6, 100.8, 102.4), (102.4, 104.2, 102.1, 103.9),
    (103.9, 106.0, 103.5, 105.6), (105.6, 105.9, 104.4, 104.7), (104.7, 105.0, 103.1, 103.3),
    (103.3, 103.6, 101.9, 102.2), (102.2, 102.5, 100.7, 101.0), (101.0, 101.4, 99.9, 100.3),  # 8 = OB
    (100.3, 103.4, 100.2, 103.2), (103.2, 105.7, 103.0, 105.5), (105.5, 107.9, 105.3, 107.6),  # 11 = BOS
    (107.6, 108.4, 106.9, 107.1), (107.1, 107.3, 105.4, 105.6), (105.6, 106.4, 105.0, 106.2),  # 13/14 eq lows
    (106.2, 106.8, 105.7, 105.9), (105.9, 106.0, 105.05, 105.3), (105.3, 105.6, 103.9, 104.1),  # 16 eq low, 17 sweep
    (104.1, 104.3, 102.9, 103.1),
]
OB = (99.9, 101.4)
SL_SCH = 99.9 - 0.4
LQ = 105.03
SH = 106.0


def schematic(version):
    extra = {
        "v1": [(103.1, 103.3, 101.2, 101.1)],                               # touch candle, closes INSIDE the OB
        "v2": [(103.1, 103.3, 101.2, 101.9)],                               # touch candle, closes ABOVE the OB
    }[version]
    after = [(101.9, 103.6, 101.7, 103.4), (103.4, 105.2, 103.2, 105.0), (105.0, 107.4, 104.8, 107.2),
             (107.2, 109.5, 107.0, 109.3), (109.3, 111.6, 109.1, 111.4), (111.4, 113.3, 111.0, 113.0)]
    if version == "v1":
        after = [(101.1, 102.8, 100.9, 102.6)] + after[1:]
    ohlc = BASE + extra + after
    n = len(ohlc)
    c = Chart(760, 420, 98.0, 115.5, n, pad_r=150)
    entry_k = len(BASE)
    entry = extra[0][3] + (0 if version == "v1" else 0)
    risk = entry - SL_SCH
    tp = entry + 4 * risk
    be = entry + (1 if version == "v1" else 2) * risk
    c.zone(8, n - 1, OB[0], OB[1], BLUE, "اوردربلاک (OB)")
    c.hline(0, 11, SH, PURPLE, None)
    c.label(c.x(3), c.y(SH) - 8, "سقف قبلی (Swing High)", PURPLE)
    c.marker(11, 107.6, PURPLE, "شکست ساختار BOS", dy=-16)
    c.hline(13, 17, LQ, ORANGE, None, dash="3,3", width=2)
    c.label(c.x(14.5), c.y(LQ) + 24, "نقدینگی: کف‌های برابر", ORANGE, bold=True)
    c.marker(17, 103.9, ORANGE, None)
    c.label(c.x(13.6), c.y(103.3) + 4, "جمع‌آوری نقدینگی (Sweep) ←", ORANGE, bold=True)
    c.hline(entry_k, n - 1, SL_SCH, RED, "حد ضرر (SL)", width=1.6)
    c.hline(entry_k, n - 1, tp, GREEN, "حد سود 4R (TP)", width=1.6)
    c.hline(entry_k, n - 1, be, GREY, f"سربه‌سر در {'1R' if version == 'v1' else '2R'}", dash="2,3")
    c.candles(ohlc)
    lab = "ورود: بسته شدن کندل برخورد (داخل OB)" if version == "v1" else "ورود: کندل برخورد بالای OB بسته شد (تأیید)"
    c.marker(entry_k, entry, BLUE, lab, up=False, dy=30)
    return c.svg()


def schematic_v2_reject():
    """v2: the touch candle closes INSIDE the OB -> no trade."""
    extra = [(103.1, 103.3, 101.0, 101.2)]
    after = [(101.2, 101.5, 99.4, 99.7), (99.7, 100.2, 98.8, 99.1), (99.1, 99.8, 98.5, 98.8)]
    ohlc = BASE + extra + after
    n = len(ohlc)
    c = Chart(760, 360, 97.5, 109.5, n, pad_r=150)
    c.zone(8, n - 1, OB[0], OB[1], BLUE, "اوردربلاک (OB)")
    c.candles(ohlc)
    c.marker(len(BASE), 101.2, RED, None)
    c.label(c.x(14), c.y(99.2), "کندل برخورد داخل OB بسته شد ← v2 وارد نمی‌شود", RED, bold=True)
    c.label(c.x(14), c.y(98.2), "بعداً زیر OB بسته شد ← ستاپ باطل", RED, bold=True)
    return c.svg()


# --------------------------------------------------------------------------- #
# real charts from broker data
# --------------------------------------------------------------------------- #
def real_chart(m, c_all, tr, title_v1, title_v2, before=45, after=25, h=430):
    """tr: dict with keys d, ob_bottom, ob_top, v1 (dict entry,sl,tp,i,j,outcome,r) or None, v2 likewise."""
    legs = [x for x in (tr.get("v1"), tr.get("v2")) if x]
    i0 = min(x["i"] for x in legs) - before
    i1 = max(x["j"] for x in legs) + 4
    i1 = min(i1, min(x["i"] for x in legs) + after + 40)
    o, hh, ll, cc = (a[i0:i1 + 1] for a in (m.o, m.h, m.l, m.c))
    lo = min(ll.min(), *(x["sl"] for x in legs)) - 1
    hi = max(hh.max(), *(x["tp"] for x in legs if min(x["tp"], 1e9))) + 1
    lo2, hi2 = min(lo, ll.min()), max(hi, hh.max())
    n = i1 - i0 + 1
    ch = Chart(820, h, lo2, hi2, n, pad_r=175)
    cand = c_all[(c_all.ob_top.round(2) == round(tr["ob_top"], 2)) & (c_all.ob_bottom.round(2) == round(tr["ob_bottom"], 2))]
    ob_k = 0
    if len(cand):
        r0 = cand.iloc[0]
        obi = int(np.searchsorted(m.time.asi8, int(r0.ob_time)))
        ob_k = max(obi - i0, 0)
        bos_i = int(r0.i - r0.age)
        if 0 <= bos_i - i0 < n:
            ch.marker(bos_i - i0, m.c[bos_i], PURPLE, "BOS", up=tr["d"] > 0)
        ch.hline(max(ob_k, 0), min(int(r0.i) - i0, n - 1), r0.lq_level, ORANGE, "نقدینگی", dash="3,3", width=1.8)
    ch.zone(ob_k, n - 1, tr["ob_bottom"], tr["ob_top"], BLUE, "اوردربلاک")
    ch.candles(list(zip(o, hh, ll, cc)))
    both = tr.get("v1") and tr.get("v2")
    same_sl = both and abs(tr["v1"]["sl"] - tr["v2"]["sl"]) < 0.05
    same_tp = both and abs(tr["v1"]["tp"] - tr["v2"]["tp"]) < 0.05
    for idx, (name, x, col) in enumerate((("v1", tr.get("v1"), "#0f766e"), ("v2", tr.get("v2"), "#9333ea"))):
        if not x:
            continue
        k = x["i"] - i0
        sl_lab = "SL" if same_sl else f"SL {name}"
        tp_lab = "TP" if same_tp else f"TP {name}"
        ch.hline(k, n - 1, x["sl"], RED, None if (same_sl and idx) else sl_lab, width=1.3)
        ch.hline(k, n - 1, x["tp"], GREEN, None if (same_tp and idx) else tp_lab, width=1.3)
        away = -1 if tr["d"] > 0 else 1                 # entry label on the side away from the trade
        ent_dy = (26 if away < 0 else -18) + (0 if idx == 0 else (14 if away < 0 else -14))
        if both and x["i"] == tr["v1"]["i"] and name == "v2":
            ent_dy += 16 if away < 0 else -16
        ch.marker(k, x["entry"], col, f"ورود {name}", dy=ent_dy)
        ek = min(x["j"] - i0, n - 1)
        ex_dy = 26 if ent_dy < 0 else -18                 # exit label on the other side of the entry label
        ch.marker(ek, x["exit"], col, f"خروج {name} {x['r']:+.1f}R", dy=ex_dy)
    return ch.svg()


def equity_svg(curves, w=820, h=320):
    lo = min(min(v[0]) for v in curves.values()) - 2
    hi = max(max(v[0]) for v in curves.values()) + 2
    n = max(len(v[0]) for v in curves.values())
    ch = Chart(w, h, lo, hi, n, pad_l=50, pad_r=110)
    for p in np.arange(np.ceil(lo / 20) * 20, hi, 20):
        ch.hline(0, n - 1, p, "#e5e7eb", None, dash="0", width=1)
        ch.label(ch.pl - 6, ch.y(p) + 4, f"{p + 0:.0f}%", GREY, anchor="end", size=11)
    for name, (vals, col) in curves.items():
        pts = " ".join(f"{ch.x(k):.1f},{ch.y(v):.1f}" for k, v in enumerate(vals))
        ch.parts.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2.4"/>')
        ch.label(ch.x(len(vals) - 1) + 6, ch.y(vals[-1]) + 4, f"{name}: {vals[-1]:+.1f}%", col, anchor="start", bold=True)
    return ch.svg()


def monthly_bars(months, v1, v2, w=820, h=300):
    lo, hi = min(min(v1), min(v2), 0) - 2, max(max(v1), max(v2)) + 2
    n = len(months)
    ch = Chart(w, h, lo, hi, n, pad_l=45, pad_r=20, pad_b=40)
    ch.hline(0, n - 1, 0, "#9ca3af", None, dash="0", width=1)
    bw = ch.cw() / 1.6
    for k, (mo, a, b) in enumerate(zip(months, v1, v2)):
        for off, val, col in ((-bw / 2 - 1, a, "#0f766e"), (bw / 2 + 1, b, "#9333ea")):
            y0, y1 = ch.y(max(val, 0)), ch.y(min(val, 0))
            ch.parts.append(f'<rect x="{ch.x(k) + off - bw / 2:.1f}" y="{y0:.1f}" width="{bw:.1f}" height="{max(y1 - y0, 1):.1f}" fill="{col}"/>')
        ch.label(ch.x(k), h - 18, mo[2:].replace("-", "/"), GREY, size=10)
    for p in (lo + 2, 0, hi - 2):
        ch.label(ch.pl - 6, ch.y(p) + 4, f"{p:.0f}R", GREY, anchor="end", size=10)
    return ch.svg()


# --------------------------------------------------------------------------- #
def main():
    df = load()
    m = E.market(df)
    cands = {v: E.candidates_fast(df, VERSIONS[v]) for v in ("v1", "v2")}
    t1 = pd.read_csv(os.path.join(ROOT, "reports/entry_inside/trades_v1_baseline.csv"))
    t2 = pd.read_csv(os.path.join(ROOT, "reports/entry_inside/trades_v2_baseline.csv"))
    leg = lambda r: dict(entry=r.entry, sl=r.sl, tp=r.tp, i=int(r.i), j=int(r.j), exit=r.exit, r=r.r, outcome=r.outcome)
    j = t1.merge(t2, on=["ob_bottom", "ob_top", "d"], suffixes=("_1", "_2"))

    def pick(row):
        g = lambda s: type("R", (), {k[:-2]: row[k] for k in row.index if k.endswith(s)})
        return dict(d=int(row.d), ob_bottom=row.ob_bottom, ob_top=row.ob_top, v1=leg(g("_1")), v2=leg(g("_2")))
    ex_a = j[(j.i_1 == 60752)].iloc[0]                  # 2026-05-07 SELL, both TP, different entries
    lone = t1.merge(t2[["ob_bottom", "ob_top", "d"]], on=["ob_bottom", "ob_top", "d"], how="left", indicator=True)
    lone = lone[lone._merge == "left_only"]
    ex_b = lone[lone.i == 96793].iloc[0]                # 2026-11-09 SELL, v1 only, SL
    be_case = j[(j.i_1 == j.i_2) & (j.r_1.abs() < 0.2) & (j.r_2 > 3.5)]
    ex_c = be_case.iloc[-1] if len(be_case) else None
    fig_a = real_chart(m, cands["v2"], pick(ex_a), "", "")
    fig_b = real_chart(m, cands["v1"], dict(d=int(ex_b.d), ob_bottom=ex_b.ob_bottom, ob_top=ex_b.ob_top,
                                              v1=leg(ex_b), v2=None), "", "")
    fig_c = real_chart(m, cands["v2"], pick(ex_c), "", "") if ex_c is not None else ""
    # results
    s = pd.read_csv(os.path.join(ROOT, "reports/entry_inside/summary_12m.csv"))
    s = s[s.entry == "baseline"].set_index("version")
    mon = pd.read_csv(os.path.join(ROOT, "reports/entry_inside/monthly.csv"))
    mon = mon[mon.entry == "baseline"]
    months = sorted(mon.month.unique())
    mv = {v: [float(mon[(mon.version == v) & (mon.month == mo)].R.sum()) for mo in months] for v in ("v1", "v2")}
    curves = {}
    for v, col in (("v1", "#0f766e"), ("v2", "#9333ea")):
        t = (t1 if v == "v1" else t2).sort_values("i")
        eq = (np.cumprod(1 + t.r.to_numpy() / 100) - 1) * 100
        curves[v.upper()] = (list(np.r_[0, eq]), col)
    figs = dict(sch_v1=schematic("v1"), sch_v2=schematic("v2"), sch_rej=schematic_v2_reject(), fig_a=fig_a,
                fig_b=fig_b, fig_c=fig_c, equity=equity_svg(curves),
                bars=monthly_bars(months, mv["v1"], mv["v2"]))
    info = dict(ex_a=str(pd.Timestamp(ex_a.entry_time_1)), ex_b=str(pd.Timestamp(ex_b.entry_time)),
                ex_c=str(pd.Timestamp(ex_c.entry_time_1)) if ex_c is not None else "",
                ex_a_r=(round(ex_a.r_1, 2), round(ex_a.r_2, 2)), ex_c_r=(round(ex_c.r_1, 2), round(ex_c.r_2, 2)) if ex_c is not None else None,
                s=s.to_dict("index"), months=months, mv=mv,
                lone_n=int(len(lone)), lone_avg=round(float(lone.r.mean()), 2))
    json.dump(info, open(os.path.join(OUT, "_facts.json"), "w", encoding="utf-8"), default=str, indent=1)
    for k, v in figs.items():
        open(os.path.join(OUT, f"_{k}.svg"), "w", encoding="utf-8").write(v)
    print(json.dumps({k: v for k, v in info.items() if k != "s"}, default=str, indent=1)[:1500])
    print(s[["trades", "wins", "losses", "win %", "R", "avg R", "PF", "return %", "max DD %", "avg SL pips", "positive months"]].to_string())


if __name__ == "__main__":
    main()
