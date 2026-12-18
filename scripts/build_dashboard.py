"""Builds charts from reports/*.csv and static dashboards in English and Russian.

Outputs:
  reports/charts/en/*.png, reports/charts/ru/*.png
  reports/dashboard.html (EN), reports/dashboard.ru.html (RU)
"""
from pathlib import Path
import base64
import io
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
from matplotlib.colors import LinearSegmentedColormap
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
REP = ROOT / "reports"

# Palette: validated default data-viz slots (light surface)
INK, INK2, GRID = "#191919", "#666666", "#e6e8ec"
BLUE, ORANGE, NEUTRAL = "#257de0", "#f47230", "#b4bac4"
BLUES = LinearSegmentedColormap.from_list("blues", ["#f2f7fd", "#9cc3f0", "#257de0", "#0d3f7a"])

plt.rcParams.update({
    "figure.dpi": 150, "savefig.dpi": 150, "figure.facecolor": "white",
    "font.family": "DejaVu Sans", "font.size": 10,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "axes.titlesize": 13,
    "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlepad": 14,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.axisbelow": True,
    "xtick.color": INK2, "ytick.color": INK2, "xtick.major.size": 0, "ytick.major.size": 0,
    "legend.frameon": False, "text.color": INK,
})

T = {
    "en": {
        "ret_title": "Cohort retention: almost nobody comes back",
        "ret_sub": "% of cohort buyers who ordered again N months after the first purchase",
        "ret_x": "Months since first purchase", "ret_y": "First-purchase cohort",
        "fun_title": "Order funnel: operations are fine, repeat purchase is the gap",
        "fun_steps": ["Order placed", "Payment approved", "Shipped", "Delivered",
                      "Review 4–5★", "Repeat purchase"],
        "ltv_title": "Cumulative LTV barely grows after the first order",
        "ltv_x": "Months since first purchase", "ltv_y": "Cumulative revenue per buyer, R$",
        "ltv_leg": "Cohort",
        "kpi_title": "Revenue grows with new buyers; ARPU stays flat",
        "kpi_rev": "Revenue, R$ M", "kpi_arpu": "ARPU, R$",
        "del_title": "Late delivery multiplies bad reviews",
        "del_sub": "Share of 1–2★ reviews by delivery vs promised date",
        "del_b": ["7+ days early", "On time", "1–7 days late", "8+ days late"],
        "ab_day_title": "Daily conversion: groups move together, no novelty effect",
        "ab_ctrl": "Control (old page)", "ab_trt": "Treatment (new page)", "ab_y": "Conversion",
        "ab_ci_title": "Treatment − control, 95% CI: every interval crosses zero",
        "ab_ci_x": "Difference in conversion, percentage points", "ab_all": "All users",
    },
    "ru": {
        "ret_title": "Когортный retention: почти никто не возвращается",
        "ret_sub": "% покупателей когорты, сделавших заказ через N месяцев после первого",
        "ret_x": "Месяцев после первой покупки", "ret_y": "Когорта первой покупки",
        "fun_title": "Воронка заказа: операционка в порядке, провал на повторной покупке",
        "fun_steps": ["Заказ оформлен", "Оплата подтверждена", "Передан в доставку",
                      "Доставлен", "Отзыв 4–5★", "Повторная покупка"],
        "ltv_title": "Накопительный LTV почти не растёт после первого заказа",
        "ltv_x": "Месяцев после первой покупки", "ltv_y": "Выручка на покупателя, R$",
        "ltv_leg": "Когорта",
        "kpi_title": "Выручка растёт за счёт новых покупателей, ARPU стоит",
        "kpi_rev": "Выручка, млн R$", "kpi_arpu": "ARPU, R$",
        "del_title": "Опоздание доставки в разы повышает долю плохих отзывов",
        "del_sub": "Доля отзывов 1–2★ в зависимости от даты доставки относительно обещанной",
        "del_b": ["Раньше на 7+ дней", "В срок", "Опоздание 1–7 дней", "Опоздание 8+ дней"],
        "ab_day_title": "Конверсия по дням: группы идут вровень, эффекта новизны нет",
        "ab_ctrl": "Control (старая)", "ab_trt": "Treatment (новая)", "ab_y": "Конверсия",
        "ab_ci_title": "Treatment − control, 95% ДИ: все интервалы пересекают ноль",
        "ab_ci_x": "Разница конверсий, п.п.", "ab_all": "Все",
    },
}


