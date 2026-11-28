# -*- coding: utf-8 -*-
"""Assembles reports/pdf/SMC_v1_v2_fa.html from fa_body.html + the SVG figures +
facts, then prints it to PDF with Microsoft Edge (headless)."""
import json, os, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "reports", "pdf")
F = json.load(open(os.path.join(OUT, "_facts.json"), encoding="utf-8"))
fa = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
s1, s2 = F["s"]["v1"], F["s"]["v2"]

def fig(k):
    return '<div class="fig">' + open(os.path.join(OUT, f"_{k}.svg"), encoding="utf-8").read() + "</div>"

rows = [("تعداد معاملات", "trades", "{:.0f}"), ("برنده / بازنده", None, None), ("درصد برد", "win %", "{:.1f}%"),
        ("مجموع R", "R", "{:+.1f}R"), ("میانگین R هر معامله", "avg R", "{:+.3f}"), ("فاکتور سود (PF)", "PF", "{:.2f}"),
        ("سود کل (ریسک ۱٪)", "return %", "{:+.1f}%"), ("حداکثر افت سرمایه", "max DD %", "{:.1f}%"),
        ("میانگین حد ضرر", "avg SL pips", "{:.0f} پیپ"), ("ماه‌های مثبت", "positive months", "{}")]
def cell(s, key, f):
    v = f"{s['wins']:.0f} / {s['losses']:.0f}" if key is None else f.format(s[key])
    return f'<bdi dir="ltr">{v}</bdi>'
better = {"trades": None, "win %": 2, "R": 2, "avg R": 2, "PF": 2, "return %": 2, "max DD %": 2}
tab = '<table class="res"><tr><th>معیار (۱۲ ماه)</th><th class="v1h">نسخه ۱</th><th class="v2h">نسخه ۲</th></tr>'
for lab, key, f in rows:
    tab += f"<tr><td>{lab}</td><td>{cell(s1, key, f)}</td><td>{cell(s2, key, f)}</td></tr>"
tab += "</table>"
cmp_rows = "".join(f'<tr><td>{lab}</td><td>{cell(s1, key, f)}</td><td class="win">{cell(s2, key, f)}</td></tr>'
                   for lab, key, f in rows if key in ("trades", "win %", "R", "avg R", "PF", "return %", "max DD %", "positive months"))
