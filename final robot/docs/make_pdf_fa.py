# -*- coding: utf-8 -*-
"""Builds docs/FINAL_ROBOT_fa.pdf - the Persian (RTL) handbook of the final robot
(strategy F). Numbers come from reports/backtest_<period>_trades.csv, written by
backtest_final.py - run that first:

    python backtest_final.py last12 2024 2025
    python docs/make_pdf_fa.py

Microsoft Edge prints the HTML to PDF (correct Persian shaping)."""
import os
import re
import subprocess
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS, REP = os.path.join(HERE, "docs"), os.path.join(HERE, "reports")
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
BLUE, ORANGE, GREY = "#2a78d6", "#eb6834", "#6b7280"
sys.path.insert(0, HERE)
from research.ob_rules.run_ob_rules import stats  # noqa: E402


def trades(name):
    t = pd.read_csv(os.path.join(REP, f"backtest_{name}_trades.csv"))
    t["entry_time"] = pd.to_datetime(t.entry_time, utc=True)
    return t.sort_values("entry_time")


T = {k: trades(k) for k in ("last12", "2024", "2025")}
S = {k: stats(v) for k, v in T.items()}


def svg_wrap(w, h, parts):
    return (f'<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" direction="ltr" '
            f'style="direction:ltr;background:#fff;border:1px solid #e5e7eb;border-radius:8px">' + "".join(parts) + "</svg>")


def equity_svg(t, w=820, h=300):
    eq = np.r_[0, (np.cumprod(1 + 0.01 * t.r.to_numpy()) - 1) * 100]
    lo, hi = min(eq.min(), 0) - 5, eq.max() + 10
    pl, pr, pt, pb = 50, 20, 20, 34
    x = lambda k: pl + k / (len(eq) - 1) * (w - pl - pr)
    y = lambda v: pt + (hi - v) / (hi - lo) * (h - pt - pb)
    p = []
    for g in range(int(np.ceil(lo / 20) * 20), int(hi) + 1, 20):
        p.append(f'<line x1="{pl}" x2="{w - pr}" y1="{y(g):.1f}" y2="{y(g):.1f}" stroke="{"#9ca3af" if g == 0 else "#e5e7eb"}"/>')
        p.append(f'<text x="{pl - 6}" y="{y(g) + 4:.1f}" font-size="11" fill="{GREY}" text-anchor="end">{g:+d}%</text>'.replace("+0%", "0%"))
    months = t.entry_time.dt.strftime("%y/%m").to_numpy()
    for k in range(1, len(months)):
        if months[k] != months[k - 1]:
            p.append(f'<text x="{x(k + 1):.1f}" y="{h - 12}" font-size="10" fill="{GREY}" text-anchor="middle">{months[k]}</text>')
    pts = " ".join(f"{x(k):.1f},{y(v):.1f}" for k, v in enumerate(eq))
    p.append(f'<polyline points="{pts}" fill="none" stroke="{BLUE}" stroke-width="2.2"/>')
    p.append(f'<circle cx="{x(len(eq) - 1):.1f}" cy="{y(eq[-1]):.1f}" r="4" fill="{BLUE}"/>')
    p.append(f'<text x="{x(len(eq) - 1) - 6:.1f}" y="{y(eq[-1]) - 8:.1f}" font-size="12" font-weight="bold" fill="#111827" text-anchor="end">{eq[-1]:+.1f}%</text>')
    return svg_wrap(w, h, p)