def titled(ax, title, sub):
    ax.set_title(title, pad=26)
    ax.text(0, 1.02, sub, transform=ax.transAxes, color=INK2, fontsize=9.5, va="bottom")


class Builder:
    def __init__(self, lang: str):
        self.lang, self.t = lang, T[lang]
        self.dir = REP / "charts" / lang
        self.dir.mkdir(parents=True, exist_ok=True)
        self.b64 = {}

    def save(self, fig, name):
        fig.tight_layout()
        fig.savefig(self.dir / f"{name}.png", bbox_inches="tight", pad_inches=0.25)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight", pad_inches=0.25)
        plt.close(fig)
        self.b64[name] = base64.b64encode(buf.getvalue()).decode()

    def retention(self):
        df = pd.read_csv(REP / "01_cohort_retention.csv", parse_dates=["cohort_month"])
        df = df[(df.month_n >= 1) & (df.month_n <= 12)]
        pv = df.pivot(index="cohort_month", columns="month_n", values="retention") * 100
        fig, ax = plt.subplots(figsize=(10, 6.2))
        ax.grid(False)
        im = ax.imshow(pv.values, cmap=BLUES, aspect="auto", vmin=0, vmax=0.8)
        ax.set_xticks(range(len(pv.columns)), pv.columns)
        ax.set_yticks(range(len(pv.index)), [d.strftime("%Y-%m") for d in pv.index])
        for i in range(pv.shape[0]):
            for j in range(pv.shape[1]):
                v = pv.values[i, j]
                if not np.isnan(v):
                    ax.text(j, i, f"{v:.1f}", ha="center", va="center", fontsize=7.5,
                            color="white" if v > 0.5 else INK)
        ax.set_xlabel(self.t["ret_x"])
        ax.set_ylabel(self.t["ret_y"])
        titled(ax, self.t["ret_title"], self.t["ret_sub"])
        cb = fig.colorbar(im, ax=ax, shrink=0.7, pad=0.02, format="%.1f%%")
        cb.outline.set_visible(False)
        self.save(fig, "cohort_retention")

    def funnel(self):
        df = pd.read_csv(REP / "02_order_funnel.csv")
        steps = self.t["fun_steps"]
        fig, ax = plt.subplots(figsize=(10, 4.4))
        ax.grid(axis="x")
        ax.grid(axis="y", visible=False)
        colors = [BLUE] * 5 + [ORANGE]
        y = np.arange(len(df))[::-1]
        ax.barh(y, df.orders, color=colors, height=0.62)
        for yi, o, c in zip(y, df.orders, df.conv_from_start):
            ax.text(o + 1200, yi, f"{o:,}".replace(",", " ") + f"  ·  {c:.1%}", va="center",
                    fontsize=9.5, color=INK)
        ax.set_yticks(y, steps)
        ax.set_xlim(0, df.orders.max() * 1.32)
        ax.xaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"{v/1000:.0f}k"))
        ax.set_title(self.t["fun_title"])
        self.save(fig, "order_funnel")

    def ltv(self):
        df = pd.read_csv(REP / "03_ltv_arpu.csv", parse_dates=["cohort_month"])
        picks = [m for m in sorted(df.cohort_month.unique())
                 if pd.Timestamp(m).month in (1, 4, 7, 10) and pd.Timestamp(m) <= pd.Timestamp("2018-01-01")]
        shades = BLUES(np.linspace(0.95, 0.35, len(picks)))
        fig, ax = plt.subplots(figsize=(10, 4.6))
        for cm, col in zip(picks, shades):
            g = df[df.cohort_month == cm].sort_values("month_n")
            ax.plot(g.month_n, g.cum_ltv, color=col, lw=2)
            ax.text(g.month_n.iloc[-1] + 0.2, g.cum_ltv.iloc[-1],
                    pd.Timestamp(cm).strftime("%Y-%m"), va="center", fontsize=8.5, color=INK2)
        ax.set_xlabel(self.t["ltv_x"])
        ax.set_ylabel(self.t["ltv_y"])
        ax.set_ylim(140, 200)
        ax.xaxis.set_major_locator(mtick.MultipleLocator(2))
        ax.set_xlim(-0.3, df.month_n.max() + 2)
        ax.set_title(self.t["ltv_title"])
        self.save(fig, "ltv_curves")

    def kpi(self):
        df = pd.read_csv(REP / "04_monthly_kpi.csv", parse_dates=["month"])
        fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 5.6), sharex=True,
                                     gridspec_kw={"height_ratios": [3, 2]})
        a1.bar(df.month, df.revenue / 1e6, width=22, color=BLUE)
        a1.set_ylabel(self.t["kpi_rev"])
        a1.set_title(self.t["kpi_title"])
        a2.plot(df.month, df.arpu, color=BLUE, lw=2, marker="o", ms=4)
        a2.set_ylabel(self.t["kpi_arpu"])
        a2.set_ylim(0, df.arpu.max() * 1.25)
        a2.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%Y-%m"))
        plt.setp(a2.get_xticklabels(), rotation=0, fontsize=8.5)
        self.save(fig, "monthly_kpi")
        return df

    def delivery(self):
        df = pd.read_csv(REP / "05_delivery_vs_review.csv")
        fig, ax = plt.subplots(figsize=(10, 4.4))
        vals = df.share_bad_reviews * 100
        labels = [f"{b}\nn = {n:,}".replace(",", " ") for b, n in zip(self.t["del_b"], df.orders)]
        ax.bar(labels, vals, color=[NEUTRAL, NEUTRAL, ORANGE, ORANGE], width=0.6)
        for x, (v, n) in enumerate(zip(vals, df.orders)):
            ax.text(x, v + 1.5, f"{v:.0f}%", ha="center", fontsize=11, fontweight="bold")
        ax.set_ylim(0, 90)
        ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
        titled(ax, self.t["del_title"], self.t["del_sub"])
        self.save(fig, "delivery_vs_review")
        on, late = df.iloc[:2], df.iloc[2:]
        bad_on = (on.orders * on.share_bad_reviews).sum()
        bad_late = (late.orders * late.share_bad_reviews).sum()
        table = [[bad_on, on.orders.sum() - bad_on], [bad_late, late.orders.sum() - bad_late]]
        chi2, p, _, _ = stats.chi2_contingency(table)
        test = {"bad_share_on_time": round(bad_on / on.orders.sum(), 4),
                "bad_share_late": round(bad_late / late.orders.sum(), 4),
                "chi2": round(float(chi2), 1), "p_value": float(p)}
        (REP / "delivery_test.json").write_text(json.dumps(test, indent=2))
        return test

    def ab(self):
        res = json.loads((REP / "ab_results.json").read_text(encoding="utf-8"))
        daily = pd.read_csv(REP / "ab_by_day.csv", parse_dates=["day"])
        fig, ax = plt.subplots(figsize=(10, 4))
        ax.plot(daily.day, daily.control * 100, color=NEUTRAL, lw=2, marker="o", ms=4,
                label=self.t["ab_ctrl"])
        ax.plot(daily.day, daily.treatment * 100, color=BLUE, lw=2, marker="o", ms=4,
                label=self.t["ab_trt"])
        ax.set_ylim(9, 15)
        ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
        ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%m-%d"))
        ax.legend(loc="upper left", ncols=2)
        ax.set_title(self.t["ab_day_title"])
        self.save(fig, "ab_by_day")

        z = res["ztest"]
        rows = [(self.t["ab_all"], z, True)] + [(c["country"], c, False) for c in res["by_country"]]
        fig, ax = plt.subplots(figsize=(10, 3.4))
        ax.grid(axis="x")
        ax.grid(axis="y", visible=False)
        for y, (name, r, main) in enumerate(rows):
            lo, hi = (v * 100 for v in r["ci95_abs"])
            d = r["diff_abs"] * 100
            col = BLUE if main else INK2
            ax.plot([lo, hi], [y, y], color=col, lw=3 if main else 2, solid_capstyle="round")
            ax.plot(d, y, "o", color=col, ms=9 if main else 7, mec="white", mew=2)
            ax.text(hi + 0.08, y, f"{d:+.2f} [{lo:+.2f}; {hi:+.2f}]", va="center",
                    fontsize=8.5, color=INK2)
        ax.axvline(0, color=INK, lw=1, ls=(0, (4, 3)))
        ax.set_yticks(range(len(rows)), [r[0] for r in rows])
        ax.set_xlim(-2.0, 1.6)
        ax.set_xlabel(self.t["ab_ci_x"])
        ax.set_title(self.t["ab_ci_title"])
        ax.invert_yaxis()
        self.save(fig, "ab_ci")
        return res