css = """
@page { size: A4; margin: 14mm 13mm 16mm 13mm; }
body { font-family: Tahoma, 'Segoe UI', sans-serif; direction: rtl; color: #111827; font-size: 11.2pt; line-height: 1.85; }
h1 { font-size: 30pt; margin: 6px 0; color: #0f172a; } h2 { font-size: 17pt; color: #334155; margin: 0 0 12px; font-weight: normal; }
h3 { font-size: 16pt; color: #0f172a; border-bottom: 3px solid #e2e8f0; padding-bottom: 6px; margin-top: 4px; }
h3 .n { display:inline-block; background:#0f172a; color:#fff; border-radius:50%; width:30px; height:30px; text-align:center; line-height:30px; margin-left:8px; font-size:13pt; }
h4 { font-size: 12.5pt; color:#1e293b; margin: 14px 0 6px; }
.pb { page-break-before: always; }
.cover { text-align: center; padding-top: 30px; }
.badge { display:inline-block; background:#fef3c7; color:#92400e; padding:4px 14px; border-radius:20px; font-size:10pt; direction:ltr; }
.lead { font-size: 12.5pt; color:#374151; max-width: 85%; margin: 10px auto 18px; }
.facts { margin: 0 auto 18px; border-collapse: collapse; font-size: 11pt; }
.facts td { padding: 6px 14px; border-bottom: 1px solid #e5e7eb; } .facts td:first-child { color:#6b7280; }
.toc { text-align: right; background:#f8fafc; border:1px solid #e2e8f0; border-radius:10px; padding: 10px 26px; max-width: 70%; margin: 0 auto; }
.cards { display:grid; grid-template-columns: 1fr 1fr; gap: 10px; margin: 12px 0; }
.card { background:#f8fafc; border:1px solid #e2e8f0; border-radius:10px; padding: 10px 12px; font-size: 10.5pt; }
.note { background:#eff6ff; border-right: 4px solid #2563eb; padding: 8px 12px; border-radius:6px; }
.fig { margin: 8px 0 2px; } .cap { font-size: 9.8pt; color:#4b5563; margin: 2px 0 12px; }
table.def, table.res, table.cmp { width:100%; border-collapse: collapse; font-size: 10.4pt; margin: 8px 0; }
table.def th, table.res th, table.cmp th { background:#0f172a; color:#fff; padding: 6px 8px; }
table.def td, table.res td, table.cmp td { border-bottom: 1px solid #e5e7eb; padding: 6px 8px; vertical-align: top; }
table.def td:first-child { font-weight: bold; white-space: nowrap; color:#1e3a8a; }
table.res td:not(:first-child), table.cmp td:not(:first-child) { text-align:center; direction:ltr; unicode-bidi: plaintext; }
.v1h { background:#0f766e !important; } .v2h { background:#9333ea !important; }
.v1 { color:#0f766e; font-weight:bold; } .v2 { color:#9333ea; font-weight:bold; }
td.same { color:#6b7280; } td.win { font-weight:bold; color:#6b21a8; }
.steps .step { display:flex; gap:10px; align-items:flex-start; margin: 6px 0; padding: 6px 10px; border-radius:8px; background:#f8fafc; }
.steps .step > span { flex: 0 0 26px; height:26px; border-radius:50%; background:#2563eb; color:#fff; text-align:center; line-height:26px; font-weight:bold; }
.rule { border-radius:10px; padding: 10px 14px; margin: 10px 0; } .v1box { background:#f0fdfa; border:2px solid #0f766e; } .v2box { background:#faf5ff; border:2px solid #9333ea; }
.verdict { background:#f0fdf4; border:2px solid #16a34a; border-radius:10px; padding: 8px 16px; margin-top: 12px; }
ul { margin: 6px 0; } li { margin: 3px 0; }
.fig, table, .rule, .step, .card, .verdict, h4 { break-inside: avoid; page-break-inside: avoid; }
h3, h4 { break-after: avoid; page-break-after: avoid; }
"""
import re
body = open(os.path.join(ROOT, "research", "docs", "fa_body.html"), encoding="utf-8").read()
# keep signed R values left-to-right inside Persian sentences (before any SVG is inserted)
body = body.replace("{{lone_avg}}R", "{{lone_avg}}").replace("{{c1}}R", "{{c1}}").replace("{{c2}}R", "{{c2}}")
body = re.sub(r"(?<![\w>])([+−-]\d+(?:\.\d+)?R)", lambda mt: '<bdi dir="ltr">' + mt.group(1) + "</bdi>", body)
for k in ("sch_v1", "sch_v2", "sch_rej", "fig_a", "fig_b", "fig_c", "equity", "bars"):
    body = body.replace("{{" + k + "}}", fig(k))
body = (body.replace("{{table}}", tab).replace("{{cmp_rows}}", cmp_rows)
        .replace("{{lone_n}}", str(F["lone_n"]).translate(fa)).replace("{{lone_avg}}", f'<bdi dir="ltr">{F["lone_avg"]:+.2f}R</bdi>')
        .replace("{{c1}}", f'<bdi dir="ltr">{F["ex_c_r"][0]:+.2f}R</bdi>').replace("{{c2}}", f'<bdi dir="ltr">{F["ex_c_r"][1]:+.2f}R</bdi>'))
html = f'<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8"><title>ربات طلا: نسخه ۱ و ۲</title><style>{css}</style></head><body>{body}</body></html>'
hp = os.path.join(OUT, "SMC_v1_v2_fa.html")
open(hp, "w", encoding="utf-8").write(html)
pdf = os.path.join(OUT, "SMC_v1_v2_fa.pdf")
edge = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
subprocess.run([edge, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={pdf}",
                "file:///" + hp.replace("\\", "/")], check=True, timeout=180)
print("wrote", pdf, os.path.getsize(pdf))