def monthly_svg(groups, w=820, h=280):
    """groups: list of (label, R). Bars from zero, positive blue, negative orange."""
    vals = [v for _, v in groups]
    lo, hi = min(min(vals), 0) - 4, max(max(vals), 0) + 5
    pl, pr, pt, pb = 44, 12, 14, 34
    bw = (w - pl - pr) / len(groups)
    y = lambda v: pt + (hi - v) / (hi - lo) * (h - pt - pb)
    p = [f'<line x1="{pl}" x2="{w - pr}" y1="{y(0):.1f}" y2="{y(0):.1f}" stroke="#9ca3af"/>']
    for g in range(int(np.ceil(lo / 10) * 10), int(hi) + 1, 10):
        p.append(f'<text x="{pl - 6}" y="{y(g) + 4:.1f}" font-size="10" fill="{GREY}" text-anchor="end">{g:+d}R</text>'.replace("+0R", "0"))
    for k, (lab, v) in enumerate(groups):
        x0 = pl + k * bw + bw * 0.18
        top, bot = (y(v), y(0)) if v >= 0 else (y(0), y(v))
        p.append(f'<rect x="{x0:.1f}" y="{top:.1f}" width="{bw * 0.64:.1f}" height="{max(bot - top, 1):.1f}" rx="3" fill="{BLUE if v >= 0 else ORANGE}"/>')
        ty = top - 4 if v >= 0 else bot + 12
        p.append(f'<text x="{x0 + bw * 0.32:.1f}" y="{ty:.1f}" font-size="10" fill="#111827" text-anchor="middle">{v:+.1f}</text>')
        p.append(f'<text x="{x0 + bw * 0.32:.1f}" y="{h - 12}" font-size="10" fill="{GREY}" text-anchor="middle">{lab}</text>')
    return svg_wrap(w, h, p)


def monthly(t):
    g = t.groupby(t.entry_time.dt.strftime("%Y-%m"))
    return [(m[2:].replace("-", "/"), float(x.r.sum())) for m, x in g]


def table(head, rows, cls="t"):
    num = re.compile(r"^[\s+\-−\d.,%$/()R→x]*$")
    td = lambda c: (f'<td class="num"><span dir="ltr">{c}</span></td>' if c and num.match(re.sub("<[^>]+>", "", c))
                    else f"<td>{c}</td>")
    h = "".join(f"<th>{c}</th>" for c in head)
    b = "".join("<tr>" + "".join(td(str(c)) for c in r) + "</tr>" for r in rows)
    return f'<table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'


def srow(label, s):
    return [label, s["trades"], f'{s["win_pct"]:.1f}%', f'{s["R"]:+.1f}', f'{s["avg_R"]:+.3f}', f'{s["PF"]:.2f}',
            f'{s["ret_pct"]:+.1f}%', f'{s["max_dd_pct"]:.1f}%', s["pos_months"]]


def svg(name):
    s = open(os.path.join(DOCS, name), encoding="utf-8").read()
    return s.replace("v2 وارد نمی‌شود", "ربات وارد نمی‌شود")


L = S["last12"]
RES = table(["دوره", "معاملات", "برد", "R", "میانگین R", "PF", "سود", "افت حداکثر", "ماه مثبت"], [
    srow("۱۲ ماه اخیر (بروکر، تیک واقعی)", S["last12"]),
    srow("۲۰۲۴ (Dukascopy، داده دیده‌نشده)", S["2024"]),
    srow("۲۰۲۵ (Dukascopy، نیمه اول دیده‌نشده)", S["2025"]),
], "res")
MON_ROWS = []
for (m, g) in T["last12"].groupby(T["last12"].entry_time.dt.strftime("%Y-%m")):
    MON_ROWS.append([m.replace("-", "/"), len(g), f"{g.r.sum():+.1f}", f"{(np.prod(1 + 0.01 * g.r.to_numpy()) - 1) * 100:+.1f}%"])
MON = table(["ماه", "معاملات", "R", "سود ٪"], MON_ROWS, "res")
oc = T["last12"].outcome.value_counts()