HTML = {
    "en": dict(
        title="Product analytics: e-commerce case study",
        sub="Public Olist marketplace data (Brazil, 2017–2018) and a public landing-page A/B test. "
            "SQL in DuckDB, statistics in Python.",
        tiles=["Orders analysed", "Month-1 retention", "Bad reviews: late vs on time",
               "Monthly ARPU", "A/B lift, new page"],
        vs="vs", s1="1. Retention: buyers almost never return",
        p1="On average only {m1} of buyers order again in the month after their first purchase, "
           "and the curve stays near zero after that. Growth relies on acquisition; repeat purchase "
           "is the main growth lever.",
        s2="2. Order funnel",
        p2="Operations lose almost nothing ({deliv} of orders are delivered). The gap is at the end: "
           "many customers are satisfied, yet only {rep} of them buy again.",
        s3="3. LTV by cohort",
        p3="LTV is essentially the first order value and adds only 1–3% over a year. Acquisition "
           "payback should be judged on the first order until retention mechanics exist.",
        s4="4. Monthly revenue and ARPU",
        s5="5. Hypothesis: late delivery hurts ratings",
        p5="When delivery is late, {late} of reviews are 1–2★ versus {ontime} for on-time orders "
           "(χ² = {chi2}, p &lt; 0.001). This is correlation, not proven causation: remote regions and "
           "bulky items are late more often. Next step: an A/B test of honest delivery dates or a "
           "proactive delay notification.",
        s6="6. A/B test of a new landing page",
        p6="{n} users after cleaning, no SRM (p = {srm}). Conversion: control {c}, treatment {t}, "
           "difference {d} pp (95% CI {lo} to {hi}), p = {p}. MDE at this sample size ≈ {mde} relative. "
           "Decision: do not ship the new page. Details in <code>ab/memo.md</code>.",
        foot="Code and SQL: github.com/daniilganiev/product-analytics",
        other='<a href="dashboard.ru.html">Русская версия</a>'),
    "ru": dict(
        title="Продуктовая аналитика e-commerce",
        sub="Публичный датасет маркетплейса Olist (Бразилия, 2017–2018) и публичный A/B-тест посадочной "
            "страницы. SQL в DuckDB, статистика в Python.",
        tiles=["Заказов в анализе", "Retention 1-го месяца", "Плохие отзывы: опоздание / в срок",
               "ARPU в месяц", "A/B: lift новой страницы"],
        vs="против", s1="1. Retention: покупатели почти не возвращаются",
        p1="В среднем только {m1} покупателей заказывают снова в первый месяц после покупки, дальше "
           "кривая лежит около нуля. Рост держится на привлечении; главная точка роста — повторные покупки.",
        s2="2. Воронка заказа",
        p2="Операционные шаги проходят почти без потерь (доставлено {deliv} заказов). Провал в конце: "
           "довольных клиентов много, но повторно покупают лишь {rep} из них.",
        s3="3. LTV по когортам",
        p3="LTV почти равен первому чеку и за год прибавляет 1–3%. Окупаемость привлечения нужно "
           "считать по первому заказу, пока нет механик возврата.",
        s4="4. Выручка и ARPU по месяцам",
        s5="5. Гипотеза: опоздание доставки бьёт по оценке",
        p5="При опоздании доля отзывов 1–2★ {late} против {ontime} у заказов в срок "
           "(χ² = {chi2}, p &lt; 0,001). Это корреляция, а не доказанная причина: опаздывают чаще "
           "дальние регионы и крупные товары. Следующий шаг — A/B-тест честной даты доставки или "
           "уведомления об опоздании.",
        s6="6. A/B-тест новой посадочной страницы",
        p6="{n} пользователей после очистки, SRM нет (p = {srm}). Конверсия: control {c}, treatment {t}, "
           "разница {d} п.п. (95% ДИ от {lo} до {hi}), p = {p}. MDE при таком объёме ≈ {mde} "
           "относительного прироста. Решение: новую страницу не выкатывать. Подробности в "
           "<code>ab/memo.md</code>.",
        foot="Код и SQL: github.com/daniilganiev/product-analytics",
        other='<a href="dashboard.html">English version</a>'),
}