BODY = f"""
<div class="cover">
  <div class="badge">FINAL ROBOT · XAUUSD M5 + M1 · v2.5.1 · 2026-11-29</div>
  <h1>ربات نهایی طلا (F)</h1>
  <h2>قوانین، تنظیمات، نتایج بک‌تست و راه‌اندازی</h2>
  <p class="lead">این سند همه چیز درباره نسخه نهایی ربات است: تحلیل روی کندل ۵ دقیقه، ورود با بسته شدن کندل ۱ دقیقه در اوردربلاک،
  حد سود 4R و سربه‌سر در 1.5R. همه فایل‌های لازم (ربات، هسته، بک‌تست، داده و لاگ) در پوشه <b>final robot</b> هستند.</p>
  <table class="facts">
    <tr><td>نماد / تایم‌فریم</td><td><span dir="ltr">XAUUSD · M5 (تحلیل) · M1 (ورود)</span></td></tr>
    <tr><td>سشن</td><td>نیویورک ۸:۰۰ تا ۱۷:۰۰</td></tr>
    <tr><td>ریسک هر معامله</td><td>۱٪ (فقط حساب دمو)</td></tr>
    <tr><td>فایل ربات / مجیک</td><td><span dir="ltr">live_trade_m1.py · 777002</span></td></tr>
    <tr><td>۱۲ ماه اخیر (بک‌تست)</td><td><span dir="ltr">{L["trades"]} trades · {L["R"]:+.1f}R · {L["ret_pct"]:+.1f}% · DD {L["max_dd_pct"]:.1f}%</span></td></tr>
  </table>
  <div class="toc"><b>فهرست</b><ol>
    <li>خلاصه</li><li>ربات قدم‌به‌قدم چطور معامله می‌کند</li><li>تنظیمات</li><li>نتایج بک‌تست</li>
    <li>هشدار: چرا سال‌های دیگر ضرر داد</li><li>پوشه final robot و فایل‌ها</li><li>راه‌اندازی و اجرا</li><li>واژه‌نامه</li></ol></div>
</div>

<div class="pb"></div>
<h3><span class="n">۱</span>خلاصه</h3>
<div class="cards">
  <div class="card"><b>منطق</b><br>شکست ساختار (BOS) ← اوردربلاک (OB) ← جارو شدن نقدینگی (کف/سقف‌های برابر) ← برگشت آهسته به OB ← ورود.</div>
  <div class="card"><b>ورود</b><br>تحلیل روی M5. وقتی قیمت به OB رسید، اولین کندل <b>۱ دقیقه</b> که دوباره بیرون OB بسته شود ← سفارش بازار.</div>
  <div class="card"><b>خروج</b><br>حد ضرر ۴ پیپ پشت OB، حد سود 4R، در 1.5R حد ضرر دقیقاً به نقطه ورود می‌رود. جمعه ۱۶:۰۰ نیویورک همه بسته.</div>
  <div class="card"><b>محدودیت‌ها</b><br>فقط سشن نیویورک، حداکثر ۳ معامله در روز، یک پوزیشن باز، هر ستاپ فقط یک بار.</div>
</div>
{RES}
<div class="note"><b>به زبان ساده:</b> در ۱۲ ماه اخیر ربات <bdi dir="ltr">{L["R"]:+.1f}R</bdi> سود داد، یعنی با ریسک ۱٪ مرکب حدود
<bdi dir="ltr">{L["ret_pct"]:+.1f}%</bdi> (۵۰۰۰ دلار ← حدود {5000 * (1 + L["ret_pct"] / 100):,.0f} دلار). اما همین قوانین روی ۲۰۲۴ و ۲۰۲۵ ضرر دادند.
پس این عدد بهترین حالت است و نباید هر سال انتظارش را داشت. تصمیم نهایی با فوروارد تست روی دمو است.</div>

<div class="pb"></div>
<h3><span class="n">۲</span>ربات قدم‌به‌قدم چطور معامله می‌کند</h3>
<p>همه تحلیل روی <b>کندل ۵ دقیقه‌ای</b> بسته‌شده است. ساعت‌ها به وقت نیویورک. مثال برای خرید (فروش دقیقاً برعکس):</p>
<div class="steps">
<div class="step"><span>۱</span><div><b>سقف و کف:</b> کندلی که از ۲ کندل چپ و راستش بالاتر (پایین‌تر) باشد.</div></div>
<div class="step"><span>۲</span><div><b>شکست ساختار (BOS):</b> یک کندل بالای آخرین سقف <u>بسته شود</u> (شکست قدیمی‌تر از ۸۰ کندل حساب نیست).</div></div>
<div class="step"><span>۳</span><div><b>اوردربلاک:</b> آخرین کندل نزولی قبل از حرکت (حداکثر ۲۰ کندل عقب‌تر). ناحیه = کل کندل از سایه تا سایه. اعتبار: ۸۰ کندل.</div></div>
<div class="step"><span>۴</span><div><b>حرکت سریع، برگشت آهسته:</b> حرکت ۱ تا ۲۰ کندل، برگشت حداقل ۳ کندل و حداقل «طول حرکت + ۲».</div></div>
<div class="step"><span>۵</span><div><b>نقدینگی (مهم‌ترین شرط):</b> حداقل ۲ کف برابر (فاصله تا ۱۰ پیپ = ۱ دلار) بین OB و سطح شکست، که قیمت قبل یا هنگام رسیدن به OB آن‌ها را <u>جارو کند</u>.</div></div>
<div class="step"><span>۶</span><div><b>ورود با کندل ۱ دقیقه:</b> داخل همان کندل ۵ دقیقه‌ای که به OB رسید، به محض این‌که یک کندل <b>۱ دقیقه</b> بالای OB بسته شود، سفارش بازار. اگر تا آخر ۵ دقیقه نشد، بسته شدن کندل ۵ دقیقه همان قانون را چک می‌کند.</div></div>
<div class="step"><span>۷</span><div><b>کیفیت:</b> امتیاز ستاپ حداقل ۱ (OB کوچک، نقدینگی قوی، حرکت تند، برگشت آهسته، ساعت اول بازار).</div></div>
<div class="step"><span>۸</span><div><b>حد ضرر و حد سود:</b> حد ضرر = پایین OB منهای ۴ پیپ (بین ۴ تا ۱۵۰ پیپ، وگرنه معامله نمی‌شود). حد سود = 4R.</div></div>
<div class="step"><span>۹</span><div><b>سربه‌سر:</b> وقتی سود به <b>1.5R</b> رسید، حد ضرر <b>دقیقاً به نقطه ورود</b> منتقل می‌شود.</div></div>
<div class="step"><span>۱۰</span><div><b>حجم:</b> ریسک ۱٪ حساب ÷ (فاصله حد ضرر × ۱۰۰ اونس). جمعه ۱۶:۰۰ نیویورک بسته شدن همه پوزیشن‌ها.</div></div>
</div>
<h4>نمونه شماتیک خرید</h4>
<div class="fig">{svg("_sch_f.svg")}</div>
<h4>وقتی ربات وارد نمی‌شود</h4>
<div class="fig">{svg("_sch_rej.svg")}</div>

<div class="pb"></div>
<h3><span class="n">۳</span>تنظیمات ربات نهایی</h3>
<p>همه مقادیر پیش‌فرض <span dir="ltr">smc_core.Config</span> هستند، به‌جز سربه‌سر که <span dir="ltr">live_trade_m1.py</span> آن را روی 1.5R و دقیقاً نقطه ورود می‌گذارد.</p>
{table(["پارامتر", "مقدار", "یعنی"], [
    ["swing_lookback", "2", "سقف/کف: ۲ کندل هر طرف"],
    ["bos_max_age", "80", "شکست حداکثر ۸۰ کندل قبل"],
    ["ob_search_bars / ob_pick", "20 / last", "آخرین کندل مخالف در ۲۰ کندل"],
    ["ob_valid_bars", "80", "انقضای ستاپ"],
    ["max_impulse_bars", "20", "حرکت حداکثر ۲۰ کندل"],
    ["min_pullback_bars / pullback_extra_bars", "3 / 2", "برگشت آهسته"],
    ["lq_min_touches / lq_tolerance_pips / lq_lookback_bars", "2 / 10 / 80", "قانون نقدینگی"],
    ["entry_confirm_close", "True", "بسته شدن بیرون OB (روی M1 و M5)"],
    ["min_quality", "1", "حداقل امتیاز کیفیت"],
    ["sl_buffer_pips / min_sl_pips / max_sl_pips", "4 / 4 / 150", "حد ضرر"],
    ["rr", "4", "حد سود 4R"],
    ["be_trigger_r / be_cost_pips", "<b>1.5 / 0</b>", "سربه‌سر در 1.5R، دقیقاً نقطه ورود"],
    ["session", "08:00-17:00 New York", "فقط سشن نیویورک"],
    ["max_trades_per_day", "3", "حداکثر ۳ معامله در روز"],
    ["friday_close", "16:00 New York", "بستن پوزیشن‌ها جمعه"],
    ["trend_filter / ob_require_fvg", "off / False", "خاموش"],
    ["risk (دمو)", "1%", "--risk 1"],
], "def")}

<div class="pb"></div>
<h3><span class="n">۴</span>نتایج بک‌تست</h3>
<p>هزینه واقعی: اسپرد ۰.۳۰ دلار، لغزش ۰.۰۵ دلار، کمیسیون ۵ دلار برای هر لات. ریسک ۱٪ مرکب. ۱۲ ماه اخیر = <span dir="ltr">2025-11-25 .. 2026-11-25</span>
با تیک‌های واقعی بروکر. نتیجه‌ها ({oc.get("TP", 0)} حد سود، {oc.get("SL", 0)} حد ضرر، {oc.get("BE", 0)} سربه‌سر در ۱۲ ماه اخیر).</p>
<h4>رشد حساب در ۱۲ ماه اخیر (ریسک ۱٪ مرکب)</h4>
<div class="fig">{equity_svg(T["last12"])}</div>
<h4>R هر ماه، ۱۲ ماه اخیر</h4>
<div class="fig">{monthly_svg(monthly(T["last12"]))}</div>
<div class="keep">{MON}</div>
<h4>R هر ماه، ۲۰۲۴ و ۲۰۲۵ (داده Dukascopy)</h4>
<div class="fig">{monthly_svg(monthly(T["2024"]) + monthly(T["2025"]), h=250)}</div>

<div class="pb"></div>
<h3><span class="n">۵</span>هشدار: چرا سال‌های دیگر ضرر داد</h3>
<ul>
<li><b>قوانین روی داده از ژوئن ۲۰۲۵ به بعد ساخته و تنظیم شدند.</b> نتیجه روی همان داده همیشه بهترین است. روی ۲۰۲۴ و نیمه اول ۲۰۲۵ (داده دیده‌نشده) ربات <bdi dir="ltr">-70.7R</bdi> ضرر داد.</li>
<li><b>نوع بازار:</b> ربات خرید و فروش را به یک اندازه می‌گیرد. در بازار آرام و فقط صعودی ۲۰۲۴، فروش‌ها مدام حد ضرر خوردند. از وسط ۲۰۲۵ بازار پرنوسان و دوطرفه شد و هر دو جهت سود دادند.</li>
<li><b>هزینه:</b> در ۲۰۲۴ حد ضرر متوسط ۳.۴۵ دلار بود و هزینه هر معامله ۰.۱۶R می‌شد. در ۱۲ ماه اخیر حد ضرر ۶.۹ دلار و هزینه ۰.۰۸R.</li>
<li><b>تست‌شده و رد شده:</b> تنظیمات متناسب با ATR (به‌جای پیپ ثابت) سال‌های قدیمی را بدتر کرد.</li>
<li><b>امیدوارکننده ولی اثبات‌نشده:</b> فیلتر روند H4 (فقط معامله در جهت روند). روی F نتیجه ۲۰۲۴+۲۰۲۵ را از <bdi dir="ltr">-60.6R</bdi> به <bdi dir="ltr">-21.2R</bdi> بهتر کرد،
ولی سود ۱۲ ماه اخیر را به <bdi dir="ltr">+50.8R</bdi> کم کرد. جزو ربات نهایی نیست. تست منصفانه آن روی ۲۰۱۶ تا ۲۰۲۳ هنوز انجام نشده.</li>
</ul>
<div class="verdict"><b>توصیه:</b> فقط روی حساب دمو با ریسک ۱٪ یا کمتر. حداقل ۵۰ تا ۱۰۰ معامله فوروارد (حدود ۳ تا ۶ ماه) قبل از هر تصمیم برای حساب واقعی.</div>

<h3><span class="n">۶</span>پوشه final robot و فایل‌ها</h3>
{table(["فایل / پوشه", "کار"], [
    ["live_trade_m1.py", "<b>ربات نهایی</b> (F): ورود ۱ دقیقه، سربه‌سر 1.5R، مجیک 777002"],
    ["live_trade.py", "بدنه ربات: اتصال به MT5، ارسال سفارش، مدیریت پوزیشن، ژورنال (live_trade_m1 از آن استفاده می‌کند)"],
    ["smc_core.py", "هسته استراتژی: سقف/کف، BOS، اوردربلاک، نقدینگی، کیفیت، سشن، همه تنظیمات (Config)"],
    ["backtest_final.py", "<b>بک‌تست ربات نهایی</b> روی ۱۲ ماه اخیر، ۲۰۲۴ و ۲۰۲۵"],
    ["research/", "موتور بک‌تست سریع و شبیه‌سازی ورود ۱ دقیقه (فقط فایل‌های لازم)"],
    ["backtest.py, monthly_report.py", "بک‌تست مرجع M5 و گزارش ماهانه"],
    ["tests/test_rules.py", "۱۲ تست قوانین (همه پاس)"],
    ["data/", "کندل‌های بروکر (M5، M1)، تیک‌های واقعی (ticks_cache)، کندل‌های Dukascopy ۲۰۱۵-۲۰۲۵"],
    ["reports/", "لاگ و ژورنال ربات (forward_m1.log، forward_trades_m1.csv) و خروجی بک‌تست"],
    ["docs/", "همین PDF و سازنده آن"],
], "def")}

<div class="pb"></div>
<h3><span class="n">۷</span>راه‌اندازی و اجرا</h3>
<p>همه دستورها در PowerShell و از داخل پوشه <b>final robot</b>. ترمینال MetaTrader 5 باید باز و به حساب دمو وصل باشد.</p>
<div class="code">cd "C:\\Users\\Arman\\Desktop\\P.project\\TR_BOT\\Live\\clouad\\final robot"
pip install -r requirements.txt
python -m pytest -q tests                         # 12 تست قوانین
python backtest_final.py last12 2024 2025        # بک‌تست
python live_trade_m1.py --demo-only --risk 1     # اجرای ربات روی دمو</div>
<ul>
<li><span dir="ltr">--demo-only</span>: ربات روی حساب واقعی اجرا نمی‌شود.</li>
<li><span dir="ltr">--dry-run</span>: فقط تحلیل و لاگ، بدون سفارش.</li>
<li>رمز MT5 فقط از متغیر محیطی <span dir="ltr">MT5_PASSWORD</span> خوانده می‌شود (در هیچ فایلی نوشته نمی‌شود).</li>
<li>لاگ: <span dir="ltr">reports/forward_m1.log</span>، ژورنال معاملات: <span dir="ltr">reports/forward_trades_m1.csv</span>.</li>
<li>با بستن برنامه Claude یا ترمینال، ربات متوقف می‌شود. دوباره اجرا کنید؛ ربات وضعیت و ستاپ‌های قبلی را از فایل‌ها می‌خواند و هیچ ستاپی را دو بار معامله نمی‌کند.</li>
<li>مجیک 777001 مال نسخه ۱ روی VPS است. ربات نهایی 777002 است و با آن تداخل ندارد.</li>
</ul>

<h3><span class="n">۸</span>واژه‌نامه</h3>
{table(["واژه", "معنی"], [
    ["R", "سود/ضرر به واحد ریسک. ‎-1R = یک حد ضرر کامل، +4R = یک حد سود کامل. با ریسک ۱٪، هر R حدود ۱٪ حساب."],
    ["PF", "مجموع سودها ÷ مجموع ضررها. بالای ۱.۵ خوب."],
    ["افت حداکثر (DD)", "بیشترین افت حساب از بالاترین نقطه."],
    ["BOS / OB", "شکست ساختار / اوردربلاک: آخرین کندل مخالف قبل از حرکت قوی."],
    ["نقدینگی / Sweep", "کف یا سقف‌های برابر که قیمت از آن‌ها عبور می‌کند (جارو)."],
    ["سربه‌سر (BE)", "انتقال حد ضرر به نقطه ورود."],
    ["پیپ", "برای طلا ۰.۱۰ دلار."],
    ["فوروارد تست", "اجرای ربات روی دمو در بازار زنده؛ معتبرترین مدرک."],
], "def")}
"""

CSS = """
@page { size: A4; margin: 14mm 13mm 16mm 13mm; }
body { font-family: Tahoma, 'Segoe UI', sans-serif; direction: rtl; color: #111827; font-size: 11pt; line-height: 1.85; }
h1 { font-size: 30pt; margin: 10px 0 6px; color: #0f172a; } h2 { font-size: 15pt; color: #334155; margin: 0 0 12px; font-weight: normal; }
h3 { font-size: 16pt; color: #0f172a; border-bottom: 3px solid #e2e8f0; padding-bottom: 6px; margin-top: 10px; }
h3 .n { display:inline-block; background:#0f172a; color:#fff; border-radius:50%; width:30px; height:30px; text-align:center; line-height:30px; margin-left:8px; font-size:13pt; }
h4 { font-size: 12.5pt; color:#1e293b; margin: 14px 0 6px; }
.pb { page-break-before: always; }
.cover { text-align: center; padding-top: 30px; }
.badge { display:inline-block; background:#fef3c7; color:#92400e; padding:4px 14px; border-radius:20px; font-size:10pt; direction:ltr; }
.lead { font-size: 12.5pt; color:#374151; max-width: 85%; margin: 14px auto 18px; }
.facts { margin: 0 auto 18px; border-collapse: collapse; font-size: 11pt; width: auto; }
.facts td { padding: 5px 14px; border-bottom: 1px solid #e5e7eb; } .facts td:first-child { color:#6b7280; }
.toc { text-align: right; background:#f8fafc; border:1px solid #e2e8f0; border-radius:10px; padding: 10px 26px; max-width: 70%; margin: 0 auto; }
.cards { display:grid; grid-template-columns: 1fr 1fr; gap: 10px; margin: 12px 0; }
.card { background:#f8fafc; border:1px solid #e2e8f0; border-radius:10px; padding: 10px 12px; font-size: 10.5pt; }
.note { background:#eff6ff; border-right: 4px solid #2563eb; padding: 8px 12px; border-radius:6px; margin-top: 10px; }
.fig { margin: 8px 0 2px; }
table { width:100%; border-collapse: collapse; font-size: 10pt; margin: 8px 0; }
th { background:#0f172a; color:#fff; padding: 5px 7px; }
td { border-bottom: 1px solid #e5e7eb; padding: 5px 7px; vertical-align: top; }
table.def td:first-child { font-weight: bold; color:#1e3a8a; direction: ltr; unicode-bidi: isolate; text-align: right; }
table.res td:first-child { font-weight: bold; }
td.num { text-align:center; direction:ltr; unicode-bidi: isolate; white-space: nowrap; }
thead { display: table-header-group; }
.steps .step { display:flex; gap:10px; align-items:flex-start; margin: 5px 0; padding: 5px 10px; border-radius:8px; background:#f8fafc; }
.steps .step > span { flex: 0 0 26px; height:26px; border-radius:50%; background:#2563eb; color:#fff; text-align:center; line-height:26px; font-weight:bold; }
.verdict { background:#f0fdf4; border:2px solid #16a34a; border-radius:10px; padding: 8px 16px; margin-top: 12px; }
.code { direction: ltr; text-align: left; white-space: pre; font-family: Consolas, monospace; font-size: 9.5pt; background:#0f172a; color:#e2e8f0; padding: 10px 14px; border-radius: 8px; }
ol { list-style-type: persian; } ul, ol { margin: 6px 0; } li { margin: 3px 0; }
.fig, tr, .step, .card, .verdict, .note, .keep, .code { break-inside: avoid; page-break-inside: avoid; }
h3, h4 { break-after: avoid; page-break-after: avoid; }
"""


def main():
    html = (f'<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8"><title>ربات نهایی طلا (F)</title>'
            f'<style>{CSS}</style></head><body>{BODY}</body></html>')
    hp = os.path.join(DOCS, "FINAL_ROBOT_fa.html")
    open(hp, "w", encoding="utf-8").write(html)
    pdf = os.path.join(DOCS, "FINAL_ROBOT_fa.pdf")
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={pdf}",
                    "file:///" + hp.replace("\\", "/")], check=True, timeout=180)
    print("wrote", pdf, os.path.getsize(pdf))


if __name__ == "__main__":
    main()