def pct(x, d=1):
    return f"{x*100:.{d}f}%"


def build(lang: str) -> None:
    b = Builder(lang)
    b.retention()
    b.funnel()
    b.ltv()
    kdf = b.kpi()
    dt = b.delivery()
    ab = b.ab()
    h = HTML[lang]
    fun = pd.read_csv(REP / "02_order_funnel.csv")
    ret = pd.read_csv(REP / "01_cohort_retention.csv")
    m1 = ret[ret.month_n == 1]
    m1_avg = m1.active_users.sum() / m1.cohort_users.sum()
    rep = fun.loc[5, "orders"] / fun.loc[4, "orders"]
    z = ab["ztest"]
    sp = lambda n: f"{n:,}".replace(",", " " if lang == "ru" else ",")
    dec = (lambda s: s.replace(".", ",")) if lang == "ru" else (lambda s: s)
    values = [sp(int(fun.loc[0, "orders"])), dec(pct(m1_avg, 2)),
              f"{pct(dt['bad_share_late'], 0)} {h['vs']} {pct(dt['bad_share_on_time'], 0)}",
              f"R$ {kdf.arpu.mean():.0f}", dec(f"{z['lift_rel']*100:+.1f}%") + dec(f" · p = {z['p_value']:.2f}")]
    tiles = "".join(f'<div class="tile"><div class="v">{v}</div><div class="k">{k}</div></div>'
                    for k, v in zip(h["tiles"], values))

    def img(name):
        return f'<figure><img alt="{name}" src="data:image/png;base64,{b.b64[name]}"></figure>'

    body = f"""
<header><div class="lang">{h['other']}</div><h1>{h['title']}</h1><p class="sub">{h['sub']}</p></header>
<section class="tiles">{tiles}</section>
<h2>{h['s1']}</h2>{img('cohort_retention')}<p>{dec(h['p1'].format(m1=pct(m1_avg, 2)))}</p>
<h2>{h['s2']}</h2>{img('order_funnel')}<p>{dec(h['p2'].format(deliv=pct(fun.loc[3,'conv_from_start']), rep=pct(rep)))}</p>
<h2>{h['s3']}</h2>{img('ltv_curves')}<p>{h['p3']}</p>
<h2>{h['s4']}</h2>{img('monthly_kpi')}
<h2>{h['s5']}</h2>{img('delivery_vs_review')}<p>{h['p5'].format(late=pct(dt['bad_share_late'],0), ontime=pct(dt['bad_share_on_time'],0), chi2=sp(int(dt['chi2'])))}</p>
<h2>{h['s6']}</h2>{img('ab_by_day')}{img('ab_ci')}
<p>{dec(h['p6'].format(n=sp(ab['cleaning']['clean_rows']), srm=ab['srm']['p_value'], c=pct(z['cr_control'],2), t=pct(z['cr_treatment'],2), d=f"{z['diff_abs']*100:+.2f}", lo=f"{z['ci95_abs'][0]*100:.2f}", hi=f"{z['ci95_abs'][1]*100:+.2f}", p=f"{z['p_value']:.2f}", mde=pct(ab['mde']['mde_rel'])))}</p>
<footer>{h['foot']}</footer>"""
    html = f"""<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8">
<title>{h['title']}</title><meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root{{--ink:{INK};--ink2:{INK2};--line:{GRID};--accent:{BLUE}}}
*{{box-sizing:border-box}}
body{{font-family:Inter,-apple-system,"Segoe UI",Roboto,sans-serif;max-width:1000px;margin:0 auto;padding:40px 20px 64px;color:var(--ink);background:#fff;line-height:1.6}}
header{{border-bottom:1px solid var(--line);padding-bottom:20px;margin-bottom:8px;position:relative}}
.lang{{position:absolute;right:0;top:6px;font-size:14px}} a{{color:var(--accent)}}
h1{{font-size:30px;margin:0 0 6px;letter-spacing:-.01em}} .sub{{color:var(--ink2);margin:0;max-width:760px}}
h2{{margin:48px 0 12px;font-size:20px}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:24px 0}}
.tile{{border:1px solid var(--line);border-radius:12px;padding:16px}} .v{{font-size:22px;font-weight:700}} .k{{color:var(--ink2);font-size:13px;margin-top:4px;line-height:1.35}}
figure{{margin:0 0 12px}} img{{width:100%;display:block;border:1px solid var(--line);border-radius:12px}}
p{{max-width:820px}} code{{background:#f3f4f6;padding:1px 5px;border-radius:4px}}
footer{{margin-top:56px;padding-top:16px;border-top:1px solid var(--line);color:var(--ink2);font-size:13px}}
</style></head><body>{body}</body></html>"""
    name = "dashboard.html" if lang == "en" else "dashboard.ru.html"
    (REP / name).write_text(html, encoding="utf-8")
    print(f"{name} built")


if __name__ == "__main__":
    for lang in (sys.argv[1:] or ["en", "ru"]):
        build(lang)
